import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["GRPC_VERBOSITY"] = "NONE"
import sys
import subprocess
import duckdb
import sqlglot
import networkx as nx
from pymilvus import MilvusClient, DataType
from sentence_transformers import SentenceTransformer
import ollama
from typing import List, Dict, Set, Tuple, Any, Optional
import re

# Windows UTF-8: set PYTHONUTF8=1 in your shell (see README), or use:
#   $env:PYTHONUTF8=1; python offline_rag_engine.py

class SecurityError(Exception):
    """Raised when a SQL query violates security/safety validations."""
    pass


def validate_sql_safety(sql: str) -> Tuple[bool, Optional[str]]:
    """Strictly validates SQL queries to prevent SQL injection and destructive write actions."""
    if not sql:
        return False, "SQL query is empty."
        
    cleaned_sql = sql.strip()
    
    # 1. Block multiple SQL statements (semicolon injection)
    statements = [s.strip() for s in cleaned_sql.split(";") if s.strip()]
    if len(statements) > 1:
        return False, "Multiple SQL statements detected! Only single SELECT queries are allowed."
        
    # Remove comments to avoid bypasses (e.g. SELECT -- destructive action)
    sql_no_comments = re.sub(r'(--[^\n]*)|(/\*.*?\*/)', '', cleaned_sql, flags=re.DOTALL)
    
    # Convert to uppercase for matching
    sql_upper = sql_no_comments.upper().strip()
    
    # 2. Strict SELECT/WITH enforcement
    if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
        return False, "Unauthorized SQL command. Only SELECT and WITH statements are allowed."
        
    # 3. Forbidden destructive or administration keywords
    forbidden_keywords = [
        "DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "CREATE", 
        "TRUNCATE", "REPLACE", "GRANT", "REVOKE", "EXECUTE", "COPY",
        "ATTACH", "DETACH", "PRAGMA", "LOAD"
    ]
    
    # Search for whole words to prevent false matches (e.g. "created_at" containing "create")
    for keyword in forbidden_keywords:
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, sql_upper):
            return False, f"SQL contains forbidden keyword/action: '{keyword}'."
            
    return True, None


class BusinessLogicError(Exception):
    """Raised when a SQL query violates expected business rules/aggregation logic."""
    pass


def validate_min_revenue_question(question: str, sql: str) -> Tuple[bool, Optional[str]]:
    """Validates that queries asking for lowest/minimum revenue perform proper aggregation and sorting."""
    q = question.lower()
    s = sql.lower()

    min_words = ["min revenue", "minimum revenue", "lowest revenue", "least revenue"]

    if any(word in q for word in min_words):
        if "sum(" not in s:
            return False, "Incorrect aggregation: Questions asking for minimum/lowest/least revenue must compute SUM() of the revenue column to aggregate totals per group. Do not use MIN() on the revenue column."
        if "order by" not in s or "asc" not in s:
            return False, "Incorrect ordering: You must sort the aggregated totals in ascending order (ORDER BY ... ASC) to find the smallest group."
        if "limit 1" not in s:
            return False, "Incorrect result size: Use LIMIT 1 to return only the single group with the minimum revenue."

    return True, None


