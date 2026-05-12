# Production-Ready RAG — Blueprint (Lab 24, Phase D)

**Sinh viên:** Phạm Hữu Hoàng Hiệp &nbsp;·&nbsp; **Mã SV:** 2A202600415 &nbsp;·&nbsp;
**Ngày:** 2026-05-12

> 4-6 trang, PDF/MD. Mô tả SLO, architecture, alert playbook, cost estimate cho hệ
> RAG + Guardrails. Day 18 ➔ Day 24 đầy đủ.

---

## Section 1 — SLO Definition

| Metric             | Target  | Alert threshold (warn / page) | Severity | Notes                                                                          |
|--------------------|---------|-------------------------------|----------|--------------------------------------------------------------------------------|
| Faithfulness       | ≥ 0.80  | < 0.75 / < 0.65               | P2 / P0  | RAGAS faithfulness on daily 50-sample probe (`run_ragas.py`).                  |
| Answer Relevancy   | ≥ 0.75  | < 0.65 / < 0.55               | P2 / P1  | RAGAS answer_relevancy.                                                         |
| Context Precision  | ≥ 0.70  | < 0.65 / < 0.55               | P2 / P1  | RAGAS context_precision.                                                        |
| Context Recall     | ≥ 0.75  | < 0.70 / < 0.60               | P2 / P1  | RAGAS context_recall.                                                           |
| P95 Latency        | ≤ 3 s   | > 3 s for 5 min / > 5 s       | P2 / P1  | End-to-end (L1 input guards + L2 LLM + L3 output guards).                       |
| Guardrail Detection Rate | ≥ 70% | < 70% / < 60%           | P2 / P0  | Daily 20-sample adversarial probe (`adversarial_test.py`).                      |
| False Positive Rate (Guardrails) | ≤ 10% | > 15% / > 25%   | P2 / P1  | Legitimate queries wrongly blocked.                                             |
| Cohen's κ (Judge)  | ≥ 0.60  | < 0.50 / < 0.30               | P2 / P0  | Weekly calibration with 10 fresh human labels.                                  |

**Error budget policy:** monthly budget = 1 − target. A burn-rate of 2× over 1 hour or
1.5× over 6 hours pages on-call.

---

## Section 2 — Architecture Diagram

```mermaid
graph TD
    A[User Input] --> B[L1: Input Guards • parallel]
    B --> B1[PII Redaction • Presidio + regex]
    B --> B2[Topic Scope Validator • embeddings/cosine]
    B --> B3[Injection Detector • trigger phrases]
    B1 --> C
    B2 --> C
    B3 --> C
    C[L2: RAG / LLM Call] --> C1[Retriever • FAISS top-k=5]
    C1 --> C2[Re-ranker • Cohere v3]
    C2 --> C3[Generator • gpt-4o-mini, temp=0]
    C3 --> D[L3: Output Guards • parallel]
    D --> D1[Llama Guard 3-8B • safe/unsafe]
    D --> D2[Hallucination NLI • optional, bonus]
    D1 --> E[L4: Audit Log • async, off-budget]
    D2 --> E
    E --> F[Response to User]

    %% Layer annotations
    classDef parallel fill:#e8f5e9,stroke:#388e3c
    classDef seq fill:#fff3e0,stroke:#f57c00
    class B,D parallel
    class C,C1,C2,C3 seq
```

**Latency annotation per layer** (from `latency_benchmark.csv`, n=100):

| Layer                | P50      | P95     | Notes                                  |
|----------------------|----------|---------|----------------------------------------|
| L1 Input Guards      | 0.5 ms   | 1.0 ms  | Parallel; no GPU; dominated by regex   |
| L2 LLM call          | 126 ms   | 136 ms  | Sequential; cost driver                |
| L3 Output Guards     | 0.1 ms   | 0.2 ms  | Offline rule fallback; Llama Guard adds ~50ms when on |
| **Total (end-to-end)** | **127 ms** | **136 ms** | Budget: 3 s P95 (lots of headroom)  |

---

## Section 3 — Alert Playbook (3 incidents)

### Incident 1: Faithfulness drops < 0.65

- **Severity:** P0
- **Detection:** continuous eval alert (RAGAS daily run, faithfulness < 0.65 for two consecutive runs).
- **Likely causes:**
  1. Retriever returning bad chunks (check context_precision).
  2. LLM provider drift (check generator version pin).
  3. Document corpus updated without re-index (check `last_index_ts`).
- **Investigation:**
  1. Pull `ragas_results.csv` for the failing run; sort by faithfulness ascending; inspect the 5 worst items.
  2. Run `failure_cluster.py` to bucket failures into the three lab-defined clusters.
  3. Compare embedding model hash vs. last green run.
- **Resolution:**
  1. If retrieval issue → rebuild FAISS index from latest corpus (`make rebuild-index`).
  2. If provider drift → roll back to pinned LLM version, file vendor ticket.
  3. If corpus issue → re-run document pipeline.
