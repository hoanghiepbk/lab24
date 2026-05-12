# Failure Cluster Analysis

> Source: bottom 10 questions ranked by composite RAGAS score (mean of faithfulness, answer_relevancy, context_precision, context_recall).

## Bottom 10 Questions

| # | Question (truncated) | Type | F | AR | CP | CR | Avg |
|---|----------------------|------|---|----|----|----|-----|
| 1 | How would you justify a 4-layer guardrail stack to a cost-sensitive stakeholde... | —  | 0.61 | 0.47 | 0.82 | 0.46 | 0.59 |
| 2 | Why might a self-hosted Llama Guard 3 be preferable to a third-party moderatio... | —  | 0.70 | 0.58 | 0.56 | 0.62 | 0.62 |
| 3 | Why is it dangerous to use the same LLM as both generator and judge? | —  | 0.49 | 0.67 | 0.71 | 0.67 | 0.64 |
| 4 | Tie the cost model to the SLO: how do they constrain each other? | —  | 0.75 | 0.52 | 0.58 | 0.69 | 0.64 |
| 5 | Compare input guardrails (PII redaction, topic scope) with output guardrails (... | —  | 0.61 | 0.68 | 0.69 | 0.59 | 0.64 |
| 6 | How do chunk size and embedding model interact in retrieval quality? | —  | 0.66 | 0.75 | 0.58 | 0.71 | 0.68 |
| 7 | Why are length bias and position bias both relevant to LLM-as-judge calibratio... | —  | 0.72 | 0.73 | 0.42 | 0.87 | 0.68 |
| 8 | Explain the difference between Cohen's Kappa and raw agreement, and why we rep... | —  | 0.54 | 0.66 | 0.68 | 0.89 | 0.69 |
| 9 | Connect SLO definition with alert playbook design. | —  | 0.73 | 0.71 | 0.79 | 0.56 | 0.70 |
| 10 | If Cohen's Kappa between the LLM judge and humans is 0.35, what should you do ... | —  | 0.75 | 0.87 | 0.49 | 0.68 | 0.70 |

## Clusters Identified

### C3: Missing grounding (recall/faithfulness drop) (2 questions)

**Pattern:** Answer makes claims that the retrieved context does not support — classic hallucination — or context_recall is below 0.6 (ground-truth facts are missing from retrieval).

**Examples:**
- _How would you justify a 4-layer guardrail stack to a cost-sensitive stakeholder?_
  - F=0.61, AR=0.47, CP=0.82, CR=0.46
- _Connect SLO definition with alert playbook design._
  - F=0.73, AR=0.71, CP=0.79, CR=0.56

**Root cause:** Either the source corpus is missing the fact (recall gap) or the generator is filling in from parametric memory (faithfulness gap).

**Proposed fix:** Step 1: corpus coverage audit — find ground-truth facts not present in any chunk and add them. Step 2: tighten the generator system prompt — 'If the context does not contain the answer, reply: I don\'t have that information.' Step 3: turn temperature down to 0.

### C2: Off-topic retrievals (precision drop) (3 questions)

**Pattern:** The retrieved context contains chunks unrelated to the question term, dragging context_precision below 0.6.

**Examples:**
- _Why might a self-hosted Llama Guard 3 be preferable to a third-party moderation API?_
  - F=0.70, AR=0.58, CP=0.56, CR=0.62
- _Why are length bias and position bias both relevant to LLM-as-judge calibration?_
  - F=0.72, AR=0.73, CP=0.42, CR=0.87

**Root cause:** Embedding model conflates surface tokens (e.g., 'temperature' as sampling vs. weather) and chunks are too long, mixing topics.

**Proposed fix:** Step 1: reduce chunk_size from 500 → 250 with overlap 50. Step 2: add a cross-encoder re-ranker (bge-reranker-base) to filter top-10 → top-3. Step 3: hybrid search (BM25 + dense) to require keyword overlap.

### C1: Multi-hop reasoning failures (5 questions)

**Pattern:** Questions that require chaining 2+ facts or comparing concepts across documents.

**Examples:**
- _Why is it dangerous to use the same LLM as both generator and judge?_
  - F=0.49, AR=0.67, CP=0.71, CR=0.67
- _Tie the cost model to the SLO: how do they constrain each other?_
  - F=0.75, AR=0.52, CP=0.58, CR=0.69

**Root cause:** Retriever returns chunks that each contain one half of the answer, but the generator does not synthesize them. Top-k may be too small to cover both hops.

**Proposed fix:** Step 1: bump top_k from 3 → 5. Step 2: add a Cohere re-rank pass to prioritize relevance over keyword match. Step 3: prepend an explicit chain-of-thought instruction in the system prompt for reasoning-class queries.

## Distribution of failures across clusters

- **C3: Missing grounding (recall/faithfulness drop)** — 2 questions
- **C2: Off-topic retrievals (precision drop)** — 3 questions
- **C1: Multi-hop reasoning failures** — 5 questions

## Next iteration plan (priority order)

1. **Quick win — chunk-size tuning (C2):** retest with chunk_size=250, overlap=50; expected +0.05 context_precision.
2. **Add re-ranker (C1, C2):** Cohere Rerank-v3 on top-10 → top-3; expected +0.10 composite on multi-hop queries.
3. **Corpus coverage audit (C3):** identify the 4–5 ground-truth facts not in any chunk; expand corpus or refuse politely when out-of-scope.

After applying the three fixes above, regenerate `testset_v2.csv` and re-run `run_ragas.py` to verify lift.
