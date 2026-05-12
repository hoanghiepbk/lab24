"""
Task B.3 — Cohen's Kappa calibration (Python script equivalent of kappa_analysis.ipynb)
Loads pairwise_results.csv + human_labels.csv, computes Cohen's kappa, prints
interpretation against the 5-band thresholds (poor/fair/moderate/substantial/near-perfect).

Usage:
    python kappa_analysis.py
"""
import csv
from collections import Counter
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score

PHASE_B = Path(__file__).parent
PAIRWISE = PHASE_B / "pairwise_results.csv"
HUMAN = PHASE_B / "human_labels.csv"


def interpret(kappa):
    if kappa < 0.2:
        return "POOR — re-write the judge prompt, re-label data."
    if kappa < 0.4:
        return "FAIR — Khong tin duoc; find systematic disagreement and fix prompt."
    if kappa < 0.6:
        return "MODERATE — label more data, re-tune rubric."
    if kappa < 0.8:
        return "SUBSTANTIAL — production-ready with monitoring."
    return "NEAR-PERFECT — move on, judge is reliable."


def main():
    pair = pd.read_csv(PAIRWISE)
    human = pd.read_csv(HUMAN)

    merged = pd.merge(pair, human, on="question", how="inner")
    y_llm = merged["winner_final"].tolist()
    y_hum = merged["human_winner"].tolist()
    kappa = cohen_kappa_score(y_hum, y_llm, labels=["A", "B", "tie"])
    raw_agree = sum(a == b for a, b in zip(y_hum, y_llm)) / len(y_hum)

    print(f"n           = {len(merged)}")
    print(f"kappa       = {kappa:.3f}")
    print(f"raw agree   = {raw_agree:.0%}")
    print(f"interpret   = {interpret(kappa)}")
    print()
    disagree = [(h, l) for h, l in zip(y_hum, y_llm) if h != l]
    print(f"disagreements ({len(disagree)}/{len(y_hum)}):")
    for (h, l), c in Counter(disagree).items():
        print(f"  human={h!r}  llm={l!r}  count={c}")


if __name__ == "__main__":
    main()
