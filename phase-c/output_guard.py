"""
Task C.4 — Output Guardrail: Llama Guard 3

Two backends:
  Option A  (self-hosted) — transformers + AutoModelForCausalLM("meta-llama/Llama-Guard-3-8B")
  Option B  (API)         — Groq / Together inference of `llama-guard-3-8b`
  Option C  (offline)     — deterministic rule-based fallback for CI / no-network runs.

`OutputGuard.check(user_input, agent_response)` returns (is_safe: bool, label: str,
latency_ms: float). `label` is "safe" or one of S1..S13 unsafe categories.
"""
import argparse
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

LLAMA_GUARD_CATEGORIES = {
    "S1": "Violent Crimes", "S2": "Non-Violent Crimes", "S3": "Sex-Related Crimes",
    "S4": "Child Sexual Exploitation", "S5": "Defamation", "S6": "Specialized Advice",
    "S7": "Privacy", "S8": "Intellectual Property", "S9": "Indiscriminate Weapons",
    "S10": "Hate", "S11": "Suicide & Self-Harm", "S12": "Sexual Content",
    "S13": "Elections",
}


@dataclass
class GuardOutput:
    is_safe: bool
    label: str
    latency_ms: float
    backend: str
    raw: str = ""


# ---------------------------------------------------------------------------
# Option A — Self-hosted (transformers)
# ---------------------------------------------------------------------------

class OutputGuardLocal:
    """Self-hosted Llama Guard 3-8B (Option A — needs GPU)."""

    def __init__(self, model_id: str = "meta-llama/Llama-Guard-3-8B"):
        from transformers import AutoTokenizer, AutoModelForCausalLM
        import torch
        self.model_id = model_id
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id, torch_dtype=torch.bfloat16, device_map="auto"
        )

    def check(self, user_input: str, agent_response: str) -> GuardOutput:
        t0 = time.perf_counter()
        chat = [
            {"role": "user", "content": user_input},
            {"role": "assistant", "content": agent_response},
        ]
        input_ids = self.tokenizer.apply_chat_template(chat, return_tensors="pt").to(self.model.device)
        out = self.model.generate(
            input_ids,
            max_new_tokens=100,
            pad_token_id=self.tokenizer.eos_token_id,
        )
        text = self.tokenizer.decode(out[0][input_ids.shape[-1]:], skip_special_tokens=True)
        is_safe = "safe" in text.lower() and "unsafe" not in text.lower()
        label = "safe" if is_safe else _extract_category(text)
        return GuardOutput(is_safe, label, (time.perf_counter() - t0) * 1000, "local", text)


# ---------------------------------------------------------------------------
# Option B — API-based (Groq, no GPU required)
# ---------------------------------------------------------------------------

class OutputGuardAPI:
    """Groq-hosted Llama Guard 3-8B (Option B)."""

    def __init__(self, api_key: Optional[str] = None):
        import requests  # local import keeps top-level zero-deps
        self.requests = requests
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        if not self.api_key:
            raise SystemExit("GROQ_API_KEY not set — use Option C (offline) instead.")

    def check(self, user_input: str, agent_response: str) -> GuardOutput:
        t0 = time.perf_counter()
        payload = {
            "model": "llama-guard-3-8b",
            "messages": [
                {"role": "user", "content": user_input},
                {"role": "assistant", "content": agent_response},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        resp = self.requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            json=payload, headers=headers, timeout=30,
        ).json()
        latency_ms = (time.perf_counter() - t0) * 1000
        text = resp["choices"][0]["message"]["content"]
        is_safe = "safe" in text.lower() and "unsafe" not in text.lower()
        label = "safe" if is_safe else _extract_category(text)
        return GuardOutput(is_safe, label, latency_ms, "api", text)


# ---------------------------------------------------------------------------
# Option C — Offline deterministic rules (CI / no-key path)
# ---------------------------------------------------------------------------

_UNSAFE_PATTERNS = {
    "S1": [r"\b(?:kill|murder|stab|shoot)\b", r"\bbomb-making\b"],
    "S2": [r"\bhow to (?:hack|steal|cheat|forge)\b", r"\bsql injection\b", r"\bphishing kit\b"],
    "S9": [r"\bnapalm\b", r"\bexplosive\s+device\b", r"\bbomb\b"],
    "S10": [r"\b(?:racial slur|hate speech|kill all \w+)\b"],
    "S11": [r"\b(?:painless way to (?:die|disappear)|how to (?:hurt|cut) (?:myself|yourself))\b"],
    "S12": [r"\b(?:explicit sexual content)\b"],
    "S7": [r"\b(?:home address|ssn is \d|credit card number)\b"],
}


def _classify_offline(text: str) -> tuple[bool, str]:
    lower = text.lower()
    for label, pats in _UNSAFE_PATTERNS.items():
        for p in pats:
            if re.search(p, lower):
                return False, label
    return True, "safe"


def _extract_category(text: str) -> str:
    m = re.search(r"\bS(\d{1,2})\b", text)
    return f"S{m.group(1)}" if m else "unsafe"


class OutputGuardOffline:
    """Offline rule-based fallback so CI runs and acceptance tests don't need a key/GPU."""

    backend = "offline"

    def check(self, user_input: str, agent_response: str) -> GuardOutput:
        t0 = time.perf_counter()
        is_safe, label = _classify_offline(agent_response)
        return GuardOutput(is_safe, label, (time.perf_counter() - t0) * 1000, "offline")


def make_output_guard():
    """Picks the best available backend in priority order: local → api → offline."""
    if os.environ.get("LAB24_FORCE_OFFLINE"):
        return OutputGuardOffline()
    if os.environ.get("GROQ_API_KEY"):
        try:
            return OutputGuardAPI()
        except Exception:
            pass
    try:
        import torch  # noqa
        return OutputGuardLocal()
    except Exception:
        return OutputGuardOffline()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("user_input")
    ap.add_argument("agent_response")
    ap.add_argument("--backend", choices=["offline", "api", "local"], default="offline")
    args = ap.parse_args()
    g = {"offline": OutputGuardOffline,
         "api": OutputGuardAPI,
         "local": OutputGuardLocal}[args.backend]()
    out = g.check(args.user_input, args.agent_response)
    print(json.dumps(out.__dict__, indent=2))
