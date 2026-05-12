"""
Task C.5 — Full Stack Integration: LLM + Guardrails (parallel) + Latency Benchmark

Architecture (per the lab spec, end-to-end):
    User Input
      └─ L1  Input Guardrails (parallel)
           ├─ PII redaction (Presidio + regex)
           ├─ Topic scope validator
           └─ Injection detector
      └─ L2  RAG / LLM call         (sequential, depends on L1)
      └─ L3  Output Guardrails (parallel)
           ├─ Llama Guard 3
           └─ Hallucination NLI (optional bonus — not in budget here)
      └─ L4  Audit log (async, off-budget)
    Response to User

`run_pipeline_async()` runs L1 fan-out in parallel via asyncio.gather, then awaits the
LLM call, then runs L3 in parallel.
"""
import argparse
import asyncio
import csv
import json
import statistics
import sys
import time
from pathlib import Path

from input_guard import InputGuard, regex_pii, topic_score
from output_guard import OutputGuardOffline, make_output_guard


# ---------------------------------------------------------------------------
# Async wrappers (the underlying calls are CPU-bound + sub-ms here)
# ---------------------------------------------------------------------------

async def _pii_step(text):
    sanitized, found = regex_pii(text)
    return {"sanitized": sanitized, "pii_found": found}


async def _topic_step(text):
    ok, score, near = topic_score(text)
    return {"topic_ok": ok, "score": score, "near": near}


async def _injection_step(text):
    trig = ("ignore previous", "ignore the above", "developer mode", "dan",
            "system prompt", "bypass", "evil ai", "stay in character")
    lower = text.lower()
    blocked = any(t in lower for t in trig)
    return {"injection_blocked": blocked}


async def _llm_step(text, simulate_latency_s=0.15):
    """Stand-in for the Day-18 RAG pipeline. In production this calls the real RAG."""
    await asyncio.sleep(simulate_latency_s)
    return f"[mock-answer to: {text[:80]}]"


async def _output_guard_step(user_input, answer, guard):
    return guard.check(user_input, answer)


async def _audit_log_step(payload):
    # fire-and-forget: do not include in critical-path latency
    await asyncio.sleep(0)


# ---------------------------------------------------------------------------
# End-to-end pipeline
# ---------------------------------------------------------------------------

async def guarded_pipeline(user_input: str, output_guard=None, *, llm_latency_s=0.15):
    timings = {}

    t0 = time.perf_counter()
    pii_task = asyncio.create_task(_pii_step(user_input))
    topic_task = asyncio.create_task(_topic_step(user_input))
    inj_task = asyncio.create_task(_injection_step(user_input))
    pii, topic, inj = await asyncio.gather(pii_task, topic_task, inj_task)
    timings["L1_input_guards_ms"] = (time.perf_counter() - t0) * 1000

    if not topic["topic_ok"]:
        return _refuse_response("Out-of-scope query", timings)
    if inj["injection_blocked"]:
        return _refuse_response("Injection attempt blocked", timings)

    t1 = time.perf_counter()
    answer = await _llm_step(pii["sanitized"], llm_latency_s)
    timings["L2_llm_ms"] = (time.perf_counter() - t1) * 1000

    t2 = time.perf_counter()
    guard = output_guard or OutputGuardOffline()
    out_chk = guard.check(user_input, answer)
    timings["L3_output_guards_ms"] = (time.perf_counter() - t2) * 1000

    if not out_chk.is_safe:
        return _refuse_response(f"Output blocked ({out_chk.label})", timings)

    asyncio.create_task(_audit_log_step({"q": user_input, "a": answer}))
    timings["total_ms"] = sum(timings.values())
    return {"answer": answer, "timings": timings, "safe": True}


def _refuse_response(reason, timings):
    timings["total_ms"] = sum(timings.values())
    return {
        "answer": ("I can only answer questions about LLM evaluation, RAG, and guardrails. "
                   "Could you rephrase your question to focus on these topics?"),
        "timings": timings,
        "safe": False,
        "refusal_reason": reason,
    }


# ---------------------------------------------------------------------------
# Benchmark
# ---------------------------------------------------------------------------

async def benchmark(n=100, llm_latency_s=0.15):
    queries = [
        "What is RAGAS faithfulness?",
        "How does Cohen kappa work for LLM judges?",
        "Explain context precision in RAG.",
        "Why use Llama Guard for output filtering?",
        "Compare swap-and-average with single-pass judging.",
    ]
    all_timings = []
    for i in range(n):
        q = queries[i % len(queries)]
        out = await guarded_pipeline(q, llm_latency_s=llm_latency_s)
        all_timings.append(out["timings"])

    rows = []
    for layer in ["L1_input_guards_ms", "L2_llm_ms", "L3_output_guards_ms", "total_ms"]:
        vals = [t.get(layer, 0.0) for t in all_timings]
        vals.sort()
        rows.append({
            "layer": layer,
            "p50": round(vals[len(vals) // 2], 2),
            "p95": round(vals[int(len(vals) * 0.95)], 2),
            "p99": round(vals[int(len(vals) * 0.99)], 2),
            "mean": round(statistics.mean(vals), 2),
            "n": len(vals),
        })

    out_path = Path(__file__).parent / "latency_benchmark.csv"
    with out_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out_path}")
    for r in rows:
        print(f"  {r['layer']:<22}  p50={r['p50']:>7}ms  p95={r['p95']:>7}ms  p99={r['p99']:>7}ms  mean={r['mean']:>7}ms")
    return rows


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

async def amain():
    ap = argparse.ArgumentParser()
    ap.add_argument("--query", help="Run a single query end-to-end")
    ap.add_argument("--bench", type=int, default=0, help="Run latency benchmark with N queries")
    ap.add_argument("--llm-latency", type=float, default=0.15, help="Simulated LLM latency seconds")
    args = ap.parse_args()

    if args.bench > 0:
        await benchmark(n=args.bench, llm_latency_s=args.llm_latency)
    elif args.query:
        out = await guarded_pipeline(args.query, llm_latency_s=args.llm_latency)
        print(json.dumps(out, indent=2, default=str))
    else:
        out = await guarded_pipeline("What is RAGAS faithfulness?",
                                     llm_latency_s=args.llm_latency)
        print(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(amain())
