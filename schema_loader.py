"""
schema_loader.py
================
Loads all 80 CSV files from the 'star schema dataset' folder into a
persistent DuckDB database (consulting_dwh.duckdb).

Usage:
    python schema_loader.py
    python schema_loader.py --reset   # Drop & recreate all tables
"""

import os
import sys
import argparse
import duckdb
from pathlib import Path

# Force UTF-8 output on Windows
if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.buffer)

DATASET_DIR = Path(__file__).parent / "star schema dataset"
DB_PATH = str(Path(__file__).parent / "consulting_dwh.duckdb")


def get_csv_files():
    """Return sorted list of all CSV paths in the dataset directory."""
    return sorted(DATASET_DIR.glob("*.csv"))


def table_name_from_path(csv_path: Path) -> str:
    return csv_path.stem  # e.g. 'fact_revenue'


def load_all_tables(conn: duckdb.DuckDBPyConnection, reset: bool = False):
    """
    Creates one DuckDB table per CSV using DuckDB's native CSV reader.
    If reset=True, drops existing tables first.
    """
    csv_files = get_csv_files()
    print(f"[*] Found {len(csv_files)} CSV files in '{DATASET_DIR}'")

    for csv_path in csv_files:
        tbl = table_name_from_path(csv_path)

        # Check existence
        exists_result = conn.execute(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_name = ?", [tbl]
        ).fetchone()[0]

        if exists_result and not reset:
            print(f"    [skip] Table '{tbl}' already exists.")
            continue

        if exists_result and reset:
            conn.execute(f'DROP TABLE IF EXISTS "{tbl}"')
            print(f"    [drop] Dropped existing table '{tbl}'.")

        # Use DuckDB's CSV auto-inference (handles types automatically)
        csv_str = str(csv_path).replace("\\", "/")
        conn.execute(f"""
            CREATE TABLE "{tbl}" AS
            SELECT * FROM read_csv_auto('{csv_str}', header=true, null_padding=true)
        """)

        row_count = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
        print(f"    [OK] Loaded '{tbl}' -- {row_count:,} rows")

    print(f"\n[OK] All tables loaded into: {DB_PATH}")


def print_schema_summary(conn: duckdb.DuckDBPyConnection):
    """Print a summary of all tables in the DB."""
    tables = conn.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' ORDER BY table_name"
    ).fetchall()

    fact_tables = [t[0] for t in tables if t[0].startswith("fact_")]
    dim_tables  = [t[0] for t in tables if t[0].startswith("dim_")]

    print(f"\n{'='*60}")
    print(f"  DuckDB Schema Summary: {DB_PATH}")
    print(f"{'='*60}")
    print(f"  Fact Tables  : {len(fact_tables)}")
    print(f"  Dim  Tables  : {len(dim_tables)}")
    print(f"  Total Tables : {len(tables)}")
    print(f"{'='*60}")


def get_table_ddl(conn: duckdb.DuckDBPyConnection, table_name: str) -> str:
    """
    Returns a CREATE TABLE DDL string for a given table by inspecting
    DuckDB's information_schema.columns. Used by the RAG indexer.
    """
    cols = conn.execute("""
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_name = ?
        ORDER BY ordinal_position
    """, [table_name]).fetchall()

    if not cols:
        return ""

    col_defs = ",\n    ".join(f"{c[0]}  {c[1]}" for c in cols)
    return f'CREATE TABLE "{table_name}" (\n    {col_defs}\n);'


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load consulting star schema CSVs into DuckDB.")
    parser.add_argument("--reset", action="store_true",
                        help="Drop and recreate all tables from scratch.")
    args = parser.parse_args()

    print("=" * 60)
    print("  CONSULTING STAR SCHEMA — DuckDB Loader")
    print("=" * 60)
    print(f"[*] Target database : {DB_PATH}")
    print(f"[*] Source directory: {DATASET_DIR}\n")

    conn = duckdb.connect(DB_PATH)
    try:
        load_all_tables(conn, reset=args.reset)
        print_schema_summary(conn)
    finally:
        conn.close()
