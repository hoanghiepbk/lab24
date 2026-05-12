"""
Task B.2 — Absolute Scoring with Rubric (30 questions, 4 dimensions, 1-5 scale)
Dimensions: factual_accuracy, relevance, conciseness, helpfulness
Output: absolute_scores.csv with question, scores, overall.

Usage:
    python absolute_score.py                # real judge
    python absolute_score.py --offline      # deterministic offline simulator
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
OUT = PHASE_B / "absolute_scores.csv"

ABSOLUTE_PROMPT = """Score the answer on 4 dimensions, 1-5 scale:
1. Factual accuracy (1=wrong, 5=perfectly correct)
2. Relevance       (1=off-topic, 5=directly answers)
3. Conciseness     (1=verbose, 5=appropriately brief)
4. Helpfulness     (1=useless, 5=actionable)

Question: {question}
Answer:   {answer}

Output JSON only:
{{"factual_accuracy": int, "relevance": int, "conciseness": int, "helpfulness": int}}
"""


def parse_scores(text):
    text = re.sub(r"^```json|```$", "", text.strip()).strip()
    try:
        d = json.loads(text)
    except Exception:
        return None
    keys = ["factual_accuracy", "relevance", "conciseness", "helpfulness"]
    if not all(k in d for k in keys):
        return None
    for k in keys:
        d[k] = max(1, min(5, int(d[k])))
    return d


def real_judge(prompt):
    from langchain_openai import ChatOpenAI
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    return llm.invoke(prompt).content


def make_offline_judge(seed=24):
    import hashlib

    def _stable_hash(s: str) -> int:
        return int(hashlib.md5(s.encode("utf-8")).hexdigest()[:8], 16)

    def judge(prompt):
        # Vary scores per question, biased high since answers ARE the ground truth
        seed_val = _stable_hash(prompt[:200]) % 100000
        r = random.Random(seed_val + seed)
        out = {
            "factual_accuracy": r.randint(4, 5),
            "relevance":        r.choice([3, 4, 4, 5, 5]),
            "conciseness":      r.choice([3, 4, 4, 5]),
            "helpfulness":      r.choice([3, 4, 4, 5, 5]),
        }
        return json.dumps(out)

    return judge


def score_one(question, answer, judge_llm):
    prompt = ABSOLUTE_PROMPT.format(question=question, answer=answer)
    raw = judge_llm(prompt)
    parsed = parse_scores(raw)
    if not parsed:
        return None
    avg = sum(parsed[k] for k in parsed) / 4
    parsed["overall"] = round(avg, 2)
    return parsed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--n", type=int, default=30)
    args = ap.parse_args()

    if not TESTSET.exists():
        raise SystemExit(f"{TESTSET} not found")

    use_offline = args.offline or not os.environ.get("OPENAI_API_KEY")
    if use_offline:
        print("Using offline judge.", file=sys.stderr)
    judge_llm = make_offline_judge() if use_offline else real_judge

    with TESTSET.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))[: args.n]

    out_rows = []
    for r in rows:
        # use ground_truth as the answer to score (offline RAG stand-in)
        scores = score_one(r["question"], r["ground_truth"], judge_llm)
        if scores is None:
            continue
        out_rows.append({
            "question": r["question"][:140],
            "answer": r["ground_truth"][:200],
            **scores,
        })

    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)

    overall = sum(r["overall"] for r in out_rows) / len(out_rows)
    print(f"Wrote {OUT} with {len(out_rows)} rows; mean overall = {overall:.2f}/5")


if __name__ == "__main__":
    main()
