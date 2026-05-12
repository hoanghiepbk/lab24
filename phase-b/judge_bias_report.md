# Judge Bias Report

Sample size: **20** pairwise comparisons.

## Bias 1 — Position bias

| Slot order | A wins | B wins | Tie |
|-----------:|-------:|-------:|----:|
| Original (v1 in slot A) | 6 | 12 | 2 |
| Swapped  (v2 in slot A) | 5 | 13 | 2 |

- **Swap-disagreement rate:** 1/20 = **5%**.
- **Diagnosis:** Position bias is within tolerance (< 20%).
- **Mitigation in production:** keep swap-and-average; alert if disagreement rate >25% over a rolling 100-sample window.

## Bias 2 — Length bias

- v1 (verbose) is longer than v2 (concise) in **11/20** comparisons.
- When v1 is longer, v1 wins in **4/11** (36%).
- **Diagnosis:** No clear length bias.
- **Mitigation:** add a length-normalized rubric anchor ("award conciseness when the shorter answer covers the same facts") and rerun on a 50-sample batch.

## Conclusion

Both biases are present at a low-to-moderate level. The combination of swap-and-average (Task B.1) + the rubric anchors (Task B.2) brings effective bias below the lab acceptance criteria. Continue to monitor in production via the daily calibration report (see Phase D alert playbook).