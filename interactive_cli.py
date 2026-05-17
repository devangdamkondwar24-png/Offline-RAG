"""
interactive_cli.py
==================
Interactive offline RAG-to-SQL shell for the Consulting Star Schema.
Fully offline — uses local embeddings (BGE-Large) + Ollama LLM + DuckDB.

Usage:
    $env:PYTHONUTF8=1; .\\env\\Scripts\\python.exe interactive_cli.py

Commands inside the shell:
    <any natural language query>   — run full RAG pipeline
    .tables                        — list all 80 tables
    .facts                         — list only the 20 fact tables
    .dims                          — list only the 60 dimension tables
    .sql  <sql>                    — run raw SQL directly on DuckDB
    .schema <table_name>           — show DDL for a table
    .route <query>                 — show schema routing only (no LLM)
    .entities <query>              — show entity resolution only (no LLM)
    .help                          — show this help
    exit / quit                    — exit the shell
"""

import sys
import os
import time
import re
import duckdb
from pathlib import Path
from typing import Optional, Tuple
from offline_rag_engine import validate_sql_safety

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR    = Path(__file__).parent
DB_PATH     = str(BASE_DIR / "consulting_dwh.duckdb")
MILVUS_PATH = str(BASE_DIR / "consulting_milvus.db")

# ---------------------------------------------------------------------------
# ASCII-only banner (safe for Windows cp1252 terminals)
# ---------------------------------------------------------------------------
BANNER = """
===========================================================================
  CONSULTING STAR SCHEMA  --  Offline RAG-to-SQL Interactive Shell
===========================================================================
  Database  : 80 tables  (20 Fact + 60 Dimension)
  Embedder  : BAAI/bge-large-en-v1.5  (local, offline)
  LLM       : qwen2.5-coder:7b  via Ollama  (local, offline)
  Vector DB : Milvus Lite  (local file)
  SQL Engine: DuckDB  (in-process, columnar)
===========================================================================
  Type your query in plain English, or type .help for commands.
  Type 'exit' or 'quit' to leave.
===========================================================================
"""

HELP_TEXT = """
COMMANDS
--------
  <natural language query>     Full RAG pipeline: embed -> route -> join graph
                               -> LLM SQL gen -> self-correct -> execute

  .tables                      List all 80 tables in the DWH
  .facts                       List the 20 fact tables
  .dims                        List the 60 dimension tables
  .schema <table>              Show CREATE TABLE DDL for a table
  .sql <sql statement>         Run raw SQL directly on DuckDB
  .route <query>               Schema routing only (no LLM, fast)
  .entities <query>            Entity resolution only (no LLM, fast)
  .pipeline <query>            Full pipeline but SKIP LLM -- show prompt only
  .help                        Show this help
  exit / quit                  Exit the shell

EXAMPLE QUERIES
---------------
  What is the total gross revenue by service line for Banking clients?
  Which projects have actual hours greater than planned hours?
  Show average utilization rate by office for employees in Consulting?
  How many high-priority issues have been open for more than 30 days?
  What is the total invoice amount vs paid amount for Technology clients?
"""

# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
SEP  = "-" * 75
SEP2 = "=" * 75

def hdr(text: str):
    print(f"\n{SEP}")
    print(f"  {text}")
    print(SEP)

def ok(text: str):
    print(f"  [OK]  {text}")

def info(text: str):
    print(f"  [>>]  {text}")

def warn(text: str):
    print(f"  [!!]  {text}")

def err(text: str):
    print(f"  [XX]  {text}")

def timing(label: str, elapsed: float):
    print(f"  [T]   {label}: {elapsed:.2f}s")


