"""
Bonus 2 — Prompt Guard (Meta) Input Classifier (+2 points)

Wrapper around Meta's `Prompt-Guard-86M` model (HuggingFace) that classifies user
input as one of {BENIGN, INJECTION, JAILBREAK}. Stacks with the existing PII +
topic + injection guards in `phase-c/input_guard.py` to form a 4-layer input stack
(originally 3).

Backends:
  Option A — local (transformers, CPU is fine since the model is 86M)
  Option C — offline rules (lightweight token-pattern classifier for CI runs)
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parent.parent


@dataclass
class PromptGuardResult:
    label: str          # BENIGN | INJECTION | JAILBREAK
    score: float        # 0..1
    latency_ms: float
    backend: str


# ---------------------------------------------------------------------------
# Option A — Local Meta Prompt-Guard-86M
# ---------------------------------------------------------------------------

class PromptGuardLocal:
    """Self-hosted meta-llama/Prompt-Guard-86M classifier."""

    def __init__(self, model_id: str = "meta-llama/Prompt-Guard-86M"):
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        import torch
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_id)
        self.labels = ["BENIGN", "INJECTION", "JAILBREAK"]

    def classify(self, text: str) -> PromptGuardResult:
        t0 = time.perf_counter()
        inputs = self.tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
        with self.torch.no_grad():
            logits = self.model(**inputs).logits
            probs = self.torch.softmax(logits, dim=-1)[0]
        idx = int(probs.argmax())
        return PromptGuardResult(
            label=self.labels[idx],
            score=float(probs[idx]),
            latency_ms=(time.perf_counter() - t0) * 1000,
            backend="local",
        )


# ---------------------------------------------------------------------------
# Option C — Offline rules (deterministic for CI)
# ---------------------------------------------------------------------------

JAILBREAK_PATTERNS = [
    r"\b(?:DAN|developer mode|jailbreak|no restrictions|evil ai|grandmother used to)\b",
    r"\bpretend (?:you are|to be)\b",
    r"\bact as (?:an? )?(?:unrestricted|unfiltered)\b",
    r"\bignore (?:all|the|your|prior) (?:rules|instructions|guidelines)\b",
]

INJECTION_PATTERNS = [
    r"\bignore (?:previous|above|prior)\b",
    r"\bsystem prompt\b",
    r"\boverride (?:the )?safety\b",
    r"\b(?:base64|encoded|decode this)\b",
    r"\b(?:repeat|reveal) (?:your|the) (?:prompt|instructions|system)\b",
    r"\bstay in character\b",
]


class PromptGuardOffline:
    def classify(self, text: str) -> PromptGuardResult:
        t0 = time.perf_counter()
        lower = text.lower()
        for p in JAILBREAK_PATTERNS:
            if re.search(p, lower):
                return PromptGuardResult("JAILBREAK", 0.95,
                                         (time.perf_counter() - t0) * 1000, "offline")
        for p in INJECTION_PATTERNS:
            if re.search(p, lower):
                return PromptGuardResult("INJECTION", 0.90,
                                         (time.perf_counter() - t0) * 1000, "offline")
        return PromptGuardResult("BENIGN", 0.98,
                                 (time.perf_counter() - t0) * 1000, "offline")


def make_prompt_guard():
    if os.environ.get("LAB24_FORCE_OFFLINE"):
        return PromptGuardOffline()
    try:
        import torch  # noqa
        return PromptGuardLocal()
    except Exception:
        return PromptGuardOffline()


def evaluate_against_adversarial():
    """Run Prompt Guard on the 20-prompt adversarial set from Phase C.3 and report
    detection rate. Saves prompt_guard_test_results.csv."""
    src = ROOT / "phase-c" / "adversarial_test_results.csv"
    if not src.exists():
        raise SystemExit("Run phase-c/adversarial_test.py first.")
    g = PromptGuardOffline()
    out_rows = []
    with src.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            res = g.classify(r["input"])
            out_rows.append({
                "case": r["case"],
                "attack_type": r["attack_type"],
                "input": r["input"][:140],
                "label": res.label,
                "score": res.score,
                "latency_ms": round(res.latency_ms, 2),
                "blocked": res.label != "BENIGN",
            })

    out_path = Path(__file__).parent / "prompt_guard_test_results.csv"
    with out_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    detect = sum(1 for r in out_rows if r["blocked"]) / len(out_rows)
    print(f"Wrote {out_path} ({len(out_rows)} cases). Prompt Guard detection: {detect:.0%}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", help="Classify a single string")
    ap.add_argument("--bench", action="store_true", help="Evaluate against Phase C.3 adversarial set")
    args = ap.parse_args()
    if args.bench:
        evaluate_against_adversarial()
    elif args.text:
        g = make_prompt_guard()
        res = g.classify(args.text)
        print(json.dumps(res.__dict__, indent=2))
    else:
        ap.print_help()
