# [ignoring loop detection]
# 🚀 Offline Agentic Star-Schema RAG System

A high-capacity, **100% local and offline** agentic Text-to-SQL pipeline designed to route and execute complex natural language queries across a highly normalized enterprise Star Schema (containing 20 Fact tables and 74 Dimension tables). 

This system features localized semantic entity resolution, dynamic schema routing, graph-based join path discovery, rigorous security/intent validation, and a **business-logic aggregation guardrail** with an autonomous self-correction loop.

---

## 🗺️ System Architecture

Naively pasting 100+ DDL declarations into a local LLM prompts attention degradation and catastrophic hallucinatory joins. This system resolves queries using a **Five-Tiered Multi-Agent RAG-to-SQL Pipeline**:

```mermaid
graph TD
    UserQuery[User Natural Language Query] --> Stage1[Stage 1: Security & Intent Filtering]
    Stage1 -- Block Malicious/Shell Paste --> Block[Aborted Request]
    Stage1 -- Pass Safe Input --> Stage2[Stage 2: Entity & Value Resolution]
    
    Stage2 --> MilvusEntity[(Milvus Lite: Conformed Values)]
    MilvusEntity --> ResolvedEntities[Resolved Entities & Mappings]
    
    ResolvedEntities --> Stage3[Stage 3: Schema Routing & Table Selection]
    Stage3 --> MilvusSchema[(Milvus Lite: Schema Catalog)]
    Stage3 --> GraphDb[(NetworkX Join Graph)]
    
    Stage3 --> SubSchema[Sub-Schema & Programmatic Join Paths]
    
    SubSchema --> Stage4[Stage 4: Prompt Synthesis & SQL Generation]
    Stage4 --> LocalLLM[Offline LLM <br> Qwen-2.5-Coder:7b via Ollama]
    
    LocalLLM --> GeneratedSQL[Generated SQL Query]
    GeneratedSQL --> Stage5[Stage 5: Verification & Self-Correction Agent Loop]
    Stage5 --> StaticSafety[Static SQL Safety Checker]
    Stage5 --> BizLogicChecker[Business Logic Validator]
    Stage5 --> DuckExplain[DuckDB Dry Run EXPLAIN]
    
    Stage5 -- Diagnostics & Error Feedback --> Stage4
    Stage5 -- Verified Clean & Safe --> DuckDB[(DuckDB DWH)]
    
    DuckDB --> TabularResult[Final Result & Answer Output]
```

---

## 🛠️ Core Technical Pillars

### 1. Intent Classification & Input Filtering (Security Layer)
To prevent accidental paste errors (e.g. log files, terminal shell commands, tracebacks) or malicious SQL injection attempts from corrupting local context bounds:
* **Length Filtering:** Rejects queries `< 5` characters or `> 500` characters.
* **CLI/Shell Command Blocks:** Heuristically blocks terminal commands (`.\env\Scripts`, `pip install`, `taskkill`, `set PYTHONUTF8=1`).
* **Traceback & log Interceptions:** Identifies and aborts logs (`got goaway [11]`, `E0517 21:44:10`) and system tracebacks.
* **Code Interceptions:** Intercepts raw programming snippets (`import os`, `def run_pipeline()`).

### 2. Semantic Entity Resolution (Value Mapping)
Natural language queries rarely match the database literals (e.g., matching regional slang `"Rust Belt"` to conformed region code `'MW'`). 
* **The Solution:** A Milvus Lite vector database seeds conformed low-cardinality dimension values and conjoin bridgelinks. Before SQL generation, the query is mapped to exact database string literals and supplied directly to the prompt context.

### 3. Dynamic Schema Routing & Spanning Tree Joins
* **Schema Routing:** Routes query context to candidate tables via BGE-Large semantic vector search.
* **Graph Topology Join Discovery:** The entire conjoined star schema is modeled as a **NetworkX schema graph**. A shortest-paths spanning tree algorithm dynamically computes the absolute minimum connected subgraph of conjoined dimension bridges and fact tables, avoiding expensive fan/chasm joins and column hallucinations.

### 4. Multi-Tiered SQL Safety Guardrail
All generated queries must pass static and runtime security validation before local execution:
* Rejects multi-statement execution (semicolons).
* Strips SQL comments to prevent comment-based bypasses.
* Asserts read-only execution (must begin strictly with `SELECT` or `WITH`).
* Blocks administrative/destructive commands (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `TRUNCATE`, `ALTER`, `ATTACH`) using word boundaries.

### 5. Business Logic Aggregation & Self-Correction Guardrail
Specialized coder models often mistake aggregated queries for row-level operations (e.g. translating *"country with min revenue"* into `MIN(gross_revenue)` instead of sorting aggregated country totals).
* **The Solution:** A dedicated **Business Logic Validator** (`validate_min_revenue_question`) intercepts queries containing `min/lowest/least` revenue terms, asserting that the query performs aggregated summing (`SUM(net_revenue)`), sorts the totals ascending (`ORDER BY ... ASC`), and returns a single row (`LIMIT 1`). 
* If a logical violation occurs, a `BusinessLogicError` is raised in the **Self-Correction Loop**, causing the LLM to inspect the error diagnostics, self-repair the logic on-the-fly, and deliver perfect OLAP-conformed outputs.

