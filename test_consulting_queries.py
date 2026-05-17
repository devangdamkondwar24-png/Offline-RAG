"""
test_consulting_queries.py
==========================
End-to-end validation of the Consulting Star Schema RAG pipeline.
Runs 20 representative queries — one per fact table — and reports
routing accuracy and SQL generation success.

Usage:
    python test_consulting_queries.py
    python test_consulting_queries.py --sql-only    # skip SQL gen, just test routing
"""

import sys
import argparse
import duckdb
from pathlib import Path

if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.buffer)

DB_PATH     = str(Path(__file__).parent / "consulting_dwh.duckdb")
MILVUS_PATH = str(Path(__file__).parent / "consulting_milvus.db")

# ---------------------------------------------------------------------------
# TEST CASES  (query, expected_tables_subset, fact_table_context)
# ---------------------------------------------------------------------------
TEST_CASES = [
    # 1. fact_revenue
    (
        "What is the total gross revenue and net revenue for Banking industry "
        "clients in the EMEIA region, broken down by service line?",
        ["fact_revenue", "dim_client", "dim_service_line"],
        "fact_revenue"
    ),
    # 2. fact_project_delivery
    (
        "Which projects have actual hours exceeding planned hours and are less "
        "than 50% complete? Show project name and manager.",
        ["fact_project_delivery", "dim_project", "dim_manager"],
        "fact_project_delivery"
    ),
    # 3. fact_expense
    (
        "What is the total expense amount by expense type for employees in "
        "the Bengaluru office in the last quarter?",
        ["fact_expense", "dim_employee", "dim_expense_type"],
        "fact_expense"
    ),
    # 4. fact_timesheet
    (
        "Show the total billable hours and non-billable hours per engagement "
        "for all active consulting engagements.",
        ["fact_timesheet", "dim_engagement", "dim_employee"],
        "fact_timesheet"
    ),
    # 5. fact_budget
    (
        "Which projects have approved budget amounts greater than their planned "
        "budget? List them by cost centre.",
        ["fact_budget", "dim_project", "dim_cost_center"],
        "fact_budget"
    ),
    # 6. fact_forecast
    (
        "What is the total forecast amount versus forecast margin for each "
        "scenario in the current forecast cycle?",
        ["fact_forecast", "dim_scenario", "dim_forecast_version"],
        "fact_forecast"
    ),
    # 7. fact_invoice
    (
        "Show total invoice amount, paid amount, and outstanding amount "
        "per client for invoices that are not yet fully paid.",
        ["fact_invoice", "dim_client", "dim_invoice"],
        "fact_invoice"
    ),
    # 8. fact_payment
    (
        "What is the total tax amount collected per payment method across "
        "all legal entities?",
        ["fact_payment", "dim_payment_method", "dim_legal_entity"],
        "fact_payment"
    ),
    # 9. fact_contract
    (
        "List all contracts where remaining value is less than 20% of "
        "contract value, grouped by service line.",
        ["fact_contract", "dim_contract", "dim_service_line"],
        "fact_contract"
    ),
    # 10. fact_sales_pipeline
    (
        "What is the total expected revenue and weighted revenue by market "
        "region for deals sourced through digital channels?",
        ["fact_sales_pipeline", "dim_market", "dim_channel"],
        "fact_sales_pipeline"
    ),
    # 11. fact_client_interaction
    (
        "How many client interactions were held per client in the last 6 months "
        "and what was the average interaction duration?",
        ["fact_client_interaction", "dim_client", "dim_meeting_type"],
        "fact_client_interaction"
    ),
    # 12. fact_utilization
    (
        "What is the average utilization percentage by service line and office "
        "for employees in the high utilization band?",
        ["fact_utilization", "dim_employee", "dim_service_line", "dim_utilization_band"],
        "fact_utilization"
    ),
    # 13. fact_training
    (
        "Which employees completed mandatory training with a score below 70? "
        "Show employee name, training name, and score.",
        ["fact_training", "dim_employee", "dim_training"],
        "fact_training"
    ),
    # 14. fact_recruitment
    (
        "What is the average days in stage for each recruitment stage, "
        "and what is the average offer amount by job family?",
        ["fact_recruitment", "dim_recruitment_stage", "dim_job_role"],
        "fact_recruitment"
    ),
    # 15. fact_risk_assessment
    (
        "Show the top 10 client risk assessments with the highest residual "
        "risk scores, including process and system details.",
        ["fact_risk_assessment", "dim_client", "dim_process", "dim_system"],
        "fact_risk_assessment"
    ),
    # 16. fact_audit_testing
    (
        "What is the average control effectiveness score by control type "
        "for engagements with high-rated audit findings?",
        ["fact_audit_testing", "dim_control", "dim_finding"],
        "fact_audit_testing"
    ),
    # 17. fact_data_quality
    (
        "Which data domains have a quality score below 80%? Show records "
        "checked, records failed, and the data owner.",
        ["fact_data_quality", "dim_data_domain", "dim_data_quality_rule"],
        "fact_data_quality"
    ),
    # 18. fact_issue_management
    (
        "List all high-priority issues that have been open for more than "
        "30 days, including estimated vs actual loss amounts.",
        ["fact_issue_management", "dim_priority", "dim_finding"],
        "fact_issue_management"
    ),
    # 19. fact_sla_performance
    (
        "Which systems have the highest SLA breach count? Show average "
        "resolution hours versus SLA target hours.",
        ["fact_sla_performance", "dim_system", "dim_sla"],
        "fact_sla_performance"
    ),
    # 20. fact_security_event
    (
        "What is the total event count and average risk score by security "
        "event type and severity for critical systems?",
        ["fact_security_event", "dim_security_event", "dim_system"],
        "fact_security_event"
    ),
]