class StarSchemaRAGEngine:
    def __init__(self, db_path: str = "consulting_milvus.db", embedding_model: str = "BAAI/bge-large-en-v1.5"):
        print(f"[*] Initializing local embedding engine: {embedding_model}...")
        self.encoder = SentenceTransformer(embedding_model)
        
        print(f"[*] Connecting to local embedded vector database: {db_path}...")
        self.vector_db = MilvusClient(db_path)
        
        print("[*] Building localized Join Graph...")
        self.join_graph = nx.Graph()
        
        self.table_metadata = {}  # Stores raw DDL and conformed table descriptions
        self._init_milvus_collections()
        self._load_indexed_metadata()

    def _init_milvus_collections(self):
        """Prepares internal collections for schema mapping and conformed value resolution."""
        # 1. Collection for Table Metadata (Schema Index)
        if not self.vector_db.has_collection("schema_catalog"):
            self.vector_db.create_collection(
                collection_name="schema_catalog",
                dimension=1024,  # BGE-Large dimension size
                auto_id=False,
                id_type="string"
            )
            print("[✓] Created schema vector catalog.")
            
        # 2. Collection for Conformed Value Resolution (Entity mapping)
        if not self.vector_db.has_collection("conformed_values"):
            self.vector_db.create_collection(
                collection_name="conformed_values",
                dimension=1024,
                auto_id=True,
                id_type="int"
            )
            print("[✓] Created conformed values vector catalog.")

        # Load collections so they are ready for search/query operations
        self.vector_db.load_collection("schema_catalog")
        self.vector_db.load_collection("conformed_values")

    def _load_indexed_metadata(self):
        """Restores table DDL schemas from Milvus and builds the NetworkX join graph from schema_definitions."""
        try:
            # 1. Load schema catalog entries
            if self.vector_db.has_collection("schema_catalog"):
                rows = self.vector_db.query(
                    collection_name="schema_catalog",
                    filter="id != ''",
                    output_fields=["id", "ddl", "description"],
                    limit=100
                )
                for item in rows:
                    tbl = item["id"]
                    self.table_metadata[tbl] = {
                        "ddl": item.get("ddl", ""),
                        "description": item.get("description", "")
                    }
                    self.join_graph.add_node(tbl)

            # 2. Build the NetworkX Join Graph edges
            try:
                from schema_definitions import JOIN_RELATIONSHIPS
                for parent_table, parent_key, child_table, child_key in JOIN_RELATIONSHIPS:
                    self.join_graph.add_edge(
                        parent_table,
                        child_table,
                        weight=1.0,
                        parent_table_orig=parent_table,
                        parent_key=parent_key,
                        child_table_orig=child_table,
                        child_key=child_key
                    )
            except ImportError:
                pass

        except Exception as e:
            print(f"[warn] Failed to restore schema metadata or join graph: {e}")

    def has_indexed_schema(self) -> bool:
        """Returns True if the schema_catalog collection already has entries."""
        try:
            stats = self.vector_db.get_collection_stats("schema_catalog")
            return int(stats.get("row_count", 0)) > 0
        except Exception:
            return False

    def register_table(self, table_name: str, ddl: str, description: str):
        """Indexes a table's schema, constraints, and operational context in memory and vector DB."""
        self.table_metadata[table_name] = {
            "ddl": ddl,
            "description": description
        }
        self.join_graph.add_node(table_name)
        
        # Create vector representation for schema search
        vector = self.encoder.encode(f"Table: {table_name}. Description: {description}. Columns: {ddl}").tolist()
        
        # Insert table data into Milvus Lite schema index
        self.vector_db.upsert(
            collection_name="schema_catalog",
            data=[{"id": table_name, "vector": vector, "description": description, "ddl": ddl}]
        )
        print(f"[✓] Registered conformed table: {table_name}")

    def register_join(self, parent_table: str, child_table: str, parent_key: str, child_key: str):
        """Maps conformed conjoin pathways in the join graph (star-schema edges)."""
        self.join_graph.add_edge(
            parent_table,
            child_table,
            weight=1.0,
            parent_table_orig=parent_table,
            parent_key=parent_key,
            child_table_orig=child_table,
            child_key=child_key
        )
        print(f"[✓] Registered conjoin path: {parent_table}.{parent_key} -> {child_table}.{child_key}")

    def register_dimension_value(self, table: str, column: str, db_value: str, synonyms: List[str] = None):
        """Seeds conformed synonyms for local entity value mapping (resolves conformed spelling mismatches)."""
        synonym_str = " ".join(synonyms) if synonyms else ""
        doc_str = f"Table: {table}, Column: {column}, Database Literal Value: '{db_value}' Synonyms: {synonym_str}"
        vector = self.encoder.encode(doc_str).tolist()
        
        self.vector_db.insert(
            collection_name="conformed_values",
            data=[{
                "vector": vector,
                "table": table,
                "column": column,
                "db_value": db_value,
                "synonyms": synonym_str
            }]
        )

    def resolve_entities(self, query: str, threshold: float = 0.5) -> List[Dict[str, Any]]:
        """Maps colloquial expressions to conformed conjoin column literals."""
        vector = self.encoder.encode(query).tolist()
        search_res = self.vector_db.search(
            collection_name="conformed_values",
            data=[vector],
            limit=5,
            output_fields=["table", "column", "db_value", "synonyms"]
        )
        
        resolved = []
        if search_res and len(search_res[0]) > 0:
            import re
            q_lower = query.lower()
            
            def matches_with_boundaries(pattern, text):
                escaped = re.escape(pattern)
                return bool(re.search(r'\b' + escaped + r'\b', text))
            
            for hit in search_res[0]:
                if hit["distance"] < threshold:
                    db_val = hit["entity"]["db_value"]
                    val_lower = db_val.lower()
                    
                    is_present = matches_with_boundaries(val_lower, q_lower)
                    
                    if is_present:
                        resolved.append({
                            "table": hit["entity"]["table"],
                            "column": hit["entity"]["column"],
                            "db_value": hit["entity"]["db_value"],
                            "confidence": 1.0 - hit["distance"]
                        })
        return resolved

    def route_schema(self, query: str, top_k: int = 5) -> List[str]:
        """Routes query intent to candidate tables via semantic similarity."""
        vector = self.encoder.encode(query).tolist()
        search_res = self.vector_db.search(
            collection_name="schema_catalog",
            data=[vector],
            limit=top_k,
            output_fields=["id"]
        )

        candidates = []
        if search_res and len(search_res[0]) > 0:
            for hit in search_res[0]:
                # Milvus Lite returns the string id in hit["id"] for string-id collections
                table_name = hit.get("id") or hit.get("entity", {}).get("id", "")
                if table_name:
                    candidates.append(table_name)
        return candidates

    def resolve_join_paths(self, conformed_tables: List[str], query: str = None) -> Tuple[Set[str], List[Tuple[str, str, str, str]]]:
        """
        Applies graph traversal to bridge disconnected conformed conjoin paths.
        Guarantees that intermediate conformed conjoin bridges are resolved programmatically.
        Prunes multi-fact tables to prevent chasm joins and noisy subgraphs.
        """
        valid_targets = [t for t in conformed_tables if self.join_graph.has_node(t)]
        
        # Prune multiple fact tables: keep only the most relevant fact table
        fact_tables = [t for t in valid_targets if t.startswith("fact_")]
        primary_fact = None
        if len(fact_tables) > 1:
            primary_fact = fact_tables[0]
            if query:
                import re
                query_words = set(re.findall(r'\w+', query.lower()))
                best_score = -1
                for ft in fact_tables:
                    score = 0
                    if ft in self.table_metadata:
                        # Replace underscores with spaces to treat snake_case as separate words
                        clean_ddl = self.table_metadata[ft]["ddl"].lower().replace('_', ' ')
                        clean_desc = self.table_metadata[ft]["description"].lower().replace('_', ' ')
                        for word in query_words:
                            if len(word) < 3:
                                continue
                            stem = word[:-1] if word.endswith('s') else word
                            
                            # Match prefix of whole words (e.g. "revenu" matches "revenue" but not "source")
                            pattern = r'\b' + re.escape(stem) + r'\w*'
                            if re.search(pattern, clean_ddl):
                                score += 2
                            if re.search(pattern, clean_desc):
                                score += 1
                    if score > best_score:
                        best_score = score
                        primary_fact = ft
            
            valid_targets = [t for t in valid_targets if not t.startswith("fact_") or t == primary_fact]
            print(f"           [!] Fact table pruning applied: Kept primary '{primary_fact}', removed secondary {[f for f in fact_tables if f != primary_fact]}")
        elif len(fact_tables) == 1:
            primary_fact = fact_tables[0]

        if not valid_targets:
            return set(), []
        if len(valid_targets) == 1:
            return {valid_targets[0]}, []

        # Construct connected subgraph using minimum spanning trees or shortest-paths spanning tree resolution
        subgraph = nx.Graph()
        for i in range(len(valid_targets)):
            for j in range(i + 1, len(valid_targets)):
                try:
                    path = nx.shortest_path(self.join_graph, valid_targets[i], valid_targets[j], weight='weight')
                    subgraph.add_nodes_from(path)
                    for u, v in zip(path[:-1], path[1:]):
                        subgraph.add_edge(u, v)
                except nx.NetworkXNoPath:
                    continue

        connected_nodes = set(subgraph.nodes())
        join_paths = []
        for u, v in subgraph.edges():
            edge_data = self.join_graph.get_edge_data(u, v)
            # Ensure we output the join path with keys matched to the correct tables.
            parent_tbl_orig = edge_data.get('parent_table_orig')
            if parent_tbl_orig and u != parent_tbl_orig:
                # Swapped orientation: v is parent, u is child
                join_paths.append((v, edge_data['parent_key'], u, edge_data['child_key']))
            else:
                # Default: u is parent, v is child
                join_paths.append((u, edge_data['parent_key'], v, edge_data['child_key']))
            
        return connected_nodes, join_paths

    def assemble_prompt(self, tables: Set[str], join_paths: List[Tuple[str, str, str, str]], user_query: str, resolved_entities: List[Dict[str, Any]]) -> Tuple[str, str]:
        """Constructs a localized minimal sub-schema prompt to prevent LLM attention overload."""
        system_prompt = (
            "You are a local SQL wizard conformed to Star-Schema OLAP standards. "
            "Output ONLY valid SQL in a markdown block. Do not explain anything. "
            "Follow the DDL declarations and explicit conjoin paths exactly.\n\n"
            "### BUSINESS RULES & ANTI-HALLUCINATION GUIDELINES:\n"
            "1. When the user says \"revenue\" without specifying gross or net, use \"net_revenue\" by default.\n"
            "2. If the user asks for \"min revenue\", \"minimum revenue\", \"lowest revenue\", or \"least revenue\" "
            "by a dimension (such as country, client, industry, service line, etc.), calculate the total revenue using "
            "SUM(net_revenue), group by that dimension, sort ascending (ORDER BY ... ASC), and return exactly one row (LIMIT 1). "
            "Do NOT use MIN(revenue) unless the user explicitly asks for the smallest individual transaction/record.\n"
            "3. **Avoid Duplicate Listing:** When a query requests only dimension names/attributes (e.g. client names, country names, etc.) without performing any numerical aggregation (like SUM, COUNT, AVG, MIN, MAX), ALWAYS use `SELECT DISTINCT` instead of `SELECT` to eliminate duplicate rows caused by many-to-one join paths with fact tables.\n\n"
        )
        
        schema_context = "### DDL SCHEMA DEFINITIONS:\n"
        for table in tables:
            if table in self.table_metadata:
                schema_context += f"-- Schema for table: {table}\n"
                schema_context += f"{self.table_metadata[table]['ddl']}\n\n"
                
        if join_paths:
            schema_context += "### MANDATORY JOIN RELATIONS:\n"
            schema_context += "To connect conformed dimensions to conjoined facts, use these joins explicitly:\n"
            for parent, pkey, child, ckey in join_paths:
                schema_context += f"  * {parent}.{pkey} = {child}.{ckey}\n"
            schema_context += "\n"
            
        user_prompt = f"Natural Query: {user_query}\n"
        if resolved_entities:
            user_prompt += "\nUse these exact conformed value translations for filtering:\n"
            for ent in resolved_entities:
                user_prompt += f"  * Filter on column: '{ent['table']}.{ent['column']}' = '{ent['db_value']}'\n"
                
        return system_prompt + schema_context, user_prompt

    def generate_sql(self, system_prompt: str, user_prompt: str) -> str:
        """Invokes the local Qwen-2.5-Coder model inside GPU VRAM."""
        response = ollama.chat(
            model='qwen2.5-coder:7b',
            messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ],
            options={"temperature": 0.0}  # Deterministic generation
        )
        return response['message']['content'].strip()

    def run_self_correction_loop(self, query: str, system_prompt: str, user_prompt: str, db_connection, max_retries: int = 3) -> str:
        """Local parsing, static syntax checking, and execution verification self-correcting agent loop."""
        sql_query = self.generate_sql(system_prompt, user_prompt)
        
        for attempt in range(max_retries):
            # Clean LLM formatting markdown backticks if any
            sql_query = sql_query.replace("```sql", "").replace("```", "").strip()
            
            try:
                # 1. SQL Safety check before static parsing
                is_safe, reason = validate_sql_safety(sql_query)
                if not is_safe:
                    raise SecurityError(reason)
                
                # 2. Business logic validation
                is_valid_logic, biz_reason = validate_min_revenue_question(query, sql_query)
                if not is_valid_logic:
                    raise BusinessLogicError(biz_reason)
                
                # 3. Static Parsing validation (SQLGlot validation)
                sqlglot.parse_one(sql_query)
                
                # 2. Local Database Dry Run using DuckDB EXPLAIN to verify relationships
                cursor = db_connection.cursor()
                cursor.execute(f"EXPLAIN {sql_query}")
                
                # Succeeded! Clean up and return verified SQL
                return sql_query
                
            except (sqlglot.errors.ParseError, Exception) as error:
                print(f"\n[⚠️ Self-Correction] Attempt {attempt+1} failed. SQL error caught:\n {error}")
                
                feedback_prompt = (
                    f"The SQL query generated was INVALID:\n```sql\n{sql_query}\n```\n"
                    f"It crashed with this local error: {str(error)}\n"
                    "Analyze the error, correct conjoin attributes, aggregate groupings, and output ONLY updated SQL."
                )
                sql_query = self.generate_sql(system_prompt, feedback_prompt)
                
        raise ValueError("Failed to generate correct SQL after maximum diagnostic loop retries.")