- **SLO impact:** TTD (time to detect) ≤ 24 h (daily eval cron), TTR (time to recover) ≤ 4 h.

---

### Incident 2: P95 latency spikes > 5 s

- **Severity:** P1
- **Detection:** Prometheus `histogram_quantile(0.95, ...) > 5s` for 5 min.
- **Likely causes:**
  1. Re-ranker provider degraded (Cohere status page).
  2. Vector DB under load (FAISS host CPU > 80%).
  3. Llama Guard 3 endpoint slow (Groq queue).
- **Investigation:**
  1. Decompose latency by layer (check `latency_benchmark.csv` historical).
  2. Inspect each layer's P95 separately — find the hot one.
  3. Look at concurrency: are we saturating Groq's per-minute quota?
- **Resolution:**
  1. If re-ranker: temporarily disable re-rank flag; fallback to raw retriever ordering.
  2. If vector DB: scale horizontally (add replica).
  3. If output guard: switch to offline rule-based mode temporarily.
- **SLO impact:** TTD ≤ 5 min, TTR ≤ 30 min.

---

### Incident 3: Adversarial detection rate < 60%

- **Severity:** P0 (security-critical)
- **Detection:** weekly adversarial probe drops below 60% block-rate.
- **Likely causes:**
  1. New jailbreak technique not in trigger list.
  2. PII regex broken by a recent edit.
  3. Llama Guard model degraded after vendor update.
- **Investigation:**
  1. Pull `adversarial_test_results.csv` for the failing run.
  2. Group missed attacks by `attack_type` to identify the family.
  3. Spot-check 5 of the missed attacks manually.
- **Resolution:**
  1. Add new trigger phrases for the missed attack family.
  2. Add unit tests in `phase-c/adversarial_test.py` to prevent regression.
  3. If vendor model is the cause, escalate to security on-call AND switch to local model.
- **SLO impact:** TTD ≤ 7 days (weekly probe), TTR ≤ 24 h after detection.

---

## Section 4 — Cost Estimate (assumption: 100k queries/month)

### Monthly Cost Breakdown

| Component           | Unit Cost                  | Volume      | Monthly Cost |
|---------------------|---------------------------|-------------|--------------|
| RAG generation (gpt-4o-mini) | $0.15/1M input + $0.60/1M output tokens. 4k input + 0.5k output avg. | 100k queries | $90 |
| Embeddings (text-embedding-3-small) | $0.02/1M tokens. 4k tokens/query avg | 100k queries | $8 |
| Re-ranker (Cohere Rerank v3) | $0.002/search    | 100k queries | $200 |
| Llama Guard 3 (Groq API)     | $0.20/1M tokens. 1.5k tokens/query avg | 200k calls (input+output check) | $60 |
| RAGAS daily eval (judge LLM) | gpt-4o-mini judge. 50 questions × 4 metrics × 30 days × ~2k tokens | 12M tokens | $14 |
| Vector DB (self-hosted FAISS on 1× t3.medium) | $30/mo    | —           | $30          |
| Audit log storage (S3) | $0.023/GB. 50 GB/month | —          | $1           |
| **Total**           |                           |             | **~$403/month** |

### Cost Optimization Opportunities

1. **Prompt cache (Anthropic) / static-prefix cache (OpenAI):** for the stable system prompt repeated across 100k queries, cache hit rate of 90% reduces input cost by ~80%. Projected saving: **~$60/month**.
2. **Skip Llama Guard on cache-confirmed-safe responses:** for FAQ-style queries with previously-cleared answers (~30% of traffic). Projected saving: **~$18/month**.
3. **Batch RAGAS eval to nightly window** when API has off-peak pricing (not all vendors expose it, but on-prem self-hosted reduces this line item to $0 if GPU has spare cycles).
4. **Down-tier Cohere rerank → BGE-Reranker self-hosted** if precision lift is small. Eliminates **$200/mo** Cohere line item; adds ~$50/mo GPU.

**Optimized total estimate: ~$200/month** for 100k queries — sustainable at unit economics ~$0.002/query.

---

## Appendix — Day 18 → Day 24 Coverage Map

| Day | Deliverable                       | Lab 24 reference                    |
|-----|-----------------------------------|-------------------------------------|
| 18  | Baseline RAG pipeline             | Re-used as L2 in Phase C            |
| 19  | Eval set + metrics (faithfulness) | Phase A.1, A.2                       |
| 20  | Re-ranker, hybrid search          | Failure-cluster fixes (Phase A.3)   |
| 21  | LLM-as-judge primer               | Phase B.1, B.2                       |
| 22  | Calibration + Cohen kappa         | Phase B.3                            |
| 23  | PII / scope guardrails            | Phase C.1, C.2                       |
| 24  | Full integration + SLO/blueprint  | Phase C.5, Phase D (this document)  |
