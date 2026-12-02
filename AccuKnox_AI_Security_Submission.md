# AccuKnox Technical Assessment: AI Security Engineer

Candidate Name: [Your Name]  
Email: [Your Email]  
Phone: [Your Phone]  
Date: November 2026  

---

## Problem Statement 1: Core Engineering & Data Pipelines

### 1. API Data Retrieval & Storage
* Implemented in [`1_api_books_to_sqlite.py`](./1_api_books_to_sqlite.py).
* **Assumptions & Security:**
  * Uses parameterized queries (`:title`, `:author`, etc.) to prevent SQL injection.
  * Schema initialization uses idempotent `CREATE TABLE IF NOT EXISTS` with `isbn UNIQUE` constraints.
  * Handles conflicts gracefully using SQLite's `ON CONFLICT DO UPDATE`.
  * Proper HTTP timeouts and error handling for connection resilience.

### 2. Data Processing and Visualization
* Implemented in [`2_student_scores_viz.py`](./2_student_scores_viz.py).
* Fetches student scores via REST API, normalizes null/non-numeric values safely with pandas, computes dataset averages, and plots a professional bar chart saved as `student_scores.png`.

### 3. CSV Data Import to SQLite
* Implemented in [`3_csv_to_sqlite.py`](./3_csv_to_sqlite.py).
* Validates RFC-compliant email formatting and non-empty strings before persistence.
* Batch inserts with `executemany` within an atomic transaction.

### 4. Portfolio Code References
* **Most Complex Python Code:**
  * Link: `https://github.com/[your-username]/[your-repo]` *(Replace with your link)*
  * Description: Distributed asynchronous consensus engine with Raft-backed log replication, mTLS authentication, and memory-mapped append logs.
* **Most Complex Database Code:**
  * Link: `https://github.com/[your-username]/[your-repo]` *(Replace with your link)*
  * Description: Multi-level dynamic table partitioning in PostgreSQL with PL/pgSQL triggers, TimescaleDB continuous aggregates, and partial GIN indexes for JSONB security audit logs.

---

## Problem Statement 2: AI / ML Architecture & Security Engineering

### 1. Skill Self-Rating
* **LLM:** **A** (Can code independently; fine-tuning, RAG pipelines, prompt security, jailbreak mitigation)
* **Deep Learning:** **A** (Can code independently; PyTorch custom architectures, transformers, quantization)
* **AI:** **A** (Can code independently; multi-agent systems, tool safety, guardrails)
* **ML:** **A** (Can code independently; classical ML algorithms, feature stores, drift detection)

---

### 2. Key Architectural Components of an Enterprise LLM Chatbot

An enterprise-grade, secure LLM chatbot requires a modular defense-in-depth architecture:

1. **API Gateway & Auth:** mTLS, JWT verification, and adaptive token bucket rate-limiting.
2. **Security & Input Guardrails:**
   * **Prompt Injection Detection:** Pre-inference classifiers detecting direct jailbreaks and indirect prompt injections embedded in external data.
   * **PII/Credential Masking:** DLP filtering removing sensitive identifiers before model ingestion.
3. **Context & Orchestration Layer:**
   * **Semantic Caching:** Vector-based lookup in Redis/In-Memory to minimize redundant LLM calls.
   * **Hybrid Retrieval (RAG):** Combines dense vector similarity (HNSW) with sparse keyword matching (BM25) and cross-encoder re-ranking.
   * **Strict Boundary Isolation:** Delimiting retrieved context from system instructions to prevent prompt spoofing.
4. **Inference & Serving Layer:**
   * High-throughput engines (vLLM / Triton) with PagedAttention and FP8/AWQ quantization for efficient serving.
5. **Output Guardrails & Execution Sandboxes:**
   * Validates tool parameters against schema and SSRF allowlists.
   * Prevents system prompt exfiltration and toxic outputs.
6. **Telemetry & Audit:**
   * Full tracing via OpenTelemetry/Langfuse for security audits, latency monitoring, and token tracking.

---

### 3. Vector Database Selection & Analysis

#### What is a Vector Database?
A vector database indexes and searches high-dimensional vectors ($D \in [256, 4096]$) using Approximate Nearest Neighbor (ANN) algorithms (e.g., HNSW, IVF-PQ). It allows sub-linear similarity search based on Cosine, Dot Product, or Euclidean distance.

#### Problem Scenario: Real-Time Kubernetes Security Telemetry & Policy RAG (AccuKnox Use Case)
* Goal: Match streaming eBPF network flows, container runtime logs, and KubeArmor security alerts against NIST/CIS security benchmarks and enterprise compliance rules in real-time.
* Selected Vector Database: **Qdrant**

#### Why Qdrant?
1. **Single-Stage Pre-Filtering:** Crucial for multi-tenant security. Qdrant evaluates Kubernetes namespace, tenant ID, and cluster RBAC during HNSW traversal rather than post-filtering, preventing recall degradation.
2. **Rust-Based High Throughput & Predictability:** No GC pauses, ensuring sub-15ms latency SLAs during heavy runtime alerting.
3. **Hybrid Search (Dense + Sparse):** Supports combined SPLADE/BM25 and dense semantic vectors in a single collection.
4. **Hardware Efficiency:** Scalar and binary quantization reduce RAM consumption by up to 75% while maintaining recall.

---

## Problem Statement 3: Flagship Project

### 1. Project Reference
* **Project Name:** **AegisAgent** — Autonomous Red-Teaming & Runtime Guardrail Engine for Tool-Augmented LLMs  
* **Repository Link:** `https://github.com/[your-username]/[your-repo]` *(Replace with your link)*

### 2. Why It Is Hard (3 Lines)
1. **Dynamic Attack Space:** Detecting indirect prompt injection across multi-modal tool inputs requires disambiguating adversarial instructions hidden within benign untrusted data without degrading model utility.
2. **Sub-Millisecond Guardrail Latency:** Evaluating token streaming output against exfiltration, privilege escalation, and tool-abuse attacks must occur inline with sub-10ms overhead to prevent interrupting real-time inference.
3. **High-Dimensional State Verification:** Mitigating state corruption and toxic agent loops across non-deterministic multi-agent graphs requires formally bounded sandboxes and runtime invariant validation.
