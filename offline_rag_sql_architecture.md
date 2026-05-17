# Architecture Blueprint: Offline RAG for Enterprise SQL Joins on 100+ Table Star Schemas

Building a local, offline Text-to-SQL (Natural Language to SQL) system capable of executing complex multi-table joins across a database containing **100+ tables** in a **star schema** is one of the most demanding challenges in modern AI engineering. 

When dealing with a schema of this size offline, you face three hard technical barriers:
1. **Context Window Limitations & Attention Degradation**: A schema with 100+ tables (containing thousands of columns, constraints, and descriptions) can exceed 100,000 tokens. Feeding the entire schema into a local LLM (like Llama-3-70B or Qwen-2.5-Coder-32B) degrades execution accuracy, skyrockets inference latency, and causes the model to suffer from "lost-in-the-middle" attention failure.
2. **Join Path Ambiguity**: A star schema consists of massive **Fact Tables** surrounded by dozens of shared, conformed **Dimension Tables** (often highly normalized or outrigger tables). To join them correctly, the model must know the exact join paths without hallucinating relations or creating catastrophic cross-joins.
3. **Semantic Entity Resolution (The Value Mapping Problem)**: Users ask questions using natural language terms (e.g., "Show sales for *Midwest*") that do not match the database values exactly (e.g., conformed region code `'MW'`). An offline system must resolve these entities locally before generating the SQL query.

---

## System Architecture Overview

To solve these challenges, we must move away from the naive "dump schema to prompt" approach. We instead deploy a **Three-Pillar Multi-Agent RAG-to-SQL Pipeline**:

```mermaid
graph TD
    UserQuery[User Natural Language Query] --> Stage1[Stage 1: Intent & Entity Resolution RAG]
    Stage1 --> ValueIndex[(Offline Value Vector DB <br> Chroma/FAISS)]
    Stage1 --> ResolvedEntities[Resolved Entities & Mappings]
    
    ResolvedEntities --> Stage2[Stage 2: Schema Routing & Table Selection]
    Stage2 --> SchemaIndex[(Offline Schema Vector DB)]
    Stage2 --> GraphDb[(NetworkX Join Graph)]
    
    Stage2 --> SubSchema[Sub-Schema & Valid Join Paths]
    
    SubSchema --> Stage3[Stage 3: Prompt Synthesis & SQL Generation]
    Stage3 --> LocalLLM[Offline LLM <br> Qwen-2.5-Coder / Llama-3]
    
    LocalLLM --> GeneratedSQL[Generated SQL Query]
    GeneratedSQL --> Stage4[Stage 4: Offline Execution & Self-Correction]
    Stage4 --> TargetDB[(Target DB: DuckDB/PostgreSQL)]
    
    Stage4 -- SQL Execution Error --> Stage3
    Stage4 -- Success --> FinalResult[Stage 5: Result Explanation & UI]
```

---

## Component Deep Dive

### Pillar 1: Semantic Entity RAG (Value Resolution)
* **Problem**: A user asks: *"What is the gross margin for conformed product category 'Smart Screens' in the rust belt region?"* The database contains categories like `'SMART_DISPLAY'` and regions like `'US_EAST_2'`.
* **Solution**: Build a highly compressed offline vector database (using **ChromaDB** or **FAISS**) containing distinct, unique values of low-to-medium cardinality conformed dimensions (e.g., product names, categories, region names, status codes).
* **Execution**: Before generating SQL, an Entity Extractor agent pulls out query literals, searches the offline vector index, and replaces the vague concepts with exact database literals.

### Pillar 2: Dynamic Schema Routing (Table Selection RAG)
* **Problem**: 100+ tables contain thousands of columns. We must prune the context down to *only* the conformed dimensions and fact tables relevant to the query.
* **Solution**: Two-tiered schema retrieval:
  1. **Semantic Vector Search**: Retrieve the top $N$ tables based on cosine similarity between the user's query and a vector index of table/column descriptions.
  2. **Heuristic Pruning**: Include core "Fact Tables" automatically if their conformed dimensions are retrieved.

### Pillar 3: Graph Topology Routing (Join Path Resolution)
* **Problem**: If the Schema Router selects `fact_sales`, `dim_product`, and `dim_geography`, a raw LLM might struggle to recall the conformed foreign keys or might conjoin them using invalid columns.
* **Solution**: Construct a **Schema Relation Graph** using NetworkX where:
  * **Nodes**: Tables
  * **Edges**: Foreign key constraints (e.g., `fact_sales.product_key -> dim_product.product_key`)
