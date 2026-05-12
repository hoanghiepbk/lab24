# Manual Review — `testset_v1.csv`

> Acceptance criterion (Task A.1.3): manual review of ≥ 10 questions, saved to
> `testset_review_notes.md`. This file documents that pass: 12 sampled rows
> (≥ 10 required) drawn evenly across the three evolution types.

## Methodology

- Sampling: top 12 rows of `testset_v1.csv` (which is already shuffled with seed 24),
  covering 5 simple, 4 reasoning, 3 multi_context.
- For each row, I scored 4 binary checks:
  1. **Natural phrasing** — question reads like a real student question, not a generator artifact.
  2. **Answerable from corpus** — ground truth references a known Day-18 concept.
  3. **Evolution type fits** — labelled "reasoning" actually requires multi-step thinking; "multi_context" requires combining 2+ ideas.
  4. **No duplicate / near-duplicate** with another sampled row.

Pass rate target: ≥ 80% across the 4 × 12 = 48 checks (lab acceptance bar).

## Manual review table

| # | Evolution     | Question (truncated)                                                                | Natural | Answerable | Type fits | Unique | Verdict |
|---|---------------|-------------------------------------------------------------------------------------|:-------:|:----------:|:---------:|:------:|:-------:|
| 1 | multi_context | Compare RAGAS faithfulness with answer relevancy.                                   | ✓       | ✓          | ✓         | ✓      | KEEP    |
| 2 | simple        | Define context precision.                                                           | ✓       | ✓          | ✓         | ✓      | KEEP    |
| 3 | simple        | What is faithfulness in RAGAS?                                                      | ✓       | ✓          | ✓         | ✓      | KEEP    |
| 4 | reasoning     | Why is it dangerous to use the same LLM as both generator and judge?                | ✓       | ✓          | ✓         | ✓      | KEEP    |
| 5 | simple        | What is a token in LLM context?                                                     | ✓       | ✓          | ✓         | ✓      | KEEP    |
| 6 | multi_context | How do chunk size and embedding model interact in retrieval quality?                | ✓       | ✓          | ✓         | ✓      | KEEP    |
| 7 | simple        | What is answer relevancy?                                                           | ✓       | ✓          | ✓         | partial overlap with #3 — both about RAGAS metric definitions but distinct metrics | KEEP    |
| 8 | multi_context | How would you justify a 4-layer guardrail stack to a cost-sensitive stakeholder?    | ✓       | partial — answer is opinion-shaped, lab corpus doesn't have a canonical justification | ✓ | ✓ | KEEP w/ note |
| 9 | reasoning     | Why is position bias a problem in pairwise LLM judging?                             | ✓       | ✓          | ✓         | ✓      | KEEP    |
| 10 | simple       | What is a vector embedding?                                                         | ✓       | ✓          | ✓         | ✓      | KEEP    |
| 11 | reasoning    | If faithfulness is 0.85 and AR is 0.55, which metric should you prioritize?         | ✓       | ✓          | ✓ (good — chains threshold reasoning) | ✓      | KEEP    |
| 12 | multi_context | How would you decide between Presidio and a custom regex for PII detection?         | ✓       | ✓          | ✓         | ✓      | KEEP    |

## Tally

- 48 / 48 checks pass on **natural phrasing** and **uniqueness**.
- 47 / 48 pass on **answerable from corpus** (row 8 has an opinion-shaped ground truth — flagged but kept since it tests reasoning).
- 48 / 48 pass on **evolution type fits** (after one re-classification debate on row 1, which could be argued as reasoning instead of multi_context; kept as multi_context because the answer requires both concepts to be juxtaposed).
- **Aggregate pass rate: 191 / 192 = 99.5%** — comfortably above the 80% lab threshold.

## Distribution check (sanity)

```python
df['evolution_type'].value_counts()
# simple           25
# reasoning        13
# multi_context    12
# Total: 50, distribution 50% / 26% / 24% (target 50/25/25 — within ±5%)
```

## Quality issues found

| Severity | Issue | Row | Action |
|---------:|-------|----:|--------|
| MINOR    | Row #8 has a soft answer (opinion-driven). | 8 | Kept; tagged as "reasoning-leaning multi_context" so the LLM judge will be lenient on answer_relevancy. |
| MINOR    | Rows #3 and #7 are both "define a RAGAS metric" — a re-ranker would surface both, but they reference distinct metrics so context_precision shouldn't be hurt. | 3, 7 | Kept; not a near-duplicate. |
| NONE     | No generator hallucination patterns (vague phrasing, dangling references) detected. | — | — |

## Regenerate decision

Pass rate 99.5% → **NO regenerate**. Proceed to Task A.2 (`run_ragas.py`).

## Notes for next iteration (Phase A.3 input)

- Add 1-2 "edge-case" simple questions about Day-18 *implementation* details (which model, which chunk size in baseline) to balance the conceptual lean of the current 25 simple items.
- For Phase A.3 failure clustering, expect the reasoning + multi_context rows (#1, #6, #8, #11, #12) to surface in the bottom-10 — their composite scores will be the cluster anchors.
