import os
import duckdb
import sqlglot
import networkx as nx
from pymilvus import MilvusClient
from sentence_transformers import SentenceTransformer
import ollama

print("\n==========================================================")
print("     STARTING OFFLINE RAG SQL STACK DIAGNOSTICS")
print("==========================================================\n")

# 1. Test SQL Executor (DuckDB)
try:
    conn = duckdb.connect(database=':memory:')
    res = conn.execute("SELECT 1 + 1").fetchall()
    print(f"[OK] DuckDB Operational: 1 + 1 = {res[0][0]}")
except Exception as e:
    print(f"[X] DuckDB Failed: {e}")

# 2. Test SQL Validator (SQLGlot)
try:
    parsed = sqlglot.parse_one("SELECT a FROM table1 JOIN table2 ON table1.id = table2.id")
    print("[OK] SQLGlot Validator Operational.")
except Exception as e:
    print(f"[X] SQLGlot Failed: {e}")

# 3. Test Join Resolver (NetworkX)
try:
    g = nx.Graph()
    g.add_edge("tableA", "tableB")
    path = nx.shortest_path(g, "tableA", "tableB")
    print(f"[OK] NetworkX Join Resolver Operational. Path: {path}")
except Exception as e:
    print(f"[X] NetworkX Failed: {e}")

# 4. Test Semantic Embeddings (BGE-Large-En-V1.5 via SentenceTransformer)
try:
    print("[*] Loading BGE-Large-En-V1.5 (Downloads weights on first run ~1.34 GB)...")
    # This automatically downloads and caches the weights from Hugging Face
    model = SentenceTransformer('BAAI/bge-large-en-v1.5')
    vector = model.encode("Star Schema Fact Table")
    print(f"[OK] Embedding Model Operational. Vector shape: {vector.shape}")
except Exception as e:
    print(f"[X] Embedding Model Failed: {e}")

# 5. Test Local Vector Store (Milvus Lite)
try:
    # Milvus Lite creates a local sqlite-like file dynamically
    client = MilvusClient("ecomm_milvus_dwh.db")
    print("[OK] Milvus Lite Operational (Persisting to ecomm_milvus_dwh.db).")
except Exception as e:
    print(f"[X] Milvus Lite Failed: {e}")

# 6. Test Inference Engine (Ollama / Qwen 2.5 Coder 7B)
try:
    print("[*] Contacting local Ollama instance...")
    response = ollama.chat(model='qwen2.5-coder:7b', messages=[
        {'role': 'user', 'content': 'Respond with only the word SUCCESS'}
    ])
    print(f"[OK] Ollama Qwen 2.5 Coder 7B Operational: {response['message']['content'].strip()}")
except Exception as e:
    print(f"[X] Ollama Inference Failed: {e}. Please ensure Ollama is running.")

print("\n==========================================================")
print("              DIAGNOSTICS COMPLETE")
print("==========================================================\n")