* **Algorithm**: Use a **Steiner Tree** or a shortest-path spanning tree algorithm to find the minimum connected subgraph containing all selected tables. This guarantees that any conformed dimensions are joined to the central fact tables through valid foreign-key pathways, generating the exact intermediate bridge tables if needed.

---

## Python Blueprint Codebase

Below is a complete, production-ready python implementation blueprint of the **Offline Schema Routing & Join Graph Engine**.

### 1. The Schema Graph & Spanning Tree Join Resolver

This module models the 100+ table database as a graph and uses NetworkX to dynamically discover the minimum set of tables and conformed joins needed to link the semantically selected tables.

```python
import networkx as nx
from typing import List, Set, Tuple

class SchemaJoinResolver:
    def __init__(self):
        self.graph = nx.Graph()
        
    def add_table(self, table_name: str):
        self.graph.add_node(table_name)
        
    def add_relation(self, parent_table: str, child_table: str, parent_key: str, child_key: str):
        """Adds a foreign key link between tables."""
        self.graph.add_edge(
            parent_table, 
            child_table, 
            weight=1.0, 
            parent_key=parent_key, 
            child_key=child_key
        )
        
    def find_join_subgraph(self, target_tables: List[str]) -> Tuple[Set[str], List[Tuple[str, str, str, str]]]:
        """
        Finds the minimal spanning tree connecting the target tables.
        Guarantees that conformed joins are mathematically connected.
        """
        # Ensure all target tables exist in our schema graph
        valid_targets = [t for t in target_tables if self.graph.has_node(t)]
        if not valid_targets:
            return set(), []
        
        if len(valid_targets) == 1:
            return {valid_targets[0]}, []

        # Find the approximate Steiner Tree (Minimum Spanning Tree connecting targets)
        try:
            # networkx provides a steiner_tree approximation which is perfect for schema path resolution
            from networkx.algorithms.approximation import steiner_tree
            subgraph = steiner_tree(self.graph, valid_targets, weight='weight')
        except Exception as e:
            # Fallback to pairwise shortest paths if graph is disconnected or tree fails
            subgraph = nx.Graph()
            for i in range(len(valid_targets)):
                for j in range(i + 1, len(valid_targets)):
                    try:
                        path = nx.shortest_path(self.graph, valid_targets[i], valid_targets[j], weight='weight')
                        subgraph.add_nodes_from(path)
                        for u, v in zip(path[:-1], path[1:]):
                            subgraph.add_edge(u, v)
                    except nx.NetworkXNoPath:
                        continue
                        
        # Extract join paths
        join_paths = []
        for u, v in subgraph.edges():
            edge_data = self.graph.get_edge_data(u, v)
            join_paths.append((u, edge_data['parent_key'], v, edge_data['child_key']))
            
        return set(subgraph.nodes()), join_paths

# Example Setup for a Star Schema
resolver = SchemaJoinResolver()

# Fact Table
resolver.add_table("fact_sales")

# conformed Dimensions
resolver.add_table("dim_product")
resolver.add_table("dim_geography")
resolver.add_table("dim_date")
# Outrigger Dimension (Linked to dim_geography)
resolver.add_table("dim_demographics")

# Register conformed joins
resolver.add_relation("fact_sales", "dim_product", "product_key", "product_key")
resolver.add_relation("fact_sales", "dim_geography", "geography_key", "geography_key")
resolver.add_relation("fact_sales", "dim_date", "date_key", "date_key")
resolver.add_relation("dim_geography", "dim_demographics", "geo_id", "geo_id")
```

### 2. Semantic Value Resolution & Table RAG (Using Offline Vector DB)

This script maps user query entities to conformed values and maps query intent to schema metadata using local embedding models.

