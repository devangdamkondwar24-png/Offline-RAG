"""
setup_rag_index.py
==================
One-time RAG indexing script for the Consulting Star Schema.

Steps:
  1. Load all 80 tables into DuckDB (via schema_loader)
  2. Spin up StarSchemaRAGEngine with the NEW consulting Milvus DB
  3. Register all 80 table DDLs + descriptions into schema_catalog
  4. Register all FK join relationships into the NetworkX join graph
  5. Seed entity resolution values from actual dim table data

Usage:
    python setup_rag_index.py
    python setup_rag_index.py --reset    # Wipe Milvus collections & re-index
"""

import os
import sys
import argparse
import duckdb
from pathlib import Path

# ── project imports ──────────────────────────────────────────────────────────
from schema_loader import load_all_tables, get_table_ddl, DB_PATH
from schema_definitions import TABLE_DESCRIPTIONS, JOIN_RELATIONSHIPS, ENTITY_VALUE_COLUMNS



# ── constants ────────────────────────────────────────────────────────────────
MILVUS_DB_PATH = str(Path(__file__).parent / "consulting_milvus.db")
EMBEDDING_MODEL = "BAAI/bge-large-en-v1.5"


# ── helper: build engine with consulting Milvus DB ───────────────────────────
def build_engine(reset: bool = False):
    """
    Imports and instantiates StarSchemaRAGEngine pointed at the new
    consulting_milvus.db vector store.
    """
    # Import here so the engine module doesn't auto-execute __main__ code
    from offline_rag_engine import StarSchemaRAGEngine

    if reset and Path(MILVUS_DB_PATH).exists():
        import shutil
        shutil.rmtree(MILVUS_DB_PATH)
        print(f"[reset] Deleted old Milvus DB: {MILVUS_DB_PATH}")

    engine = StarSchemaRAGEngine(
        db_path=MILVUS_DB_PATH,
        embedding_model=EMBEDDING_MODEL
    )
    return engine


# ── step 1: ensure DuckDB tables exist ───────────────────────────────────────
def ensure_duckdb(reset: bool = False):
    print("\n[Step 1] Ensuring all 80 tables are in DuckDB...")
    conn = duckdb.connect(DB_PATH)
    load_all_tables(conn, reset=reset)
    conn.close()
    print("[✓] DuckDB ready.\n")
    return duckdb.connect(DB_PATH, read_only=True)


# ── step 2: register table schemas ───────────────────────────────────────────
def register_schemas(engine, duck_conn):
    print("[Step 2] Registering table schemas into Milvus schema_catalog...")
    tables = duck_conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' ORDER BY table_name"
    ).fetchall()

    registered = 0
    skipped = 0
    for (tbl,) in tables:
        ddl = get_table_ddl(duck_conn, tbl)
        desc = TABLE_DESCRIPTIONS.get(tbl, f"Table: {tbl}")
        if not ddl:
            print(f"    [warn] No DDL found for '{tbl}', skipping.")
            skipped += 1
            continue
        engine.register_table(tbl, ddl, desc)
        registered += 1

    print(f"[✓] Registered {registered} tables ({skipped} skipped).\n")


# ── step 3: register join graph ───────────────────────────────────────────────
def register_joins(engine):
    print("[Step 3] Building join graph with all FK relationships...")
    for (fact_tbl, fact_fk, dim_tbl, dim_pk) in JOIN_RELATIONSHIPS:
        engine.register_join(fact_tbl, dim_tbl, fact_fk, dim_pk)

    edge_count = engine.join_graph.number_of_edges()
    print(f"[✓] Join graph: {engine.join_graph.number_of_nodes()} nodes, "
          f"{edge_count} edges.\n")


# ── step 4: seed entity resolution values ────────────────────────────────────
def seed_entity_values(engine, duck_conn):
    print("[Step 4] Seeding entity resolution values from dimension tables...")
    total_seeded = 0

    for (table, column, synonyms) in ENTITY_VALUE_COLUMNS:
        # Check table + column exist in DuckDB
        col_exists = duck_conn.execute("""
            SELECT count(*) FROM information_schema.columns
            WHERE table_name = ? AND column_name = ?
        """, [table, column]).fetchone()[0]

        if not col_exists:
            print(f"    [warn] Column '{table}.{column}' not found, skipping.")
            continue

        # Fetch all distinct non-null values
        try:
            rows = duck_conn.execute(
                f'SELECT DISTINCT CAST("{column}" AS VARCHAR) '
                f'FROM "{table}" WHERE "{column}" IS NOT NULL ORDER BY 1'
            ).fetchall()
        except Exception as e:
            print(f"    [warn] Could not fetch '{table}.{column}': {e}")
            continue

        count = 0
        for (val,) in rows:
            if val and val.strip():
                engine.register_dimension_value(table, column, val.strip(), None)
                count += 1

        print(f"    [✓] {table}.{column}: {count} values seeded")
        total_seeded += count

    print(f"\n[✓] Total entity values seeded: {total_seeded}\n")


# ── step 5: quick smoke test ──────────────────────────────────────────────────
def smoke_test(engine):
    print("[Step 5] Running smoke tests...")

    test_cases = [
        ("Schema routing — revenue",
         "What is the total gross revenue by service line?",
         ["fact_revenue", "dim_service_line"]),
        ("Schema routing — project delivery",
         "Show me projects behind schedule with actual hours exceeding planned hours",
         ["fact_project_delivery", "dim_project"]),
        ("Schema routing — utilization",
         "Which employees have the highest utilization rate?",
         ["fact_utilization", "dim_employee"]),
    ]

    all_passed = True
    for name, query, expected_tables in test_cases:
        routed = engine.route_schema(query, top_k=5)
        found = [t for t in expected_tables if t in routed]
        status = "✓" if found else "✗"
        if not found:
            all_passed = False
        print(f"    [{status}] {name}")
        print(f"         Routed: {routed}")
        print(f"         Expected to find: {expected_tables}")

    resolved = engine.resolve_entities("Banking clients in EMEIA region with high risk")
    print(f"\n    [✓] Entity resolution test:")
    for r in resolved:
        print(f"         → '{r['db_value']}' in {r['table']}.{r['column']} "
              f"(confidence: {r['confidence']:.1%})")

    print(f"\n[{'✓ All tests passed' if all_passed else '✗ Some tests failed'}]\n")


# ── main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Index consulting star schema into RAG engine.")
    parser.add_argument("--reset", action="store_true",
                        help="Wipe existing Milvus DB and re-index from scratch.")
    args = parser.parse_args()

    print("=" * 65)
    print("  CONSULTING STAR SCHEMA — RAG INDEX SETUP")
    print("=" * 65)
    print(f"  DuckDB   : {DB_PATH}")
    print(f"  Milvus   : {MILVUS_DB_PATH}")
    print(f"  Embedder : {EMBEDDING_MODEL}")
    print(f"  Reset    : {args.reset}")
    print("=" * 65)

    # Step 1 – DuckDB
    duck_conn = ensure_duckdb(reset=args.reset)

    # Steps 2–5 – RAG engine
    engine = build_engine(reset=args.reset)

    register_schemas(engine, duck_conn)
    register_joins(engine)
    seed_entity_values(engine, duck_conn)
    smoke_test(engine)

    duck_conn.close()

    print("=" * 65)
    print("  [✓] RAG INDEX SETUP COMPLETE")
    print(f"  Milvus DB saved to: {MILVUS_DB_PATH}")
    print("  Next step: python interactive_cli.py")
    print("=" * 65)
