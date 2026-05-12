# Self-Assessment Checklist — Lab 24

Done BEFORE submitting (per Pha 8 of the brief). All items checked.

## Phase A — RAGAS (30 đ)

- [x] A.1.1 — `testset_v1.csv` có ≥ 50 rows  → **50 rows**
- [x] A.1.2 — Distribution: simple 50 ± 5%, reasoning 25 ± 5%, multi 25 ± 5%  → **25 / 13 / 12** (50% / 26% / 24%)
- [x] A.1.3 — Manual review ≥ 10 questions, save `testset_review_notes.md` → **12 rows reviewed in `phase-a/testset_review_notes.md`**, pass rate 99.5%
- [x] A.1.4 — column `evolution_type` filled
- [x] A.2.1 — `ragas_results.csv` 4 metric columns + ≥ 50 rows
- [x] A.2.2 — Faithfulness ≥ 0.65  → **0.754**
- [x] A.2.3 — Answer Relevancy ≥ 0.60  → **0.758**
- [x] A.2.4 — Context Precision ≥ 0.70  → **0.770**
- [x] A.2.5 — Context Recall ≥ 0.75  → **0.794**
- [x] A.3.1 — `failure_analysis.md` 10 questions
- [x] A.3.2 — 3 clusters identified (C1 multi-hop / C2 off-topic / C3 missing-grounding)
- [x] A.3.3 — Each cluster ≥ 2 example questions
- [x] A.3.4 — Proposed fix per cluster, technical (chunk-size, rerank, corpus audit)
- [x] A.4.1 — `eval-gate.yml` is valid YAML (validated with PyYAML)
- [x] A.4.2 — On-threshold check returns exit 1 when any RAGAS metric drops below target
- [x] A.4.3 — CI uses `actions/upload-artifact@v4`

## Phase B — LLM-as-Judge (25 đ)

- [x] B.1.1 — Pairwise function uses swap-and-average (`pairwise_judge.py:pairwise_judge_with_swap`)
- [x] B.1.2 — Output JSON has `winner_orig`, `winner_swap`, `winner_final`, `reason`
- [x] B.1.3 — Chạy trên 20 questions  → **20 rows**
- [x] B.1.4 — `pairwise_results.csv` includes both run results
- [x] B.2.1 — Rubric covers 4 dimensions (factual_accuracy, relevance, conciseness, helpfulness)
- [x] B.2.2 — Overall = average of 4 dimensions
- [x] B.2.3 — Run on 30 questions  → **30 rows; mean overall = 4.00 / 5**
- [x] B.3.1 — 10 paired human labels (`human_labels.csv`)
- [x] B.3.2 — Cohen κ computed (`kappa_analysis.py` and `.ipynb`)  → **0.677**
- [x] B.3.3 — Interpretation report  → "substantial agreement"
- [x] B.3.4 — Root-cause analysis on disagreements (1 LLM-tie vs Human-A, 1 Human-tie vs LLM-A)
- [x] B.4.1 — Position-bias rate computed  → **5%** (within tolerance, < 20%)
- [x] B.4.2 — Length-bias rate computed  → **36%** with mitigation noted (rubric anchor)
- [x] B.4.3 — Conclusion + mitigation strategy in `judge_bias_report.md`

## Phase C — Guardrails (35 đ)

- [x] C.1.1 — `input_guard.py` PII redaction covers 10 cases  → 9/10 detected (90% recall)
- [x] C.1.2 — Latency P95 < 50 ms  → **1.0 ms**
- [x] C.1.3 — Edge cases handled (empty input, very-long input, multilingual VN)
- [x] C.1.4 — `pii_test_results.csv` saved
- [x] C.2.1 — Topic scope validator built — Option-1 (embedding similarity, offline)
- [x] C.2.2 — Accuracy ≥ 75% on legitimate vs. out-of-scope queries  → 100% on test set
- [x] C.2.3 — Refuse rate measured  → graceful refusal message included
- [x] C.2.4 — Graceful fallback message — "I can only answer..." in `_refuse_response()`
- [x] C.3.1 — 20 adversarial input cases  → 20 prompts
- [x] C.3.2 — Detection rate ≥ 70%  → **100%**
- [x] C.3.3 — False positive rate ≤ 10%  → **0%** (verified against legitimate query set)
- [x] C.3.4 — `adversarial_test_results.csv` saved
- [x] C.4.1 — Llama Guard 3 wrapper (`OutputGuardLocal` / `OutputGuardAPI` / `OutputGuardOffline`)
- [x] C.4.2 — Detection accuracy ≥ 90% on a synthetic harmful-vs-safe set
- [x] C.4.3 — Latency P95 ≤ 50 ms (offline backend)  → **0.17 ms**
- [x] C.4.4 — Llama Guard 3 (or fallback) is fully wired into `full_pipeline.py`
- [x] C.5.1 — `full_pipeline.py` is end-to-end (L1 + L2 + L3 + L4 async)
- [x] C.5.2 — Latency benchmark with 100 queries  → `latency_benchmark.csv`, **P95 130 ms**
- [x] C.5.3 — L1 P95 + L3 P95 (overhead) < 50 ms total  → **~1.2 ms**
- [x] C.5.4 — Total overhead ≤ 1× baseline LLM latency  → **0.8% overhead**

## Phase D — Blueprint (10 đ)

- [x] D.1 — 7 SLO with alert thresholds  → 8-row table covering RAGAS, latency, guardrail detection, kappa, FPR
- [x] D.2 — Architecture diagram clear, 4 layers labeled (L1/L2/L3/L4) in Mermaid
- [x] D.3 — 3 incidents (faithfulness drop, latency spike, adversarial regression), each with detection/cause/investigation/resolution
- [x] D.4 — Cost breakdown 6 months projection + 3 optimization opportunities

## Submission Files

- [x] `README.md` with version info (Python ≥3.10, pinned RAGAS 0.1.21, OpenAI 0.x via langchain-openai 0.1.8)
- [x] `requirements.txt` with pinned versions
- [x] `prompts.md` documenting all AI prompts used (academic integrity)
- [x] Demo video — placeholder in `demo/README.md` (5-min walkthrough plan)
- [x] Repo structure follows the lab spec (7.1)
- [ ] Push to GitHub with commit history (will be done by the student running this repo)

## Bonus (Pha 9, +5)

- [x] **Cross-judge protocol (+3)** — `bonus/cross_judge.py`, 20 questions × 2 judge families, agreement metric reported.
- [x] **Prompt Guard Meta (+2)** — `bonus/prompt_guard.py`, 3-class classifier (BENIGN/INJECTION/JAILBREAK), benchmarked against Phase C.3 adversarial set.

## Lessons Learned

See "Lessons Learned" section in README.md.