---

## 📂 Project Directory Structure

```text
Ofline_Agentic_RAG_System/
│
├── star schema dataset/          # Conformed CSV source datasets (20 Facts & 74 Dimensions)
│   ├── fact_revenue.csv
│   ├── dim_client.csv
│   └── dim_country.csv (Synchronized real countries)
│
├── scratch/                      # Utility scripts
│   └── fix_country_dimension.py  # Script aligning dim_country placeholders with client values
│
├── interactive_cli.py            # Local RAG Interactive command terminal CLI shell
├── offline_rag_engine.py         # Dynamic Schema Router, Value Resolver, and Self-Correction Loop
├── schema_definitions.py         # Star schema metadata registry & NetworkX conjoin paths
├── schema_loader.py              # Seeds DuckDB DWH from CSV source files
├── setup_rag_index.py            # Builds local Milvus Lite Vector databases (schema & conformed values)
├── test_validation_safety.py     # Automated Safety, Intent Filter, and Business Logic Unit Tests
├── test_consulting_queries.py     # Schema Routing & Join Graph Spanning Tree verification suite
├── requirements.txt              # Project Python dependencies
└── .gitignore                    # Local database, environment, and cache exclusion definitions
```

---

## ⚡ Local Installation & Setup

Ensure you have **Python 3.10+** and **Ollama** installed on your local machine.

### Step 1: Clone the Repository
```bash
git clone https://github.com/devangdamkondwar24-png/Ofline_Agentic_RAG_System.git
cd Ofline_Agentic_RAG_System
```

### Step 2: Setup Local Virtual Environment
```powershell
# Create environment
python -m venv env

# Activate environment (Windows PowerShell)
.\env\Scripts\Activate.ps1

# Install requirements
pip install -r requirements.txt
```

### Step 3: Run the local LLM
Make sure Ollama is running and download the specialized coding model:
```bash
ollama pull qwen2.5-coder:7b
```

### Step 4: Seed the DuckDB Data Warehouse (DWH)
Load the CSV conformed datasets directly into your local analytical DuckDB instance:
```bash
python schema_loader.py --reset
```

### Step 5: Build local RAG Vector Indexes
Embed the schema DDL catalog, conjoined mappings, and conformed value synonyms inside the local Milvus Lite database:
```bash
python setup_rag_index.py
```

### Step 6: Start the RAG Interactive Shell CLI
Launch the conversational agent and query your Star Schema DWH locally:
```bash
python interactive_cli.py
```

---

## 🧪 Automated Testing

### 1. Safety, Classification Heuristics, & Business Logic Unit Tests
Execute the unit test suite to verify input filters, injection mitigations, and the business logic self-correction loop:
```bash
python test_validation_safety.py
```
*Output:*
```text
==========================================================
  RUNNING RAG PIPELINE VALIDATION & SAFETY UNIT TESTS
==========================================================
[*] 1. Testing Input Validation & Intent Classification Heuristics:
  [OK] Pass - Query: 'Which service lines generated the highest revenue?' => Expected: True, Got: True
  ...
[*] 2. Testing SQL Safety & Destructive Command Interception:
  [OK] Pass - SQL: 'SELECT * FROM dim_client' => Expected: True, Got: True
  ...
[*] 3. Testing Business Logic Aggregation & Ranking Validation:
  [OK] Pass - Biz Logic: 'SELECT cl.country, SUM(fr.net_revenue) ...' => Expected: True, Got: True
==========================================================
  [OK] ALL SAFETY, INTENT FILTER & BUSINESS LOGIC UNIT TESTS PASSED!
==========================================================
```

### 2. Schema Routing Accuracy Test
Execute the routing test suite to assert that NetworkX join pathways and pruning resolve correctly across all 20 facts:
```bash
python test_consulting_queries.py --route-only
```
*Output:*
```text
=================================================================
  ROUTING ACCURACY: 20/20 (100%) fact tables found
=================================================================
```

---

## 💡 Tech Stack
* **Model Engine:** Ollama (`qwen2.5-coder:7b` - Specialized offline SQL generator)
* **Embeddings:** HuggingFace `SentenceTransformers` (`BAAI/bge-large-en-v1.5`)
* **Vector Database:** Pymilvus `MilvusClient` (Embedded Serverless DB)
* **Analytical DWH:** DuckDB (OLAP-optimized local execution)
* **Join Graph Topology Engine:** NetworkX
* **Syntax Parsing & Validation:** SQLGlot
* **Data Processing:** Pandas
