import sys
from interactive_cli import validate_and_classify_input
from offline_rag_engine import validate_sql_safety, validate_min_revenue_question, SecurityError, BusinessLogicError

def run_tests():
    print("==========================================================")
    print("  RUNNING RAG PIPELINE VALIDATION & SAFETY UNIT TESTS")
    print("==========================================================\n")

    # -------------------------------------------------------------------------
    # TEST CASE 1: Basic Input Validation & Intent Classification Heuristics
    # -------------------------------------------------------------------------
    print("[*] 1. Testing Input Validation & Intent Classification Heuristics:")
    
    test_inputs = [
        # Valid Natural Language Queries (Should Pass)
        ("Which service lines generated the highest revenue?", True),
        ("What is the total unpaid invoice amount by client region?", True),
        ("Show me all clients marked as High risk.", True),
        
        # Invalid: Too Short / Empty (Should Block)
        ("", False),
        ("    ", False),
        ("what", False),
        
        # Invalid: Too Long (Should Block)
        ("A" * 501, False),
        
        # Invalid: System commands / Shell operations (Should Block)
        (".\\env\\Scripts\\python.exe interactive_cli.py", False),
        ("./env/bin/python main.py", False),
        ("python setup_environment.py", False),
        ("pip install requirements.txt", False),
        ("taskkill /F /IM python.exe", False),
        ("set PYTHONUTF8=1", False),
        ("C:\\Users\\hp\\OneDrive\\Desktop\\rag", False),
        
        # Invalid: Tracebacks & Logs (Should Block)
        ("Traceback (most recent call last):\n  File \"interactive_cli.py\", line 12", False),
        ("E0517 21:33:26.801952 got goaway [11] err=UNAVAILABLE:GOAWAY received", False),
        
        # Invalid: Programming Code Snippets (Should Block)
        ("import os\nimport duckdb\nconn = duckdb.connect()", False),
        ("def run_full_pipeline(engine, duck_conn):", False),
    ]

    passed_validation = True
    for inp, expected in test_inputs:
        display_inp = inp if len(inp) < 60 else inp[:57] + "..."
        display_inp = display_inp.replace("\n", " [NL] ")
        is_valid, reason = validate_and_classify_input(inp)
        
        if is_valid == expected:
            print(f"  [OK] Pass - Query: '{display_inp}' => Expected: {expected}, Got: {is_valid}")
        else:
            print(f"  [XX] FAIL - Query: '{display_inp}' => Expected: {expected}, Got: {is_valid} (Reason: {reason})")
            passed_validation = False

    # -------------------------------------------------------------------------
    # TEST CASE 2: SQL Safety validation (SELECT-only, injection mitigation)
    # -------------------------------------------------------------------------
    print("\n[*] 2. Testing SQL Safety & Destructive Command Interception:")

    test_sqls = [
        # Valid Select/With Queries (Should Pass)
        ("SELECT * FROM dim_client", True),
        ("WITH cte AS (SELECT * FROM fact_revenue) SELECT sum(net_revenue) FROM cte", True),
        ("SELECT client_name, created_at FROM dim_client", True),  # created_at is valid
         
        # Invalid: Semicolon Injection (Should Block)
        ("SELECT * FROM dim_client; DROP TABLE fact_revenue;", False),
        ("SELECT 1; SELECT 2;", False),
        
        # Invalid: Non-Select Statements (Should Block)
        ("DROP TABLE dim_client", False),
        ("DELETE FROM fact_revenue WHERE revenue_id = 1", False),
        ("INSERT INTO dim_client (client_id) VALUES (5)", False),
        ("UPDATE dim_client SET risk_rating = 'High'", False),
        ("ALTER TABLE dim_client ADD COLUMN test VARCHAR", False),
        ("CREATE TABLE test_table (id INT)", False),
        ("TRUNCATE TABLE dim_client", False),
        ("ATTACH DATABASE 'test.db' AS test", False),
    ]

    passed_sql = True
    for sql, expected in test_sqls:
        display_sql = sql if len(sql) < 60 else sql[:57] + "..."
        is_safe, reason = validate_sql_safety(sql)
        
        if is_safe == expected:
            print(f"  [OK] Pass - SQL: '{display_sql}' => Expected: {expected}, Got: {is_safe}")
        else:
            print(f"  [XX] FAIL - SQL: '{display_sql}' => Expected: {expected}, Got: {is_safe} (Reason: {reason})")
            passed_sql = False

    # -------------------------------------------------------------------------
    # TEST CASE 3: Business Logic Aggregation validation
    # -------------------------------------------------------------------------
    print("\n[*] 3. Testing Business Logic Aggregation & Ranking Validation:")

    test_business_logic = [
        # Valid: correct query using SUM, ORDER BY, and LIMIT 1
        ("i want country name with min revenue", 
         "SELECT cl.country, SUM(fr.net_revenue) FROM fact_revenue fr JOIN dim_client cl ON fr.client_id = cl.client_id GROUP BY cl.country ORDER BY SUM(fr.net_revenue) ASC LIMIT 1", 
         True),
         
        # Invalid: using MIN() instead of SUM()
        ("i want country name with min revenue", 
         "SELECT cl.country, MIN(fr.gross_revenue) FROM fact_revenue fr JOIN dim_client cl ON fr.client_id = cl.client_id GROUP BY cl.country", 
         False),

        # Invalid: lacks ORDER BY
        ("lowest revenue country", 
         "SELECT cl.country, SUM(fr.net_revenue) FROM fact_revenue fr JOIN dim_client cl ON fr.client_id = cl.client_id GROUP BY cl.country LIMIT 1", 
         False),

        # Invalid: lacks LIMIT 1
        ("least revenue", 
         "SELECT cl.country, SUM(fr.net_revenue) FROM fact_revenue fr JOIN dim_client cl ON fr.client_id = cl.client_id GROUP BY cl.country ORDER BY SUM(fr.net_revenue) ASC", 
         False),
    ]

    passed_business = True
    for q, s, expected in test_business_logic:
        display_s = s if len(s) < 60 else s[:57] + "..."
        is_valid, reason = validate_min_revenue_question(q, s)
        
        if is_valid == expected:
            print(f"  [OK] Pass - Biz Logic: '{display_s}' => Expected: {expected}, Got: {is_valid}")
        else:
            print(f"  [XX] FAIL - Biz Logic: '{display_s}' => Expected: {expected}, Got: {is_valid} (Reason: {reason})")
            passed_business = False

    print("\n==========================================================")
    if passed_validation and passed_sql and passed_business:
        print("  [OK] ALL SAFETY, INTENT FILTER & BUSINESS LOGIC UNIT TESTS PASSED!")
    else:
        print("  [XX] SOME UNIT TESTS FAILED. CHECK ABOVE FOR DETAILS.")
    print("==========================================================\n")

if __name__ == "__main__":
    run_tests()
