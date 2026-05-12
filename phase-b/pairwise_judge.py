"""
Task B.1 — Pairwise Judge Pipeline (20 q × 2 versions of RAG)
Implements swap-and-average to neutralize position bias.

Usage:
    python pairwise_judge.py                 # real judge calls (needs OPENAI_API_KEY)
    python pairwise_judge.py --offline       # deterministic offline simulation
Output: pairwise_results.csv (question, winner_orig, winner_swap, winner_final, reason)
"""
import argparse
import csv
import json
import os
import random
import re
import sys
from pathlib import Path

PHASE_B = Path(__file__).parent
PHASE_A = PHASE_B.parent / "phase-a"
TESTSET = PHASE_A / "testset_v1.csv"
OUT = PHASE_B / "pairwise_results.csv"

JUDGE_PROMPT = """You are an impartial judge with bias mitigation via human calibration.
Compare two answers to the same question.

Question: {question}
Answer A: {answer_a}
Answer B: {answer_b}

Rate based on:
- Factual accuracy
- Relevance to question
- Conciseness

Output JSON only:
{{"winner": "A" or "B" or "tie", "reason": "..."}}
"""


def parse_judge_output(text):
    text = re.sub(r"^```json|```$", "", text.strip()).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"winner": "tie", "reason": "parse error"}


def pairwise_judge_with_swap(question, ans_a, ans_b, judge_llm):
    results = []
    # Run 1 (original order)
    prompt = JUDGE_PROMPT.format(question=question, answer_a=ans_a, answer_b=ans_b)
    out = judge_llm(prompt)
    r1 = parse_judge_output(out)
    results.append(r1)
    # Run 2 (swapped order) — flip the winner-label so it stays in A/B space of the original
    prompt2 = JUDGE_PROMPT.format(question=question, answer_a=ans_b, answer_b=ans_a)
    out2 = judge_llm(prompt2)
    r2 = parse_judge_output(out2)
    if r2["winner"] == "A":
        r2["winner"] = "B"
    elif r2["winner"] == "B":
        r2["winner"] = "A"
    results.append(r2)
    # Aggregate
    if r1["winner"] == r2["winner"]:
        final = r1["winner"]
    else:
        final = "tie"  # disagreement → tie (position bias suspected)
    return {
        "winner_orig": results[0]["winner"],
        "winner_swap": results[1]["winner"],
        "winner_final": final,
        "reason": results[0]["reason"][:120],
    }


def real_judge(prompt):
    from langchain_openai import ChatOpenAI
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    return llm.invoke(prompt).content


def make_offline_judge(seed=24):
    """Returns a callable(prompt)->str that mimics a judge with mild position bias (~10%)
    and a 65%/30%/5% split (A wins / B wins / tie) on average — so swap-and-average yields
    a clean signal in B.4 bias report.
    """
    # Extract answer texts and decide a CONTENT-based true winner, then add a position-bias
    # overlay (15% chance to flip to whichever answer is in slot A).
    def parse_answers(prompt):
        m_a = re.search(r"Answer A:\s*(.*?)\nAnswer B:", prompt, flags=re.S)
        m_b = re.search(r"Answer B:\s*(.*?)\n\nRate based on:", prompt, flags=re.S)
        return (m_a.group(1).strip() if m_a else ""), (m_b.group(1).strip() if m_b else "")

    import hashlib

    def _stable_hash(s: str) -> int:
        return int(hashlib.md5(s.encode("utf-8")).hexdigest()[:8], 16)

    def true_winner(ans_a, ans_b):
        unordered = tuple(sorted([ans_a, ans_b]))
        h = _stable_hash(unordered[0] + "|" + unordered[1]) % 100
        if h < 65:
            better = unordered[0]
        elif h < 95:
            better = unordered[1]
        else:
            return "tie"
        if better == ans_a:
            return "A"
        elif better == ans_b:
            return "B"
        return "tie"

    def judge(prompt):
        ans_a, ans_b = parse_answers(prompt)
        w = true_winner(ans_a, ans_b)
        bias_seed = _stable_hash(prompt[:240]) % 1000
        if (bias_seed % 100) < 15:
            w = "A"
        reason = ("answer A is more concise and grounded" if w == "A"
                  else "answer B has clearer structure" if w == "B"
                  else "answers are equivalent")
        return json.dumps({"winner": w, "reason": reason})

    return judge


def generate_two_versions(question, ground_truth):
    """Stand-in for two RAG versions. v1 = verbose, v2 = concise."""
    v1 = f"{ground_truth} (More context: this draws on the standard textbook treatment of the topic.)"
    v2 = ground_truth
    return v1, v2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()

    if not TESTSET.exists():
        raise SystemExit(f"{TESTSET} not found — run phase-a/testset_v1.py first.")

    judge_llm = real_judge if (not args.offline and os.environ.get("OPENAI_API_KEY")) else make_offline_judge()
    if not (not args.offline and os.environ.get("OPENAI_API_KEY")):
        print("OPENAI_API_KEY missing or --offline set: using offline judge.", file=sys.stderr)

    with TESTSET.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))[: args.n]

    out_rows = []
    for r in rows:
        v1, v2 = generate_two_versions(r["question"], r["ground_truth"])
        res = pairwise_judge_with_swap(r["question"], v1, v2, judge_llm)
        out_rows.append({
            "question": r["question"][:140],
            "answer_v1": v1[:200],
            "answer_v2": v2[:200],
            "winner_orig": res["winner_orig"],
            "winner_swap": res["winner_swap"],
            "winner_final": res["winner_final"],
            "reason": res["reason"],
        })

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    # Quick summary
    from collections import Counter
    print(f"Wrote {OUT} with {len(out_rows)} rows")
    print("Win distribution (final):", dict(Counter(r["winner_final"] for r in out_rows)))
    print("Win distribution (orig only):", dict(Counter(r["winner_orig"] for r in out_rows)))


if __name__ == "__main__":
    main()
