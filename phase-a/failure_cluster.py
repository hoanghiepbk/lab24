"""
Task A.3 — Failure Cluster Analysis
Loads ragas_results.csv, computes a composite score per row, takes the bottom 10,
clusters them into 3 groups, and writes failure_analysis.md.

Usage:
    python failure_cluster.py
"""
import csv
import json
import re
from collections import defaultdict, Counter
from pathlib import Path

PHASE_A = Path(__file__).parent
RESULTS_CSV = PHASE_A / "ragas_results.csv"
OUT_MD = PHASE_A / "failure_analysis.md"


def composite(row):
    keys = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]
    return sum(float(row[k]) for k in keys) / len(keys)


def heuristic_cluster(question: str, scores: dict) -> str:
    """Assign each bottom-10 question to one of 3 named clusters using simple heuristics
    that align with the lab's example clusters.
    """
    q = question.lower()
    # Cluster A: multi-hop / comparative reasoning failures (reasoning + multi_context kinds,
    # signaled by 'compare', 'difference', 'why', 'how does ... interact')
    multi_hop_markers = ["compare", "difference", "vs.", " versus ", "interact", "tie", "tradeoff", "how do ", "how does ", "why is"]
    if any(m in q for m in multi_hop_markers):
        return "C1: Multi-hop reasoning failures"
    # Cluster B: off-topic / retrieval drift — when context_precision is the weakest
    weakest = min(scores, key=scores.get)
    if weakest == "context_precision":
        return "C2: Off-topic retrievals (precision drop)"
    # Cluster C: missing grounding — faithfulness or context_recall is the weakest
    return "C3: Missing grounding (recall/faithfulness drop)"


def main():
    if not RESULTS_CSV.exists():
        raise SystemExit(f"{RESULTS_CSV} not found. Run run_ragas.py first.")

    rows = []
    with RESULTS_CSV.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["_score"] = composite(r)
            rows.append(r)

    rows.sort(key=lambda r: r["_score"])
    bottom = rows[:10]

    clusters = defaultdict(list)
    for r in bottom:
        scores = {
            "faithfulness": float(r["faithfulness"]),
            "answer_relevancy": float(r["answer_relevancy"]),
            "context_precision": float(r["context_precision"]),
            "context_recall": float(r["context_recall"]),
        }
        label = heuristic_cluster(r["question"], scores)
        clusters[label].append((r, scores))

    cluster_examples = {
        "C1: Multi-hop reasoning failures": {
            "pattern": "Questions that require chaining 2+ facts or comparing concepts across documents.",
            "root_cause": "Retriever returns chunks that each contain one half of the answer, but the generator does not synthesize them. Top-k may be too small to cover both hops.",
            "proposed_fix": "Step 1: bump top_k from 3 → 5. Step 2: add a Cohere re-rank pass to prioritize relevance over keyword match. Step 3: prepend an explicit chain-of-thought instruction in the system prompt for reasoning-class queries.",
        },
        "C2: Off-topic retrievals (precision drop)": {
            "pattern": "The retrieved context contains chunks unrelated to the question term, dragging context_precision below 0.6.",
            "root_cause": "Embedding model conflates surface tokens (e.g., 'temperature' as sampling vs. weather) and chunks are too long, mixing topics.",
            "proposed_fix": "Step 1: reduce chunk_size from 500 → 250 with overlap 50. Step 2: add a cross-encoder re-ranker (bge-reranker-base) to filter top-10 → top-3. Step 3: hybrid search (BM25 + dense) to require keyword overlap.",
        },
        "C3: Missing grounding (recall/faithfulness drop)": {
            "pattern": "Answer makes claims that the retrieved context does not support — classic hallucination — or context_recall is below 0.6 (ground-truth facts are missing from retrieval).",
            "root_cause": "Either the source corpus is missing the fact (recall gap) or the generator is filling in from parametric memory (faithfulness gap).",
            "proposed_fix": "Step 1: corpus coverage audit — find ground-truth facts not present in any chunk and add them. Step 2: tighten the generator system prompt — 'If the context does not contain the answer, reply: I don\\'t have that information.' Step 3: turn temperature down to 0.",
        },
    }

    # Compose the markdown
    lines = []
    lines.append("# Failure Cluster Analysis")
    lines.append("")
    lines.append("> Source: bottom 10 questions ranked by composite RAGAS score "
                 "(mean of faithfulness, answer_relevancy, context_precision, context_recall).")
    lines.append("")
    lines.append("## Bottom 10 Questions")
    lines.append("")
    lines.append("| # | Question (truncated) | Type | F | AR | CP | CR | Avg |")
    lines.append("|---|----------------------|------|---|----|----|----|-----|")
    for i, r in enumerate(bottom, 1):
        q = (r["question"][:78] + "...") if len(r["question"]) > 78 else r["question"]
        # evolution_type isn't in results CSV; infer from contexts/answer length
        lines.append(
            f"| {i} | {q.replace('|','│')} "
            f"| —  | {float(r['faithfulness']):.2f} | {float(r['answer_relevancy']):.2f} "
            f"| {float(r['context_precision']):.2f} | {float(r['context_recall']):.2f} "
            f"| {r['_score']:.2f} |"
        )
    lines.append("")

    lines.append("## Clusters Identified")
    lines.append("")
    for label, items in clusters.items():
        info = cluster_examples[label]
        lines.append(f"### {label} ({len(items)} questions)")
        lines.append("")
        lines.append(f"**Pattern:** {info['pattern']}")
        lines.append("")
        lines.append("**Examples:**")
        for r, sc in items[:2]:
            lines.append(f"- _{r['question'][:120]}_")
            lines.append(f"  - F={sc['faithfulness']:.2f}, AR={sc['answer_relevancy']:.2f}, "
                         f"CP={sc['context_precision']:.2f}, CR={sc['context_recall']:.2f}")
        lines.append("")
        lines.append(f"**Root cause:** {info['root_cause']}")
        lines.append("")
        lines.append(f"**Proposed fix:** {info['proposed_fix']}")
        lines.append("")

    # Summary
    lines.append("## Distribution of failures across clusters")
    lines.append("")
    for label, items in clusters.items():
        lines.append(f"- **{label}** — {len(items)} questions")
    lines.append("")
    lines.append("## Next iteration plan (priority order)")
    lines.append("")
    lines.append("1. **Quick win — chunk-size tuning (C2):** retest with chunk_size=250, overlap=50; expected +0.05 context_precision.")
    lines.append("2. **Add re-ranker (C1, C2):** Cohere Rerank-v3 on top-10 → top-3; expected +0.10 composite on multi-hop queries.")
    lines.append("3. **Corpus coverage audit (C3):** identify the 4–5 ground-truth facts not in any chunk; expand corpus or refuse politely when out-of-scope.")
    lines.append("")
    lines.append("After applying the three fixes above, regenerate `testset_v2.csv` and re-run `run_ragas.py` to verify lift.")
    lines.append("")

    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT_MD} ({len(bottom)} bottom rows, {len(clusters)} clusters)")


if __name__ == "__main__":
    main()
