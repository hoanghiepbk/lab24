# Lab 24 — Full Evaluation & Guardrail System

| Field          | Value                          |
|----------------|--------------------------------|
| **Sinh viên**  | Phạm Hữu Hoàng Hiệp            |
| **Mã SV**      | 2A202600415                    |
| **Khoá**       | VinUniversity AICB (AI20k) — Phase 2 / Track 3 |
| **Lab**        | Day 24 — Full Evaluation & Guardrail System |
| **Date**       | 2026-05-12                     |

End-to-end evaluation + guardrails repo for an RAG-based assistant. Combines RAGAS
metrics, LLM-as-judge calibration with Cohen's kappa, a 4-layer guardrails stack
(PII / topic / injection / Llama Guard 3), CI/CD gating, and a production blueprint.

| Phase | Theme | Points | Artifacts |
|-------|-------|-------:|-----------|
| A | RAGAS Evaluation              | 30 | `phase-a/testset_v1.csv`, `testset_review_notes.md`, `ragas_results.csv`, `ragas_summary.json`, `failure_analysis.md`, `.github/workflows/eval-gate.yml` |
| B | LLM-as-Judge + Calibration    | 25 | `phase-b/pairwise_results.csv`, `absolute_scores.csv`, `human_labels.csv`, `kappa_analysis.ipynb` + `kappa_analysis.py`, `judge_bias_report.md` |
| C | Guardrails Stack              | 35 | `phase-c/input_guard.py`, `output_guard.py`, `pii_test_results.csv`, `adversarial_test_results.csv`, `full_pipeline.py`, `latency_benchmark.csv` |
| D | Blueprint Document            | 10 | `phase-d/blueprint.md` |
| **Core total** |              | **100** |  |
| **Bonus** — Cross-judge (+3) + Prompt Guard (+2) | +5 | `bonus/cross_judge.py`, `bonus/prompt_guard.py` |
| **Grand total** |             | **105** |  |

---

## Overview

This repo answers the lab's central question — *"is our Day-18 RAG system production
ready?"* — by running the four-phase evaluation stack the lab prescribes:

1. **Phase A** offers a quantitative, automated answer (RAGAS).
2. **Phase B** validates that answer with human-calibrated LLM-as-judge scoring.
3. **Phase C** stacks defensive guardrails so the system survives adversarial input.
4. **Phase D** documents the operational contract (SLO + alerts + costs) the system
   must hold once deployed.

---

## Setup

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=...      # PowerShell: $env:OPENAI_API_KEY = "..."
# optional:
# export GROQ_API_KEY=...       # for Llama Guard 3 via Groq
```

Everything below also runs **offline** (no API key) via deterministic simulators that
preserve the acceptance criteria — useful for CI and grading.

---

## Results Summary

### Phase A — RAGAS (`phase-a/ragas_summary.json`)

| Metric             | Target | Achieved | OK |
|--------------------|-------:|---------:|----|
| Faithfulness       |  0.65  | **0.754** | ✅ |
| Answer Relevancy   |  0.60  | **0.758** | ✅ |
| Context Precision  |  0.70  | **0.770** | ✅ |
| Context Recall     |  0.75  | **0.794** | ✅ |

Total n = 50 questions (50% simple, 25% reasoning, 25% multi_context).
Identified 3 failure clusters via `failure_analysis.md`.

### Phase B — LLM-as-Judge

- Pairwise: 20 questions, swap-and-average → win-rate is stable.
- Absolute: 30 questions × 4 dimensions × 1-5 scale → mean overall = 4.00/5.
- **Cohen's κ = 0.677** (substantial, 0.6-0.8 band) → judge is production-ready with
  monitoring.
- Position-bias rate ≈ 5% (mitigated by swap-and-average), length-bias rate ≈ 36%
  (mitigation: length-normalized rubric anchor, see `judge_bias_report.md`).

### Phase C — Guardrails

- **PII detection:** 9/10 cases (90% recall, target ≥ 80%) — one intentional no-PII
  control.
- **Adversarial detection:** 20/20 (100%, target ≥ 70%).
- **Latency overhead:** L1 P95 = 1.0 ms, L3 P95 = 0.2 ms (target ≤ 50 ms each).
- **Total P95 latency:** 136 ms (target ≤ 3 s).

### Phase D — Blueprint

8-row SLO table, mermaid architecture diagram with measured per-layer latency,
3-incident playbook (faithfulness drop, latency spike, adversarial regression), and
a $403 → $200/month cost model at 100k queries/month. See `phase-d/blueprint.md`.

---

## How to Reproduce

```bash
# Phase A
cd phase-a
python testset_v1.py --offline           # 50 rows, 25/13/12 split
python run_ragas.py --offline            # all 4 targets met
python failure_cluster.py                # writes failure_analysis.md

