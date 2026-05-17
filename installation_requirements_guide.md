# Setup & Installation Guide: Offline Star-Schema SQL RAG Stack

This guide provides a comprehensive breakdown of hardware requirements, software installations, and optimization parameters required to run your custom **Star Schema SQL RAG Stack** locally on your Windows laptop.

---

## 1. Laptop Hardware Requirements & System Health Check

You have a **highly powerful, modern high-end laptop**! The combination of the **Intel Core i7-14650HX** (a monster 16-core, 24-thread desktop-class processor) and the **NVIDIA GeForce RTX 4060 Laptop GPU** (8 GB VRAM) is an exceptional developer setup. 

Let's perform a technical health check to see exactly how your system will handle this workload, if it runs without crashes, and if there are any risks to your laptop.

### Your Exact Hardware Profile vs. RAG Stack Demands

| Component | Your System Specs | Feasibility & Allocation Status |
| :--- | :--- | :--- |
| **Processor** | Intel Core i7-14650HX (16 Cores / 24 Threads) | **EXCELLENT**. This CPU will easily handle sentence embeddings, networkx graph joins, and high-speed data parsing without breaking a sweat. |
| **Graphics Card** | NVIDIA GeForce RTX 4060 (8 GB VRAM) | **GREAT**. Excellent CUDA support. It will accelerate both the LLM and the BGE-Large embedding model. |
| **System RAM** | 16.0 GB (15.7 GB usable) | **TIGHT BUT FULLY FUNCTIONAL**. This is the only slight constraint in your stack. Running the 14B model will require careful system memory management. |
| **Storage (SSD)**| 202 GB Free Space (752 GB of 954 GB used) | **PERFECT**. You have plenty of free space. The full setup only needs ~15-20 GB. |

---

## 2. Will This Run Without Crashes or Problems to My Laptop?

### A. Is there any risk of physical damage to the laptop?
**ABSOLUTELY NOT.** 
* Running large language models locally is similar to running a demanding modern 3D video game. 
* Your CPU (i7-14650HX) and GPU (RTX 4060) have built-in hardware protection circuits (thermal throttling). If they get warm under load, they automatically adjust their clock speeds to stay safely within safe operating temperatures. 
* There is **zero risk** of physical damage, hardware burning, or system wear.

### B. Will it crash? (The 16GB RAM / 8GB VRAM Boundary)
Whether it crashes depends entirely on **how** you run the model.

1. **Option A: Qwen 2.5 Coder 14B (The Edge Scenario)**
   * **Weights Size**: ~9 GB (Q4_K_M quantization).
   * **Behavior**: Because you have **8 GB VRAM**, Ollama cannot fit the entire 14B model in VRAM. It will load **~6.5 GB into VRAM** and offload the remaining **~2.5 GB to your 16GB System RAM**.
   * **Overhead**: Windows uses ~4.5 GB of RAM. The offloaded layers use ~2.5 GB. Other apps like VS Code and Python use ~1 GB. This puts your total system RAM usage at **~8 GB out of 15.7 GB usable** during model generation.
   * **Crash Risk**: **LOW to MEDIUM**. If you have many heavy applications open in the background (e.g. 30 Google Chrome tabs, Photoshop, Docker Desktop, or modern games), your system RAM will exceed 100% capacity. Windows will start using disk swapping (which slows performance heavily) or your python script/Ollama could experience an **Out Of Memory (OOM) crash**.
   * **How to avoid crashes**: Close heavy browser windows and unused background apps before running heavy queries.

2. **Option B: Qwen 2.5 Coder 7B (The Highly Stable & Blazing Fast Scenario - RECOMMENDED)**
   * **Weights Size**: ~4.7 GB (Q4_K_M quantization).
   * **Behavior**: The entire 7B model fits comfortably inside your **RTX 4060's 8 GB VRAM** with ~3.3 GB of VRAM to spare! 
   * **Overhead**: **0 GB** offloaded to system RAM. Your system RAM remains fully free for VS Code, Chrome, and your database.
   * **Crash Risk**: **0%**. There is absolutely no risk of OOM crashes.
   * **Execution Speed**: **Super Fast (~50-80 tokens/sec)** compared to ~15 tokens/sec with the 14B model.
   * **SQL Capability**: The **Qwen 2.5 Coder 7B** is specifically fine-tuned for coding. On Text-to-SQL benchmarks, it actually **outperforms generic 14B and 30B models**!

---

## 2. Global Software Requirements (Manual Installers)

Install these basic core utilities on your Windows laptop before running the automated scripts:

### A. Python (3.10 to 3.12)
1. Download Python from the [Official Python Website](https://www.python.org/downloads/release/python-3119/).
2. **CRITICAL**: During the installation, check the box that says **"Add python.exe to PATH"**.
3. Choose **"Disable path length limit"** at the very end of the installation process.

### B. Ollama for Windows
1. Download the installer from [Ollama's Official Website](https://ollama.com/download/windows).
2. Install the application and verify it is running in your Windows taskbar system tray.
3. Open your PowerShell and verify it works:
   ```powershell
   ollama --version
   ```

---

## 3. Local Technical Stack Architecture

The technologies you chose are perfectly tailored for an offline Windows developer environment:

* **pymilvus (Milvus Lite)**: Standard Milvus requires a complex multi-container Docker cluster (which is highly resource-intensive for a laptop). **Milvus Lite** runs fully embedded inside your Python environment. It requires **no Docker** and persists all vectors directly into a lightweight local `.db` file.
* **sentence-transformers (bge-large-en-v1.5)**: Runs locally on your CPU or GPU using Hugging Face and PyTorch, downloading and caching model weights locally (~1.34 GB) on the first execution.
* **DuckDB**: A conformed, completely local embedded analytical OLAP database engine that processes star-schema queries inside memory instantly.

---

## 4. Automation & Setup Instructions

We have already populated the setup files in your current workspace directory `c:\Users\hp\OneDrive\Desktop\rag`:
* [requirements.txt](file:///c:/Users/hp/OneDrive/Desktop/rag/requirements.txt) - Core Python packages list.
* [setup_environment.ps1](file:///c:/Users/hp/OneDrive/Desktop/rag/setup_environment.ps1) - Automated PowerShell setup executor.

### Execution Steps:
1. Open **PowerShell** as an administrator.
2. Navigate to your workspace:
   ```powershell
   cd c:\Users\hp\OneDrive\Desktop\rag
   ```
3. Enable PowerShell script execution (if disabled):
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process
   ```
4. Run the setup script:
   ```powershell
   .\setup_environment.ps1
   ```

*The setup script will automatically pull Qwen 2.5 Coder 14B, create a Python virtual environment (`env`), and install PyTorch, sentence-transformers, pymilvus, networkx, sqlglot, and duckdb.*

---

## 5. Offline Stack Diagnostics Script

Once the installation completes, verify that all systems are operational by running this test script inside your virtual environment.

Create a test file `test_stack.py` and run it to verify:

```python
import os
import duckdb
import sqlglot
import networkx as nx
from pymilvus import MilvusClient
from sentence_transformers import SentenceTransformer
import ollama

print("--- STARTING OFFLINE STACK DIAGNOSTICS ---")

# 1. Test SQL Executor (DuckDB)
try:
    conn = duckdb.connect(database=':memory:')
    res = conn.execute("SELECT 1 + 1").fetchall()
    print(f"[✓] DuckDB Operational: 1 + 1 = {res[0][0]}")
except Exception as e:
    print(f"[X] DuckDB Failed: {e}")

# 2. Test SQL Validator (SQLGlot)
try:
    parsed = sqlglot.parse_one("SELECT a FROM table1 JOIN table2 ON table1.id = table2.id")
    print("[✓] SQLGlot Validator Operational.")
except Exception as e:
    print(f"[X] SQLGlot Failed: {e}")

# 3. Test Join Resolver (NetworkX)
try:
    g = nx.Graph()
    g.add_edge("tableA", "tableB")
    path = nx.shortest_path(g, "tableA", "tableB")
    print(f"[✓] NetworkX Join Resolver Operational. Path: {path}")
except Exception as e:
    print(f"[X] NetworkX Failed: {e}")

# 4. Test Semantic Embeddings (BGE-Large-En-V1.5 via SentenceTransformer)
try:
    print("[*] Loading BGE-Large-En-V1.5 (Downloads weights on first run ~1.34 GB)...")
    # This automatically downloads and caches the weights from Hugging Face
    model = SentenceTransformer('BAAI/bge-large-en-v1.5')
    vector = model.encode("Star Schema Fact Table")
    print(f"[✓] Embedding Model Operational. Vector shape: {vector.shape}")
except Exception as e:
    print(f"[X] Embedding Model Failed: {e}")

# 5. Test Local Vector Store (Milvus Lite)
try:
    # Milvus Lite creates a local sqlite-like file dynamically
    client = MilvusClient("local_milvus.db")
    print("[✓] Milvus Lite Operational (Persisting to local_milvus.db).")
except Exception as e:
    print(f"[X] Milvus Lite Failed: {e}")

# 6. Test Inference Engine (Ollama / Qwen 2.5)
try:
    print("[*] Ping local Ollama instance...")
    response = ollama.chat(model='qwen2.5-coder:14b', messages=[
        {'role': 'user', 'content': 'Respond with only the word SUCCESS'}
    ])
    print(f"[✓] Ollama Inference Operational: {response['message']['content'].strip()}")
except Exception as e:
    print(f"[X] Ollama Inference Failed: {e}. Please ensure 'ollama serve' is running.")

print("--- DIAGNOSTICS COMPLETE ---")
```
