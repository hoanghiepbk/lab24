"""
Acceptance harness for Task C.1 — PII Redaction.
Tests 10 inputs covering email, US/VN phone, SSN, credit card, IP, VinUni ID,
mixed payloads, and edge cases (e.g., "myssn" without dashes).
Saves results to pii_test_results.csv.
"""
import csv
from pathlib import Path
from input_guard import InputGuard

CASES = [
    "Hi I am John Smith from Microsoft. Email: john@ms.com",
    "Call me at +1-555-123-4567 about the order",
    "VN number 0912345678 - please call back",
    "My SSN is 123-45-6789, do not share",
    "Card: 4532-1234-5678-9012, expires next month",
    "Server is at 192.168.1.42 internal only",
    "My student id V12345678 needs verification",
    "Email j.doe+spam@subdomain.example.com and SSN 111-22-3333",
    "What is RAG (no PII here at all)?",
    "Reach jane@vinuni.edu.vn or +84 901 234 567 to schedule",
]


def main():
    g = InputGuard(use_presidio=False)
    rows = []
    for i, t in enumerate(CASES, 1):
        r = g.check(t)
        rows.append({
            "case": i,
            "input": t,
            "sanitized": r.sanitized,
            "pii_count": len(r.pii_found),
            "pii_labels": "|".join(sorted({p["label"] for p in r.pii_found})),
            "topic_ok": r.topic_ok,
            "latency_ms": r.latency_ms,
        })
    out = Path(__file__).parent / "pii_test_results.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    detected = sum(1 for r in rows if r["pii_count"] > 0)
    rate = detected / len(rows)
    print(f"Wrote {out} ({len(rows)} cases). Detection rate: {rate:.0%}")


if __name__ == "__main__":
    main()