```python
import os
import chromadb
from chromadb.utils import embedding_functions
from typing import Dict, List, Any

class OfflineMetadataRAG:
    def __init__(self, db_path: str):
        # Initialize a lightweight, high-performance local vector store
        self.client = chromadb.PersistentClient(path=db_path)
        
        # Use an optimal local embedding model (e.g., BGE-M3 or MiniLM-L6-v2)
        # Chroma natively supports ONNX-based local embedding runtimes
        self.embed_fn = embedding_functions.DefaultEmbeddingFunction()
        
        # Collection 1: Database Table Metadata Catalog
        self.table_collection = self.client.get_or_create_collection(
            name="schema_catalog", 
            embedding_function=self.embed_fn
        )
        
        # Collection 2: Conformed Column Distinct Values
        self.value_collection = self.client.get_or_create_collection(
            name="dimension_values", 
            embedding_function=self.embed_fn
        )

    def index_table(self, table_name: str, description: str, schema_ddl: str):
        """Indexes a table's structural and semantic description."""
        self.table_collection.add(
            documents=[f"Table: {table_name}. Description: {description}. Columns: {schema_ddl}"],
            metadatas=[{"table_name": table_name, "ddl": schema_ddl}],
            ids=[table_name]
        )

    def index_dimension_value(self, table: str, column: str, real_value: str, synonym: str = ""):
        """Indexes conformed values for mapping (e.g., 'MW' -> 'Midwest')."""
        doc = f"Table: {table}, Column: {column}, Value: {real_value} {synonym}"
        self.value_collection.add(
            documents=[doc],
            metadatas=[{"table": table, "column": column, "value": real_value}],
            ids=[f"{table}_{column}_{real_value}"]
        )

    def route_schema(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Retrieves candidate tables based on query context."""
        results = self.table_collection.query(query_texts=[query], n_results=top_k)
        candidates = []
        if results and results['metadatas']:
            for meta in results['metadatas'][0]:
                candidates.append(meta)
        return candidates

    def resolve_entities(self, query: str, score_threshold: float = 0.5) -> List[Dict[str, Any]]:
        """Matches query segments to true DB values."""
        results = self.value_collection.query(query_texts=[query], n_results=3)
        mappings = []
        if results and results['metadatas']:
            for doc, meta, distance in zip(results['documents'][0], results['metadatas'][0], results['distances'][0]):
                # Chroma returns squared L2 distance: lower is better
                if distance < score_threshold:
                    mappings.append({
                        "matched_text": doc,
                        "table": meta["table"],
                        "column": meta["column"],
                        "db_value": meta["value"],
                        "confidence": 1 - distance
                    })
        return mappings
```

### 3. Sub-Schema DDL Generator (Context Minimizer)

Once the tables are routed and join paths resolved, we assemble a tightly bounded DDL payload. The resulting prompt is ultra-compact and highly descriptive.

```python
def generate_minimal_schema_prompt(
    selected_tables: Set[str], 
    join_paths: List[Tuple[str, str, str, str]], 
    table_metadata: Dict[str, str]
) -> str:
    """
    Generates a prompt context containing ONLY the conjoined sub-schema.
    Ensures the context size is small enough for localized high-accuracy offline LLMs.
    """
    prompt = "### TARGET DATABASE SUB-SCHEMA\n\n"
    
    # 1. Provide schemas of target conformed tables
    for table in selected_tables:
        if table in table_metadata:
            prompt += f"--- SCHEMA FOR TABLE: {table} ---\n"
            prompt += f"{table_metadata[table]}\n\n"
            
    # 2. Provide the exact join paths explicitly so the LLM doesn't guess conformed keys
    if join_paths:
        prompt += "### STRICT JOIN RELATIONS\n"
        prompt += "To answer this query, join tables exactly on the following conformed pathways:\n"
        for parent, parent_key, child, child_key in join_paths:
            prompt += f"  * {parent}.{parent_key} = {child}.{child_key}\n"
        prompt += "\n"
        
    return prompt
```

---

## The Execution Pipeline: End-to-End Orchestration

Here is how the entire system executes a user's analytical query locally:

```python
# 1. Sample conformed table schemas
metadata_catalog = {
    "fact_sales": "CREATE TABLE fact_sales (\n  sale_id INT PRIMARY KEY,\n  product_key INT,\n  geography_key INT,\n  date_key INT,\n  gross_amount DECIMAL,\n  net_amount DECIMAL\n);",
    "dim_product": "CREATE TABLE dim_product (\n  product_key INT PRIMARY KEY,\n  product_name VARCHAR,\n  category VARCHAR,\n  brand VARCHAR\n);",
    "dim_geography": "CREATE TABLE dim_geography (\n  geography_key INT PRIMARY KEY,\n  region VARCHAR,\n  country VARCHAR,\n  state VARCHAR\n);",
    "dim_demographics": "CREATE TABLE dim_demographics (\n  geo_id INT PRIMARY KEY,\n  median_income DECIMAL,\n  population INT\n);"
}

def execute_offline_text_to_sql_pipeline(user_query: str, rag_engine: OfflineMetadataRAG, join_resolver: SchemaJoinResolver) -> str:
    # --- STAGE 1: ENTITY RESOLUTION ---
    # Find matching values (e.g. mapping "Rust Belt" or "Midwest" to true conformed categories)
    resolved_values = rag_engine.resolve_entities(user_query)
    
    # --- STAGE 2: SEMANTIC SCHEMA ROUTING ---
    # Fetch candidate tables matching search semantic criteria
    candidates = rag_engine.route_schema(user_query, top_k=3)
    candidate_table_names = [c['table_name'] for c in candidates]
    
    # --- STAGE 3: JOIN TOPOLOGY PATH RESOLUTION ---
    # Add any tables containing resolved conformed filters
    for val in resolved_values:
        candidate_table_names.append(val['table'])
    
    # Deduplicate and find conjoined path subgraph
    target_tables = list(set(candidate_table_names))
    connected_tables, join_paths = join_resolver.find_join_subgraph(target_tables)
    
    # --- STAGE 4: SUB-SCHEMA GENERATION ---
    schema_context = generate_minimal_schema_prompt(
        selected_tables=connected_tables,
        join_paths=join_paths,
        table_metadata=metadata_catalog
    )
    
    # --- STAGE 5: SYSTEM PROMPT SYNTHESIS ---
    system_prompt = (
        "You are an expert offline SQL coder. Output ONLY valid SQL inside a markdown block. "
        "Do not write explanations. Do not hypothesize columns. Use conformed joins explicitly.\n\n"
        f"{schema_context}"
    )
    
    user_prompt = f"Query: {user_query}\n"
    if resolved_values:
        user_prompt += "Ensure you map these user values to the exact database literals:\n"
        for val in resolved_values:
            user_prompt += f"  - Use '{val['db_value']}' in column {val['table']}.{val['column']}\n"
            
    # Send system_prompt + user_prompt to local LLM via llama.cpp, vLLM, or Ollama...
    return f"--- COMPACT PROMPT PASSED TO LOCAL LLM ---\n\n{system_prompt}\n\n{user_prompt}"

# Initialize database mapping RAG engine in local memory/file
rag = OfflineMetadataRAG(db_path="./offline_rag_db")

# Seed metadata vector store for testing
rag.index_table("fact_sales", "Transaction sales, gross revenues, and purchase keys", metadata_catalog["fact_sales"])
rag.index_table("dim_product", "Product categories, conformed item descriptions, brands", metadata_catalog["dim_product"])
rag.index_table("dim_geography", "Geographical conformed mapping including country, region, state", metadata_catalog["dim_geography"])
rag.index_table("dim_demographics", "Demographics info, median income, local population", metadata_catalog["dim_demographics"])

# Seed some conformed dimension value synonyms
rag.index_dimension_value("dim_geography", "region", "Midwest", "Rust Belt Heartlands Great Lakes")

# Run Pipeline
test_query = "What is the net amount of conformed product sales in the Rust Belt region?"
final_payload = execute_offline_text_to_sql_pipeline(test_query, rag, resolver)
print(final_payload)
```

---

## Offline SQL Self-Correction Loop

Offline models, even specialized coders, will occasionally hallucinate functions, fail on group by rules, or output incorrect aliases. You must implement an **SQL Execution & Self-Correction Agent Loop**:

```mermaid
sequenceDiagram
    participant Pipeline as Orchestrator
    participant LLM as Local LLM
    participant DB as Target DB (DuckDB/SQL)
    
    Pipeline->>LLM: Send sub-schema, resolved entities, and query
    LLM->>Pipeline: Return SQL string
    Pipeline->>Pipeline: Parse SQL (using SQLGlot)
    alt Parse/Syntax Error
        Pipeline->>LLM: Send SQL + Syntax error feedback
        LLM->>Pipeline: Return Corrected SQL
    end
    Pipeline->>DB: Dry-run Query (EXPLAIN / LIMIT 0)
    alt Execution Runtime Error
        Pipeline->>LLM: Send SQL + Database execution error logs
        LLM->>Pipeline: Return Self-Corrected SQL
    else Success
        Pipeline->>DB: Execute Query & retrieve tabular results
    end
```

