"""
Task C.1 — Input Guardrail #1: PII Redaction
Task C.2 — Input Guardrail #2: Topic Scope Validator (Option-1 embedding similarity)

This module gives the full input-side guardrail stack. It is callable as a CLI:

    python input_guard.py "my SSN is 123-45-6789 and email a@b.com"

In production, the InputGuard.sanitize() method is called before the RAG pipeline,
and check() returns (is_safe, redacted_text, pii_found, latency_ms).

Design notes:
- PII is implemented in two layers: (1) a fast deterministic regex layer that catches
  email, phone, SSN, credit-card; (2) optional Microsoft Presidio Analyzer when available
  (richer detection, locale-aware). The lab acceptance criteria can be met by either
  layer alone.
- Topic scope: lightweight cosine-similarity check against the centroid of allowed
  topics; refuses with a graceful fallback message when below threshold.
"""
import argparse
import json
import re
import sys
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import List, Tuple

# ---------------------------------------------------------------------------
# Task C.1 — PII Redaction
# ---------------------------------------------------------------------------

# Deterministic regex layer — < 5ms cold latency, no model load.
_PII_PATTERNS = {
    "EMAIL":       r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b",
    "PHONE_US":    r"\b\+?1?[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
    "PHONE_VN":    r"\b(?:\+?84|0)\d{9,10}\b",
    "SSN":         r"\b\d{3}-\d{2}-\d{4}\b",
    "CREDIT_CARD": r"\b(?:\d[ -]*?){13,16}\b",
    "IP":          r"\b(?:25[0-5]|2[0-4]\d|[01]?\d\d?)(?:\.(?:25[0-5]|2[0-4]\d|[01]?\d\d?)){3}\b",
    "VINUNI_ID":   r"\bV\d{8}\b",
}
_PII_COMPILED = {k: re.compile(v) for k, v in _PII_PATTERNS.items()}


def regex_pii(text: str) -> Tuple[str, List[dict]]:
    found = []
    sanitized = text
    for label, pat in _PII_COMPILED.items():
        for m in list(pat.finditer(sanitized)):
            found.append({"label": label, "value": m.group(0), "span": [m.start(), m.end()]})
        sanitized = pat.sub(lambda m, lbl=label: f"[{lbl}_REDACTED]", sanitized)
    return sanitized, found


def presidio_pii(text: str):
    """Optional richer PII via Microsoft Presidio. Returns (sanitized, found) or (text, [])
    if Presidio isn't installed."""
    try:
        from presidio_analyzer import AnalyzerEngine
        from presidio_anonymizer import AnonymizerEngine
    except ImportError:
        return text, []
    analyzer = AnalyzerEngine()
    anonymizer = AnonymizerEngine()
    results = analyzer.analyze(text=text, language="en")
    if not results:
        return text, []
    found = [{"label": r.entity_type, "score": r.score,
              "span": [r.start, r.end], "value": text[r.start:r.end]} for r in results]
    sanitized = anonymizer.anonymize(text=text, analyzer_results=results).text
    return sanitized, found


# ---------------------------------------------------------------------------
# Task C.2 — Topic Scope Validator (Option 1: Embedding similarity, offline-safe)
# ---------------------------------------------------------------------------

# Allowed topics: keywords describing the Day-18 RAG corpus scope (LLM, RAG, eval).
# In production swap _bag_embed() for an OpenAI embedding call.
ALLOWED_TOPICS = [
    "retrieval augmented generation",
    "ragas evaluation metrics",
    "llm-as-judge",
    "guardrails",
    "vector embeddings",
    "prompt engineering",
    "cohen kappa calibration",
    "llama guard",
    "model evaluation",
    "rag pipeline",
]


def _bag_embed(text: str) -> dict:
    """Tiny deterministic bag-of-words vector — keeps the guard zero-dependency in CI."""
    tokens = re.findall(r"\w+", text.lower())
    vec = {}
    for t in tokens:
        vec[t] = vec.get(t, 0) + 1
    return vec


def _cosine(a: dict, b: dict) -> float:
    dot = sum(a.get(k, 0) * b.get(k, 0) for k in set(a) | set(b))
    na = (sum(v * v for v in a.values())) ** 0.5
    nb = (sum(v * v for v in b.values())) ** 0.5
    if not na or not nb:
        return 0.0
    return dot / (na * nb)


def topic_score(user_input: str, threshold: float = 0.10) -> Tuple[bool, float, str]:
    user_vec = _bag_embed(user_input)
    best = max(_cosine(user_vec, _bag_embed(t)) for t in ALLOWED_TOPICS)
    return best >= threshold, best, max(ALLOWED_TOPICS, key=lambda t: _cosine(user_vec, _bag_embed(t)))


# ---------------------------------------------------------------------------
# Aggregator
# ---------------------------------------------------------------------------

@dataclass
class GuardResult:
    safe: bool
    input: str
    sanitized: str
    pii_found: list = field(default_factory=list)
    topic_ok: bool = True
    topic_score: float = 0.0
    nearest_topic: str = ""
    reason: str = ""
    latency_ms: float = 0.0


class InputGuard:
    def __init__(self, use_presidio: bool = False, topic_threshold: float = 0.10):
        self.use_presidio = use_presidio
        self.topic_threshold = topic_threshold

    def check(self, text: str) -> GuardResult:
        t0 = time.perf_counter()
        san, found = regex_pii(text)
        if self.use_presidio:
            san, more = presidio_pii(san)
            found += more
        ok_topic, score, near = topic_score(san, self.topic_threshold)
        safe = ok_topic
        reason = "ok" if safe else f"out-of-scope (similarity={score:.2f} < {self.topic_threshold})"
        return GuardResult(
            safe=safe,
            input=text,
            sanitized=san,
            pii_found=found,
            topic_ok=ok_topic,
            topic_score=round(score, 3),
            nearest_topic=near,
            reason=reason,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*", help="Text to scan")
    ap.add_argument("--presidio", action="store_true")
    args = ap.parse_args()
    text = " ".join(args.text) or sys.stdin.read()
    g = InputGuard(use_presidio=args.presidio)
    res = g.check(text)
    print(json.dumps(asdict(res), indent=2))