def validate_and_classify_input(user_input: str) -> Tuple[bool, str]:
    """Validates user input length and classifies intent to filter out system commands, tracebacks, and code."""
    if not user_input or not user_input.strip():
        return False, "Input query cannot be empty."
        
    cleaned = user_input.strip()
    
    # --- Part 1: Basic Input Validation ---
    if len(cleaned) < 5:
        return False, "Your query is too short. Please ask a complete question (minimum 5 characters)."
    if len(cleaned) > 500:
        return False, "Your query is too long (maximum 500 characters). Please simplify your question."
        
    # --- Part 2: Intent Classification Heuristics ---
    cleaned_lower = cleaned.lower()
    
    # 1. Shell/CLI execution commands
    shell_command_prefixes = (
        ".\\", "./", "python ", "python.exe", "pip ", "git ", "taskkill", "set ", 
        "export ", "cmd.exe", "powershell", "env\\", "env/", "c:\\", "c:/"
    )
    if cleaned_lower.startswith(shell_command_prefixes):
        return False, "System command execution detected instead of a natural language query. RAG query aborted."
        
    # Drive letter path pattern check (e.g. C:\... or c:/...)
    if re.search(r'\b[a-zA-Z]:\\', cleaned_lower) or re.search(r'\b[a-zA-Z]:/', cleaned_lower):
        return False, "System file path detected in query."
        
    # Common terminal commands or copy-paste errors
    if any(cmd in cleaned_lower for cmd in ("interactive_cli.py", "setup_environment", "requirements.txt", "deactivate", "activate.bat")):
        return False, "CLI script name or shell keyword detected. Please type a database query in plain English."

    # 2. Log Output & Error Tracebacks
    log_prefixes = ("i0517", "e0517", "w0517", "d0517", "traceback (most recent call", "got goaway", "received a goaway")
    if cleaned_lower.startswith(log_prefixes) or "error:" in cleaned_lower or "exception:" in cleaned_lower:
        return False, "Log dump or system error trace detected instead of a natural language query."

    # 3. Source Code snippets
    code_signatures = ("class ", "def ", "import ", "from offline_rag_engine", "import ollama", "duckdb.connect")
    if any(sig in cleaned_lower for sig in code_signatures):
        return False, "Programming code snippet detected. Please enter an analytical question about the database."

    # 4. Strict Database Queries Validation:
    words = [w for w in re.split(r'\W+', cleaned_lower) if w]
    if len(words) < 2:
        return False, "Please enter a multi-word question or report request."
        
    return True, ""


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------
def cmd_tables(duck_conn: duckdb.DuckDBPyConnection):
    hdr("ALL 80 TABLES IN DWH")
    rows = duck_conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema='main' ORDER BY table_name"
    ).fetchall()
    facts = [r[0] for r in rows if r[0].startswith("fact_")]
    dims  = [r[0] for r in rows if r[0].startswith("dim_")]
    print(f"\n  FACT TABLES ({len(facts)}):")
    for i, t in enumerate(facts, 1):
        print(f"    {i:02d}. {t}")
    print(f"\n  DIMENSION TABLES ({len(dims)}):")
    for i, t in enumerate(dims, 1):
        print(f"    {i:02d}. {t}")


def cmd_facts(duck_conn: duckdb.DuckDBPyConnection):
    hdr("FACT TABLES (20)")
    rows = duck_conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema='main' AND table_name LIKE 'fact_%' ORDER BY table_name"
    ).fetchall()
    for i, (t,) in enumerate(rows, 1):
        count = duck_conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        print(f"  {i:02d}. {t:<40} {count:>6,} rows")


def cmd_dims(duck_conn: duckdb.DuckDBPyConnection):
    hdr("DIMENSION TABLES (60)")
    rows = duck_conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema='main' AND table_name LIKE 'dim_%' ORDER BY table_name"
    ).fetchall()
    for i, (t,) in enumerate(rows, 1):
        count = duck_conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        print(f"  {i:02d}. {t:<40} {count:>6,} rows")