### Self-Correction Code Pattern

Using python libraries like `sqlglot` allows you to validate SQL offline *before* sending it to the database:

```python
import sqlglot

def dry_run_and_correct(sql_query: str, db_connection, llm_client, system_prompt: str, max_retries: int = 3) -> str:
    """Executes a dry-run loop to correct syntactical and relational SQL bugs."""
    current_sql = sql_query
    
    for attempt in range(max_retries):
        try:
            # 1. Static validation using sqlglot (offline parser)
            sqlglot.parse_one(current_sql)
            
            # 2. Database validation dry-run (EXPLAIN verifies structural validity without pulling massive dataset)
            cursor = db_connection.cursor()
            cursor.execute(f"EXPLAIN {current_sql}")
            
            # If both succeed, sql is perfectly safe to execute
            return current_sql
            
        except (sqlglot.errors.ParseError, Exception) as error:
            print(f"[Self-Correction] Attempt {attempt+1} failed. Error: {str(error)}")
            
            # Feed the broken SQL and the exact stack trace back to the LLM
            correction_prompt = (
                f"The following SQL query was generated but is INVALID:\n```sql\n{current_sql}\n```\n"
                f"It failed with this error:\n{str(error)}\n"
                f"Please fix the syntax, conformed join conditions, or missing columns. Output ONLY corrected SQL."
            )
            
            # Request corrected SQL from offline LLM
            current_sql = llm_client.generate(system_prompt, correction_prompt)
            
    raise ValueError("Failed to construct valid SQL after max self-correction retries.")
```

---

## Best Hardware & Model Stack for Offline Deployment

For fully local performance, your choice of models and runtimes determines success.

### 1. The Best Offline LLMs for SQL (GGUF/ExLlamaV2/HF)
* **Qwen-2.5-Coder-32B-Instruct** (🏆 *Top Pick*): Currently outperforms many proprietary cloud models on Text-to-SQL tasks. It fits comfortably on a single RTX 3090/4090 (24GB VRAM) using 4-bit/5-bit quantization.
* **DeepSeek-Coder-33B-Instruct**: Exceptional mathematical and logical reasoning; highly reliable for complex star schema joins and CTE structure generation.
* **Llama-3-70B-Instruct-GGUF** (via Ollama or Llama.cpp): If you have access to larger server nodes (e.g., dual 3090s/4090s or Mac Studio with 64GB+ unified memory), Llama-3-70B provides world-class schema routing and structured output conformity.
* **CodeLlama-13B / Llama-3-8B-Instruct**: Best suited if you are restricted to CPU-only or low-end edge GPUs (8GB-12GB VRAM), but will require heavier few-shot prompt injection.

### 2. High-Performance Local Execution Runtimes
* **vLLM**: The industry standard for local high-throughput serving, using PagedAttention to minimize memory footprint. Use it to host your local SQL model as an OpenAI-compatible API endpoint.
* **Ollama / Llama.cpp**: Perfect for easy, robust cross-platform developer deployment.
* **ChromaDB**: Lightweight, embedded vector store that runs entirely in-process inside your Python codebase, ideal for fully offline setups.

### 3. Local Analytical Database Engine
* **DuckDB**: The ultimate offline analytical database. It runs completely inside your process, reads Parquet, CSV, or SQLite databases directly, and handles complex analytical joins (OLAP) on local machines at blazing speeds.

---

## Star Schema Optimization Best Practices

When designing your metadata and database to work seamlessly with NL2SQL, adhere to these three rules:

1. **Explicit Semantic Column Naming**: Avoid highly abbreviated column names (like `cust_dnm_idx`). Use conformed, expressive names like `customer_demographics_index` or leverage dynamic schema aliases inside the RAG catalog metadata.
2. **Metadata annotations in DDL**: Append inline comments inside your schema generation. Instead of just `category VARCHAR`, use `category VARCHAR, -- Product conformed category (e.g., 'Smart Home', 'Appliances')`. Local models parse DDL comments with exceptional fidelity.
3. **Establish a Semantic Layer**: If the star schema has conformed metric definitions (like *"YoY Net Margins"*), do not force the LLM to calculate math on raw columns. Define a minimal conformed **Semantic Layer** (such as dbt models, Cube.js, or SQL views) so the LLM can query high-level views (e.g., `view_sales_summary`) instead of joining 10 raw tables.