# =====================================================================
# CONSULTING STAR SCHEMA — QUICK DEMO
# Run: python offline_rag_engine.py
# (Full setup: python setup_rag_index.py  then  python interactive_cli.py)
# =====================================================================
if __name__ == "__main__":
    import os
    from pathlib import Path

    print("\n" + "="*60)
    print("  CONSULTING STAR SCHEMA — RAG PIPELINE DEMO")
    print("="*60)

    DB_PATH    = str(Path(__file__).parent / "consulting_dwh.duckdb")
    MILVUS_PATH = str(Path(__file__).parent / "consulting_milvus.db")

    if not Path(DB_PATH).exists():
        print("[!] consulting_dwh.duckdb not found.")
        print("    Run: python schema_loader.py   first.")
        sys.exit(1)

    if not Path(MILVUS_PATH).exists():
        print("[!] consulting_milvus.db not found.")
        print("    Run: python setup_rag_index.py   first.")
        sys.exit(1)

    engine   = StarSchemaRAGEngine(db_path=MILVUS_PATH)
    duck_conn = duckdb.connect(DB_PATH, read_only=False)

    user_analytical_query = (
        "What is the total gross revenue and net revenue for Banking clients "
        "in the EMEIA region broken down by service line?"
    )
    print(f"\n[*] Query: '{user_analytical_query}'")

    print("\n[*] Step 1: Entity Resolution...")
    resolved_ents = engine.resolve_entities(user_analytical_query)
    for ent in resolved_ents:
        print(f"    → '{ent['db_value']}' in {ent['table']}.{ent['column']} "
              f"(conf: {ent['confidence']:.1%})")

    print("\n[*] Step 2: Schema Routing...")
    routed_tables = engine.route_schema(user_analytical_query, top_k=3)
    for ent in resolved_ents:
        routed_tables.append(ent["table"])
    seen = set()
    routed_tables = [x for x in routed_tables if not (x in seen or seen.add(x))]
    print(f"    Selected: {routed_tables}")

    print("\n[*] Step 3: Join Path Resolution...")
    connected_tables, paths = engine.resolve_join_paths(routed_tables, user_analytical_query)
    print(f"    Subgraph nodes: {connected_tables}")
    print(f"    Join paths    : {len(paths)}")

    print("\n[*] Step 4: Prompt Synthesis...")
    system_p, user_p = engine.assemble_prompt(
        connected_tables, paths, user_analytical_query, resolved_ents
    )

    print("\n[*] Step 5: SQL Generation + Self-Correction Loop...")
    try:
        verified_sql = engine.run_self_correction_loop(
            user_analytical_query, system_p, user_p, duck_conn
        )
        print(f"\n[✓] VERIFIED SQL:\n{verified_sql}\n")

        print("[*] Step 6: Executing on DuckDB...")
        result_df = duck_conn.execute(verified_sql).df()
        print("\n" + "="*60)
        print("  QUERY RESULT")
        print("="*60)
        print(result_df.to_string(index=False))
        print("="*60)
    except Exception as e:
        print(f"[!] Pipeline error: {e}")
    finally:
        duck_conn.close()