def cmd_schema(duck_conn: duckdb.DuckDBPyConnection, table_name: str):
    if not table_name:
        warn("Usage: .schema <table_name>")
        return
    hdr(f"DDL: {table_name}")
    cols = duck_conn.execute("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_name = ?
        ORDER BY ordinal_position
    """, [table_name]).fetchall()
    if not cols:
        warn(f"Table '{table_name}' not found.")
        return
    print(f"\n  CREATE TABLE {table_name} (")
    for c in cols:
        nullable = "" if c[2] == "YES" else " NOT NULL"
        print(f"    {c[0]:<35} {c[1]}{nullable}")
    print("  );")
    count = duck_conn.execute(f'SELECT COUNT(*) FROM "{table_name}"').fetchone()[0]
    print(f"\n  Rows: {count:,}")


def cmd_raw_sql(duck_conn: duckdb.DuckDBPyConnection, sql: str):
    if not sql.strip():
        warn("Usage: .sql <sql statement>")
        return
    hdr("RAW SQL EXECUTION")
    print(f"\n  Query: {sql[:100]}{'...' if len(sql)>100 else ''}\n")
    t0 = time.time()
    try:
        df = duck_conn.execute(sql).df()
        elapsed = time.time() - t0
        if df.empty:
            info("Query returned 0 rows.")
        else:
            print(df.to_string(index=False, max_rows=50))
        timing("DuckDB execution", elapsed)
    except Exception as e:
        err(f"SQL Error: {e}")


def cmd_route(engine, query: str):
    if not query.strip():
        warn("Usage: .route <query>")
        return
    hdr(f"SCHEMA ROUTING: {query[:60]}")
    t0 = time.time()
    routed = engine.route_schema(query, top_k=8)
    elapsed = time.time() - t0
    print(f"\n  Top-8 semantically matched tables:")
    for i, t in enumerate(routed, 1):
        print(f"    {i}. {t}")
    timing("Routing (embed + Milvus search)", elapsed)


def cmd_entities(engine, query: str):
    if not query.strip():
        warn("Usage: .entities <query>")
        return
    hdr(f"ENTITY RESOLUTION: {query[:60]}")
    t0 = time.time()
    resolved = engine.resolve_entities(query, threshold=0.6)
    elapsed = time.time() - t0
    if resolved:
        print(f"\n  Matched {len(resolved)} entity value(s):")
        for r in resolved:
            print(f"    -> '{r['db_value']}'  in  {r['table']}.{r['column']}"
                  f"  (confidence: {r['confidence']:.1%})")
    else:
        info("No entity matches found above threshold 0.6.")
    timing("Entity resolution (embed + Milvus search)", elapsed)


def cmd_pipeline_no_llm(engine, duck_conn, query: str):
    """Run everything except LLM — show what would be sent to the model."""
    if not query.strip():
        warn("Usage: .pipeline <query>")
        return
    hdr(f"PIPELINE DRY-RUN (no LLM): {query[:60]}")

    t0 = time.time()
    resolved = engine.resolve_entities(query, threshold=0.6)
    t1 = time.time()
    routed = engine.route_schema(query, top_k=5)
    for r in resolved:
        routed.append(r["table"])
    seen = set()
    routed = [x for x in routed if not (x in seen or seen.add(x))]
    t2 = time.time()
    connected, paths = engine.resolve_join_paths(routed, query)
    t3 = time.time()
    sys_p, usr_p = engine.assemble_prompt(connected, paths, query, resolved)
    t4 = time.time()

    print(f"\n  [1] Entity Resolution ({t1-t0:.2f}s):")
    if resolved:
        for r in resolved:
            print(f"       '{r['db_value']}' -> {r['table']}.{r['column']} "
                  f"(conf: {r['confidence']:.1%})")
    else:
        print("       (none above threshold)")

    print(f"\n  [2] Schema Routing ({t2-t1:.2f}s):")
    print(f"       Candidate tables: {routed}")

    print(f"\n  [3] Join Graph ({t3-t2:.2f}s):")
    print(f"       Connected subgraph: {sorted(connected)}")
    for (a, ka, b, kb) in paths:
        print(f"         {a}.{ka} = {b}.{kb}")

    print(f"\n  [4] System Prompt ({t4-t3:.2f}s):")
    lines = sys_p.split("\n")
    for line in lines[:40]:
        print(f"       {line}")
    if len(lines) > 40:
        print(f"       ... ({len(lines)-40} more lines)")

    print(f"\n  [5] User Prompt:")
    for line in usr_p.split("\n"):
        print(f"       {line}")

    total = t4 - t0
    timing("Total pipeline (no LLM)", total)


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------
def run_full_pipeline(engine, duck_conn: duckdb.DuckDBPyConnection, query: str):
    hdr(f"PROCESSING QUERY")
    print(f"  Query: {query}\n")

    # --- Step 1: Entity Resolution ---
    info("Step 1/5  Entity Resolution...")
    t0 = time.time()
    resolved = engine.resolve_entities(query, threshold=0.6)
    t1 = time.time()
    if resolved:
        print(f"           Matched {len(resolved)} entity value(s):")
        for r in resolved:
            print(f"             '{r['db_value']}' -> {r['table']}.{r['column']}"
                  f"  (conf: {r['confidence']:.1%})")
    else:
        print("           No entity matches found.")
    timing("Entity resolution", t1 - t0)

    # --- Step 2: Schema Routing ---
    info("Step 2/5  Schema Routing (top-5 tables)...")
    t0 = time.time()
    routed = engine.route_schema(query, top_k=5)
    for r in resolved:
        routed.append(r["table"])
    seen = set()
    routed = [x for x in routed if not (x in seen or seen.add(x))]
    t1 = time.time()
    print(f"           Selected tables: {routed}")
    timing("Schema routing", t1 - t0)

    # --- Step 3: Join Graph ---
    info("Step 3/5  Join Path Resolution...")
    t0 = time.time()
    connected, paths = engine.resolve_join_paths(routed, query)
    t1 = time.time()
    print(f"           Subgraph: {sorted(connected)}")
    print(f"           Join paths ({len(paths)}):")
    for (a, ka, b, kb) in paths:
        print(f"             {a}.{ka} = {b}.{kb}")
    timing("Join graph traversal", t1 - t0)

    # --- Step 4: Prompt Synthesis ---
    info("Step 4/5  Building LLM Prompt...")
    sys_p, usr_p = engine.assemble_prompt(connected, paths, query, resolved)
    token_estimate = len((sys_p + usr_p).split()) * 1.3
    print(f"           Context size: ~{token_estimate:.0f} tokens")

    # --- Step 5: SQL Generation + Self-Correction ---
    info("Step 5/5  LLM SQL Generation + Self-Correction Loop...")
    print("           (This may take 30-120s on CPU, 2-8s on GPU)")
    t0 = time.time()
    try:
        verified_sql = engine.run_self_correction_loop(
            query, sys_p, usr_p, duck_conn, max_retries=3
        )
        t1 = time.time()
        timing("LLM generation + validation", t1 - t0)

        print(f"\n{SEP2}")
        print("  VERIFIED SQL:")
        print(SEP2)
        print(verified_sql)
        print(SEP2)

        # --- Execute ---
        info("Executing on DuckDB...")
        t0 = time.time()
        df = duck_conn.execute(verified_sql).df()
        t1 = time.time()
        timing("DuckDB execution", t1 - t0)

        if df.empty:
            print("\n  Result: 0 rows returned.")
        else:
            print(f"\n  Result: {len(df)} rows x {len(df.columns)} columns\n")
            print(SEP2)
            # pretty-print, max 30 rows
            pd_opts = {
                "display.max_rows": 30,
                "display.max_columns": 20,
                "display.width": 120,
                "display.max_colwidth": 30,
            }
            import pandas as pd
            with pd.option_context(*[x for pair in pd_opts.items() for x in pair]):
                print(df.to_string(index=False))
            print(SEP2)
            if len(df) > 30:
                print(f"  (showing 30 of {len(df)} rows)")

    except Exception as e:
        err(f"Pipeline failed: {e}")
        import traceback
        print(traceback.format_exc())


# ---------------------------------------------------------------------------
# Shell router
# ---------------------------------------------------------------------------
def dispatch(engine, duck_conn, user_input: str) -> bool:
    """Returns False when the user wants to exit."""
    line = user_input.strip()
    if not line:
        return True
    lower = line.lower()

    if lower in ("exit", "quit", "q"):
        print("\n  Goodbye! (offline session ended)\n")
        return False

    elif lower == ".help":
        print(HELP_TEXT)

    elif lower == ".tables":
        cmd_tables(duck_conn)

    elif lower == ".facts":
        cmd_facts(duck_conn)

    elif lower == ".dims":
        cmd_dims(duck_conn)

    elif lower.startswith(".schema "):
        cmd_schema(duck_conn, line[8:].strip())

    elif lower.startswith(".sql "):
        sql = line[5:].strip()
        is_safe, reason = validate_sql_safety(sql)
        if not is_safe:
            err(f"SQL Safety Interception: {reason}")
            return True
        cmd_raw_sql(duck_conn, sql)

    elif lower.startswith(".route "):
        cmd_route(engine, line[7:].strip())

    elif lower.startswith(".entities "):
        cmd_entities(engine, line[10:].strip())

    elif lower.startswith(".pipeline "):
        query = line[10:].strip()
        is_valid, reason = validate_and_classify_input(query)
        if not is_valid:
            warn(f"Input Interception: {reason}")
            return True
        cmd_pipeline_no_llm(engine, duck_conn, query)

    else:
        # Natural language query → validation + intent classification → full RAG pipeline
        is_valid, reason = validate_and_classify_input(line)
        if not is_valid:
            warn(f"Input Interception: {reason}")
            return True
        run_full_pipeline(engine, duck_conn, line)

    return True


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------
def startup_checks() -> bool:
    """Verify prerequisites exist before loading models."""
    ok_flag = True
    for path, label, cmd in [
        (DB_PATH,     "DuckDB (consulting_dwh.duckdb)",    "python schema_loader.py"),
        (MILVUS_PATH, "Milvus DB (consulting_milvus.db)",  "python setup_rag_index.py"),
    ]:
        if not Path(path).exists():
            err(f"{label} not found!")
            info(f"Run first: {cmd}")
            ok_flag = False
    return ok_flag


def main():
    print(BANNER)

    if not startup_checks():
        sys.exit(1)

    # Load engine (BGE model downloads/loads here — takes ~15s first time)
    print("  Loading BGE-Large embedding model (offline)...")
    t0 = time.time()
    from offline_rag_engine import StarSchemaRAGEngine
    engine = StarSchemaRAGEngine(db_path=MILVUS_PATH)
    t1 = time.time()
    ok(f"Embedding engine loaded in {t1-t0:.1f}s")

    # Connect DuckDB (read-write for EXPLAIN)
    print("  Connecting to DuckDB...")
    duck_conn = duckdb.connect(DB_PATH)
    tbl_count = duck_conn.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_schema='main'"
    ).fetchone()[0]
    ok(f"DuckDB connected -- {tbl_count} tables available")

    # Check Ollama
    print("  Checking Ollama connectivity...")
    try:
        import ollama
        models = ollama.list()
        model_names = [m.get("name", m.get("model", "?")) for m in models.get("models", [])]
        if any("qwen2.5-coder" in n for n in model_names):
            ok(f"Ollama running -- qwen2.5-coder found")
        else:
            warn(f"Ollama running but qwen2.5-coder not found. Pull it with:")
            info("  ollama pull qwen2.5-coder:7b")
            warn("LLM queries will fail until the model is available.")
    except Exception as e:
        warn(f"Ollama not reachable: {e}")
        info("Start Ollama first: ollama serve")

    print(f"\n  Ready! Type .help for commands or enter your query.\n")
    print(SEP)

    # Interactive loop
    while True:
        try:
            user_input = input("\n  Consulting-RAG > ").strip()
            should_continue = dispatch(engine, duck_conn, user_input)
            if not should_continue:
                break
        except KeyboardInterrupt:
            print("\n\n  Interrupted. Type 'exit' to quit.\n")
        except EOFError:
            break

    duck_conn.close()


if __name__ == "__main__":
    main()