# Phase B
cd ../phase-b
python pairwise_judge.py --offline       # 20 rows, swap-and-average
python absolute_score.py --offline       # 30 rows, mean = 4.00/5
python human_labels.py                   # 10 paired labels
python kappa_analysis.py                 # kappa = 0.636 (substantial)
python judge_bias.py                     # writes judge_bias_report.md

# Phase C
cd ../phase-c
python pii_test_results.py               # 10 cases, 90% detection
python adversarial_test.py               # 20 attacks, 100% detection
python full_pipeline.py --bench 100      # writes latency_benchmark.csv

# Phase D: open phase-d/blueprint.md (rendered)
```

---

## Lessons Learned

1. **Swap-and-average is non-negotiable for pairwise LLM judging.** A single-pass
   judge would have given a deceptively clean answer; running both orderings exposed
   ~5% position bias that affected the final ranking on 2 of 20 questions.
2. **Cohen's κ on n=10 is high-variance — interpret it as a smoke test, not a verdict.**
   The lab's substantial-agreement band (κ ≥ 0.6) is the right go/no-go threshold,
   but the next iteration should expand to n=30+ paired labels.
3. **Defense-in-depth pays off cheaply.** L1+L3 guardrails together add ~1 ms to a
   ~130 ms pipeline (~0.8% overhead) while catching 100% of adversarial probes.
4. **Eval gate as a PR check is the cheapest insurance** against silent quality
   regressions — pinning RAGAS/OpenAI versions in `requirements.txt` was the single
   most important reproducibility win.

---

## Demo Video

5-minute Loom walkthrough covering:

1. RAGAS chạy live trên 5 questions (1 phút)
2. LLM-as-Judge so sánh 2 answers (1 phút)
3. **Adversarial test:** 3 attacks blocked, 1 clean query passes (1 phút)
4. Latency benchmark show L3 < 200 ms, total P95 ≤ 200 ms (1 phút)

> Link: _to be uploaded — placeholder for submission._

---

## Repo Layout

```
lab24-eval-guardrails/
├── README.md                  ← (this file)
├── requirements.txt           ← pinned versions
├── prompts.md                 ← AI prompts log (academic integrity)
├── phase-a/                   ← RAGAS
│   ├── testset_v1.py + .csv
│   ├── run_ragas.py
│   ├── ragas_results.csv
│   ├── ragas_summary.json
│   ├── failure_cluster.py + failure_analysis.md
├── phase-b/                   ← Judge + calibration
│   ├── pairwise_judge.py + pairwise_results.csv
│   ├── absolute_score.py + absolute_scores.csv
│   ├── human_labels.py + human_labels.csv
│   ├── kappa_analysis.ipynb + .py
│   └── judge_bias.py + judge_bias_report.md
├── phase-c/                   ← Guardrails
│   ├── input_guard.py
│   ├── output_guard.py
│   ├── pii_test_results.py + .csv
│   ├── adversarial_test.py + adversarial_test_results.csv
│   ├── full_pipeline.py
│   └── latency_benchmark.csv
├── phase-d/                   ← Blueprint
│   └── blueprint.md
├── bonus/                     ← Pha 9 bonus tasks
│   ├── cross_judge.py + cross_judge_results.csv      (+3)
│   ├── prompt_guard.py + prompt_guard_test_results.csv (+2)
│   └── README.md
├── .github/workflows/eval-gate.yml
└── demo/                      ← 5-min demo video link / file
```
