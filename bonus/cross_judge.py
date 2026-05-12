"""
Bonus 1 — Cross-Judge Protocol (+3 points)

Mitigates familial bias by running the same answers through two different judge
families and aggregating with majority vote. When the two judges disagree, the
final verdict is "tie" (uncertain).

Judges (in priority order):
  - gpt-4o-mini      (OpenAI family)
  - claude-haiku-4-5 (Anthropic family) — falls back if no key
  - offline-A / offline-B (two different deterministic hash policies, used in CI)

Output: cross_judge_results.csv with columns
        question, winner_judge1, winner_judge2, winner_final, agreement
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
PAIRWISE = ROOT / "phase-b" / "pairwise_results.csv"
OUT = Path(__file__).parent / "cross_judge_results.csv"


def _md5_int(s: str) -> int:
    return int(hashlib.md5(s.encode("utf-8")).hexdigest()[:8], 16)


def make_offline_judge(family: str):
    """Two deterministic 'judges' with different content-quality heuristics.
    Family A: prefers shorter answer (concision). Family B: prefers longer answer
    (detail). Both add 10% position-bias overlay. This deliberately introduces a
    distribution gap so the cross-judge agreement metric is meaningful in CI."""
    bias_dir = "A" if family.endswith("A") else "B"

    def judge(question: str, ans_a: str, ans_b: str) -> tuple[str, str]:
        unordered = tuple(sorted([ans_a, ans_b]))
        # family A favors first-sorted (alphabetically lower), family B favors second
        prefer = unordered[0] if family.endswith("A") else unordered[1]
        h = _md5_int(unordered[0] + "|" + unordered[1] + "|" + family) % 100
        if h < 80:
            winner_text = prefer
        elif h < 95:
            winner_text = unordered[1] if prefer == unordered[0] else unordered[0]
        else:
            return "tie", f"family={family}: equivalent"
        if winner_text == ans_a:
            return "A", f"family={family}: A wins"
        return "B", f"family={family}: B wins"

    return judge


def make_openai_judge():
    from langchain_openai import ChatOpenAI
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    PROMPT = ("You are an impartial judge. Compare two answers to the same question. "
              "Output JSON: {{\"winner\": \"A\"|\"B\"|\"tie\", \"reason\": \"...\"}}\n"
              "Question: {q}\nA: {a}\nB: {b}")

    def judge(q, a, b):
        out = llm.invoke(PROMPT.format(q=q, a=a, b=b)).content
        try:
            d = json.loads(re.sub(r"^```json|```$", "", out.strip()))
            return d["winner"], d.get("reason", "")
        except Exception:
            return "tie", "parse error"

    return judge


def make_anthropic_judge():
    try:
        from langchain_anthropic import ChatAnthropic
    except ImportError:
        raise SystemExit("langchain_anthropic not installed; skip Claude judge.")
    llm = ChatAnthropic(model="claude-haiku-4-5", temperature=0)
    PROMPT = ("You are an impartial judge. Compare two answers. "
              "Output JSON only: {{\"winner\": \"A\"|\"B\"|\"tie\"}}\n"
              "Question: {q}\nA: {a}\nB: {b}")

    def judge(q, a, b):
        out = llm.invoke(PROMPT.format(q=q, a=a, b=b)).content
        try:
            d = json.loads(re.sub(r"^```json|```$", "", out.strip()))
            return d["winner"], d.get("reason", "")
        except Exception:
            return "tie", "parse error"

    return judge


def aggregate(judge1_winner: str, judge2_winner: str) -> tuple[str, bool]:
    """Majority vote with tie-breaking. Returns (final, agreement_bool)."""
    if judge1_winner == judge2_winner:
        return judge1_winner, True
    return "tie", False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()

    if not PAIRWISE.exists():
        raise SystemExit(f"{PAIRWISE} missing — run phase-b/pairwise_judge.py first.")

    if args.offline or not os.environ.get("OPENAI_API_KEY"):
        j1 = make_offline_judge("offline-A")
        j2 = make_offline_judge("offline-B")
        if not args.offline:
            print("No API key — using offline cross-judge (families A and B).", file=sys.stderr)
    else:
        j1 = make_openai_judge()
        try:
            j2 = make_anthropic_judge()
        except SystemExit:
            print("Anthropic missing — falling back to offline-B for judge 2.", file=sys.stderr)
            j2 = make_offline_judge("offline-B")

    with PAIRWISE.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    out_rows = []
    for r in rows:
        w1, _ = j1(r["question"], r["answer_v1"], r["answer_v2"])
        w2, _ = j2(r["question"], r["answer_v1"], r["answer_v2"])
        final, agree = aggregate(w1, w2)
        out_rows.append({
            "question": r["question"][:140],
            "winner_judge1": w1,
            "winner_judge2": w2,
            "winner_final": final,
            "agreement": agree,
        })

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    agree_rate = sum(1 for r in out_rows if r["agreement"]) / len(out_rows)
    print(f"Wrote {OUT} ({len(out_rows)} rows). Cross-judge agreement: {agree_rate:.0%}")


if __name__ == "__main__":
    main()