def run_routing_tests(engine) -> dict:
    """Test schema routing for all 20 queries. Returns hit/miss stats."""
    print("\n" + "="*65)
    print("  SCHEMA ROUTING ACCURACY TEST (20 queries)")
    print("="*65)

    hits = 0
    results = []
    for i, (query, expected, fact_tbl) in enumerate(TEST_CASES, 1):
        routed = engine.route_schema(query, top_k=6)
        for ent in []:  # no entity resolution in routing test
            routed.append(ent["table"])
        routed = list(set(routed))

        found_fact  = fact_tbl in routed
        found_dims  = [t for t in expected if t in routed]
        precision   = len(found_dims) / len(expected) * 100

        status = "✓" if found_fact else "✗"
        if found_fact:
            hits += 1

        print(f"\n  [{i:02d}] {status}  Fact: {fact_tbl}")
        print(f"       Query   : {query[:70]}...")
        print(f"       Routed  : {routed}")
        print(f"       Expected: {expected}")
        print(f"       Hit rate: {precision:.0f}%  |  Fact found: {found_fact}")

        results.append({
            "fact": fact_tbl,
            "found": found_fact,
            "precision": precision,
        })

    accuracy = hits / len(TEST_CASES) * 100
    print(f"\n{'='*65}")
    print(f"  ROUTING ACCURACY: {hits}/{len(TEST_CASES)} ({accuracy:.0f}%) fact tables found")
    print(f"{'='*65}\n")
    return {"accuracy": accuracy, "hits": hits, "results": results}


def run_sql_generation_tests(engine, duck_conn, max_queries: int = 5):
    """Run end-to-end SQL generation on the first N test queries."""
    print("\n" + "="*65)
    print(f"  SQL GENERATION TEST (first {max_queries} queries)")
    print("="*65)

    success = 0
    for i, (query, expected, fact_tbl) in enumerate(TEST_CASES[:max_queries], 1):
        print(f"\n[{i:02d}] Fact: {fact_tbl}")
        print(f"     Query: {query[:80]}...")

        try:
            # Entity resolution
            resolved_ents = engine.resolve_entities(query, threshold=0.6)

            # Schema routing
            routed = engine.route_schema(query, top_k=5)
            for ent in resolved_ents:
                routed.append(ent["table"])
            routed = list(set(routed))

            # Join path resolution
            connected, paths = engine.resolve_join_paths(routed, query)

            # Prompt assembly
            sys_p, usr_p = engine.assemble_prompt(connected, paths, query, resolved_ents)

            # SQL generation + self-correction
            sql = engine.run_self_correction_loop(query, sys_p, usr_p, duck_conn, max_retries=2)

            # Try to execute
            result = duck_conn.execute(sql).fetchdf()
            print(f"     [✓] SQL generated and executed — {len(result)} rows returned")
            print(f"     SQL:\n{sql[:400]}{'...' if len(sql)>400 else ''}")
            success += 1

        except Exception as e:
            print(f"     [✗] Failed: {e}")

    print(f"\n{'='*65}")
    print(f"  SQL GENERATION: {success}/{max_queries} queries succeeded")
    print(f"{'='*65}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sql-only",   action="store_true", help="Skip routing test, only run SQL gen")
    parser.add_argument("--route-only", action="store_true", help="Only test schema routing (fast)")
    parser.add_argument("--sql-n",      type=int, default=5, help="Number of queries to SQL-test (default: 5)")
    args = parser.parse_args()

    # Validate prerequisites
    for path, label, cmd in [
        (DB_PATH,     "DuckDB",    "python schema_loader.py"),
        (MILVUS_PATH, "Milvus DB", "python setup_rag_index.py"),
    ]:
        if not Path(path).exists():
            print(f"[!] {label} not found at: {path}")
            print(f"    Run: {cmd}")
            sys.exit(1)

    print("="*65)
    print("  CONSULTING STAR SCHEMA — RAG PIPELINE TEST SUITE")
    print("="*65)
    print(f"  DuckDB   : {DB_PATH}")
    print(f"  Milvus   : {MILVUS_PATH}")
    print(f"  Queries  : {len(TEST_CASES)}")
    print("="*65)

    from offline_rag_engine import StarSchemaRAGEngine
    engine    = StarSchemaRAGEngine(db_path=MILVUS_PATH)
    duck_conn = duckdb.connect(DB_PATH, read_only=False)

    try:
        if not args.sql_only:
            run_routing_tests(engine)

        if not args.route_only:
            run_sql_generation_tests(engine, duck_conn, max_queries=args.sql_n)
    finally:
        duck_conn.close()
