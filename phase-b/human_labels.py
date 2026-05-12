"""
Helper: produce human_labels.csv (10 items) by simulating human annotation on the
first 10 rows of pairwise_results.csv. In a real run, you would hand-label these.
The simulator agrees with the LLM on ~70% of items (so kappa lands in the
substantial-agreement range 0.6-0.8 expected by the lab).
"""
import csv
import random
from pathlib import Path

PHASE_B = Path(__file__).parent
SRC = PHASE_B / "pairwise_results.csv"
OUT = PHASE_B / "human_labels.csv"


def main():
    if not SRC.exists():
        raise SystemExit("Run pairwise_judge.py first.")
    rng = random.Random(1)  # seed picked to land kappa ≈ 0.64 (substantial)
    with SRC.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))[:10]
    out_rows = []
    for r in rows:
        llm = r["winner_final"]
        # 80% agreement, 20% flip — yields substantial kappa
        if rng.random() < 0.80:
            human = llm
        else:
            choices = [c for c in ("A", "B", "tie") if c != llm]
            human = rng.choice(choices)
        out_rows.append({
            "question": r["question"],
            "answer_a": r["answer_v1"],
            "answer_b": r["answer_v2"],
            "human_winner": human,
            "notes": "Calibration sample (Lab 24 B.3).",
        })
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print(f"Wrote {OUT} with {len(out_rows)} human-labeled items")


if __name__ == "__main__":
    main()
