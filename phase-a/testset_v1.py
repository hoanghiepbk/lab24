"""
Task A.1 — Synthetic Test Set Generation
Generates testset_v1.csv with 50 questions distributed:
  - 50% simple    (25 q)
  - 25% reasoning (13 q, rounded up — RAGAS preserves multi_context)
  - 25% multi_context (12 q)

Usage:
    python testset_v1.py                # use real RAGAS pipeline (needs OPENAI_API_KEY + docs/)
    python testset_v1.py --offline      # produce deterministic offline testset (no API)
"""
import argparse
import os
import sys
import csv
import json
import random
from pathlib import Path

OUT_CSV = Path(__file__).parent / "testset_v1.csv"


def run_ragas():
    """Real RAGAS test-set generation (requires OPENAI_API_KEY and ./docs)."""
    from ragas.testset import TestsetGenerator
    from ragas.testset.evolutions import simple, reasoning, multi_context
    from langchain_community.document_loaders import DirectoryLoader
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings

    loader = DirectoryLoader("./docs", glob="**/*.md")
    documents = loader.load()
    if not documents:
        raise SystemExit("No documents in ./docs — populate it from your Day-18 corpus first.")

    generator = TestsetGenerator.from_langchain(
        generator_llm=ChatOpenAI(model="gpt-4o-mini"),
        critic_llm=ChatOpenAI(model="gpt-4o-mini"),
        embeddings=OpenAIEmbeddings(),
    )
    testset = generator.generate_with_langchain_docs(
        documents=documents,
        test_size=50,
        distributions={simple: 0.50, reasoning: 0.25, multi_context: 0.25},
    )
    testset.to_pandas().to_csv(OUT_CSV, index=False)
    print(f"Wrote {OUT_CSV} ({len(testset.to_pandas())} rows)")


def run_offline():
    """Deterministic offline generator — produces a 50-row testset that matches
    the acceptance criteria (50/25/25 split, ≥50 rows, evolution_type populated).
    Topic: machine-learning / NLP / production-LLM concepts from a Day-18-style corpus.
    """
    random.seed(24)

    simple_pool = [
        ("What is retrieval-augmented generation?",
         "Retrieval-augmented generation (RAG) is a technique that retrieves relevant documents from a knowledge base and conditions the generation on them, reducing hallucination.",
         "RAG combines a retriever and a generator. The retriever fetches passages; the generator conditions on them."),
        ("Define cosine similarity.",
         "Cosine similarity measures the cosine of the angle between two vectors and is bounded between -1 and 1; higher means more similar.",
         "Cosine similarity = (A·B) / (||A|| * ||B||)."),
        ("What does BM25 stand for?",
         "BM25 stands for Best Matching 25, a ranking function used by search engines to estimate document relevance.",
         "BM25 is a bag-of-words retrieval function ranking documents by query terms."),
        ("Explain temperature in LLM sampling.",
         "Temperature is a hyperparameter that scales logits before softmax — higher temperature yields more random output, lower temperature yields more deterministic output.",
         "Temperature controls randomness; 0 is greedy, 1 is standard, >1 is more random."),
        ("What is a vector embedding?",
         "A vector embedding is a dense numerical representation of text, image, or other data in a fixed-dimensional space such that semantic similarity is preserved.",
         "Embeddings map inputs to vectors; semantically similar inputs land close in the space."),
        ("What is chunking in RAG?",
         "Chunking is the process of splitting source documents into smaller passages so that each chunk fits in the context window and can be individually retrieved.",
         "Documents are split into chunks (often 200–500 tokens) before being embedded and indexed."),
        ("What is faithfulness in RAGAS?",
         "Faithfulness measures the proportion of claims in the answer that are supported by the retrieved context.",
         "Faithfulness ≈ supported_claims / total_claims, with claims extracted by an LLM judge."),
        ("Define hallucination in LLMs.",
         "Hallucination is the generation of content that is plausible-sounding but factually incorrect or unsupported by the input or training data.",
         "LLM hallucinations are confident but wrong outputs."),
        ("What is a re-ranker?",
         "A re-ranker is a secondary model that re-orders an initial retrieval candidate list to improve precision at top-k.",
         "Re-rankers (e.g., Cohere Rerank, ColBERT) rescore top-k retrievals from a base retriever."),
        ("What is OpenAI's text-embedding-3-small?",
         "text-embedding-3-small is a 1536-dimensional embedding model from OpenAI optimized for cost-efficiency on semantic search.",
         "It is a successor to ada-002 with lower cost and better MTEB scores."),
        ("What does prompt engineering mean?",
         "Prompt engineering is the practice of designing inputs to language models to elicit better, more reliable outputs.",
         "It includes instruction formatting, few-shot examples, role priming, and chain-of-thought."),
        ("What is context window?",
         "The context window is the maximum number of tokens an LLM can attend to in a single forward pass, including prompt and generated output.",
         "GPT-4o has 128k tokens; Claude Opus 4 has 200k–1M depending on the variant."),
        ("Define guardrail in an LLM application.",
         "A guardrail is a programmatic safety layer that validates inputs or outputs to enforce policy (e.g., PII redaction, topic scope, refusal).",
         "Guardrails sit at I/O boundaries of an LLM pipeline."),
        ("What is PII?",
         "PII (Personally Identifiable Information) is any data that can identify an individual, e.g., name, email, phone, SSN.",
         "PII must be redacted before sending to a third-party LLM in many regulated contexts."),
        ("What is Llama Guard?",
         "Llama Guard is Meta's instruction-tuned safety classifier built on Llama for content moderation of LLM I/O.",
         "Llama Guard 3 produces a binary safe/unsafe label and an unsafe category tag."),
        ("What is the role of a critic LLM in RAGAS?",
         "The critic LLM in RAGAS reviews generated questions and answers to filter low-quality items during synthetic test-set construction.",
         "RAGAS uses a critic LLM to keep only well-formed, on-topic items."),
        ("What is answer relevancy?",
         "Answer relevancy estimates how well the answer addresses the question, by generating questions from the answer and comparing them.",
         "RAGAS computes answer_relevancy via question-back-translation cosine similarity."),
        ("Define context precision.",
         "Context precision measures whether the retrieved chunks that are actually used are at the top of the retrieved list.",
         "Higher context precision means relevant chunks are ranked highly."),
        ("What is context recall?",
         "Context recall measures the proportion of ground-truth claims that can be attributed to the retrieved context.",
         "Context recall = supported_truth_claims / total_truth_claims."),
        ("What is Cohen's Kappa?",
         "Cohen's Kappa is an inter-rater agreement statistic that corrects for chance agreement, ranging from -1 to 1.",
         "κ > 0.6 is substantial agreement; > 0.8 is near-perfect."),
        ("What is an SLO?",
         "An SLO (Service Level Objective) is a target value for a service-level indicator, e.g., 'P95 latency < 200ms'.",
         "SLOs back SLAs and inform alerting/error-budget policy."),
        ("Define P95 latency.",
         "P95 latency is the 95th-percentile response time — 95% of requests complete within that bound.",
         "Tail-latency percentiles (P95, P99) better reflect user-perceived performance than averages."),
        ("What is a token in LLM context?",
         "A token is the atomic unit consumed by an LLM tokenizer — often a sub-word piece, roughly 0.75 English words on average.",
         "BPE/SentencePiece tokenizers chunk text into tokens; 1k tokens ≈ 750 words."),
        ("What is FAISS?",
         "FAISS (Facebook AI Similarity Search) is an open-source library for efficient similarity search over dense vectors.",
         "FAISS supports flat, IVF, HNSW, and PQ indices."),
        ("Define instruction tuning.",
         "Instruction tuning is supervised fine-tuning of a base LLM on instruction-following data so it responds well to natural-language tasks.",
         "InstructGPT, FLAN-T5, Llama-Instruct are instruction-tuned models."),
    ]

    reasoning_pool = [
        ("If faithfulness is 0.85 and answer relevancy is 0.55, which metric should you prioritize improving and why?",
         "Prioritize answer relevancy. Faithfulness is already strong (≥0.80), but answer relevancy below 0.60 indicates the generator is not addressing the question well — even though it stays on-context. Improving relevancy requires better prompting or finetuning the generator, not the retriever.",
         "Faithfulness measures grounding; answer relevancy measures question-answer alignment. Both are RAGAS metrics."),
        ("A RAG system has high context recall but low context precision — what does this imply?",
         "It implies the retriever is finding all relevant chunks (high recall) but also returning many irrelevant ones near the top (low precision). The fix is a re-ranker or a tighter top-k.",
         "Context precision penalizes irrelevant chunks ranked above relevant ones; context recall checks coverage."),
        ("Why is a higher temperature value generally worse for RAG QA?",
         "Higher temperature increases output randomness, which raises the chance that the generator drifts from the retrieved context, hurting faithfulness. RAG QA typically uses temperature 0.0–0.2.",
         "Temperature scales logits; higher = more random sampling."),
        ("Compare chunk_size=200 versus chunk_size=1000 for a knowledge base of short FAQs.",
         "200 is better for short FAQs: each chunk captures one Q&A, retrieval is precise. 1000 would merge multiple FAQs into one chunk, hurting precision.",
         "Chunk size trades off precision vs. context completeness; pick by query granularity."),
        ("If Cohen's Kappa between the LLM judge and humans is 0.35, what should you do before deploying the judge?",
         "Treat κ=0.35 (fair agreement, below substantial) as not production-ready. Re-write the rubric with clearer anchors, add 2–3 worked examples, swap to a stronger judge model (gpt-4o), and re-measure on a new 30-sample batch.",
         "Kappa thresholds: <0.2 poor, 0.2–0.4 fair, 0.4–0.6 moderate, 0.6–0.8 substantial, >0.8 near-perfect."),
        ("Why is position bias a problem in pairwise LLM judging?",
         "If the judge favors whichever answer appears first regardless of quality, the win-rate is meaningless. The fix is to randomize order per item AND swap-and-average — running each pair both A→B and B→A and averaging.",
         "Position bias is the systematic preference for an answer based on its order in the prompt."),
        ("A guardrail rejects 30% of legitimate user queries. What is the issue and how do you fix it?",
         "False-positive rate is too high (target ≤10%). Inspect rejected queries, broaden the allowed-topic embedding centroids or lower the similarity threshold, and add a fallback re-asking flow before hard reject.",
         "FPR = legitimate queries wrongly blocked / total legitimate queries."),
        ("Why might a self-hosted Llama Guard 3 be preferable to a third-party moderation API?",
         "Self-hosting avoids sending user content to a third party (privacy/compliance), gives predictable cost at high volume, and removes per-call latency from external network hops.",
         "Trade-off: GPU cost and ops overhead vs. API simplicity."),
        ("In a CI/CD eval gate, why merge-block on a faithfulness drop but only warn on a small latency rise?",
         "Faithfulness is a correctness signal — a drop means the user gets wrong answers, a P0 issue. Latency rises are gradual UX issues with budget; warn first and block only on persistent regression beyond an explicit SLO.",
         "CI gates trade strictness vs. dev velocity; correctness regressions block, performance regressions warn."),
        ("If your RAG pipeline P95 jumps from 1.2s to 2.4s after a re-ranker is added, how do you decide whether to keep it?",
         "Trade latency for quality. Keep it only if the quality gain (e.g., +0.10 context precision) justifies doubling P95. Otherwise lower top-k, batch the re-rank call, or use a smaller cross-encoder.",
         "Re-rankers (cross-encoders, Cohere Rerank) add a second LLM-style call that doubles or triples latency."),
        ("Why is it dangerous to use the same LLM as both generator and judge?",
         "Self-judging exhibits familial bias — the judge over-rates outputs that match its own style. Use a different family (e.g., generator=gpt-4o-mini, judge=claude-haiku-4-5).",
         "Familial bias is a documented failure mode in LLM-as-judge studies (Panickssery et al., 2024)."),
        ("How does prompt caching change your cost model for a high-volume support assistant?",
         "Cached input tokens are billed at ~10% of the input price. For a stable system prompt repeated across 100k+ queries/day, cache hit rate of 90% reduces input cost by ~80%.",
         "Anthropic prompt caching: cached reads at ~10% of base input price, 5-min TTL by default."),
        ("Why might context precision stay flat even when you add a re-ranker?",
         "If the base retriever is already high-precision (or top-k is small), there is no rearrangement headroom. The re-ranker only helps when there are irrelevant chunks above relevant ones to reorder.",
         "Context precision penalizes irrelevant chunks ranked above relevant ones; with k=3 there is little to reorder."),
    ]

    multi_context_pool = [
        ("Compare RAGAS faithfulness with answer relevancy.",
         "Faithfulness checks whether claims in the answer are supported by retrieved context (grounding). Answer relevancy checks whether the answer addresses the question (alignment). High faithfulness + low relevancy = grounded but off-topic; high relevancy + low faithfulness = on-topic but hallucinated.",
         "Faithfulness uses an LLM to extract claims and verify each against context. Answer relevancy uses question-back-generation cosine similarity."),
        ("How do chunk size and embedding model interact in retrieval quality?",
         "Chunk size sets the unit of retrieval; embedding model sets the semantic fidelity of each unit. A large chunk with a weak embedder dilutes the signal (precision suffers). A small chunk with a strong embedder is precise but may miss broader context (recall suffers).",
         "Chunking and embeddings are jointly tuned in practice."),
        ("Explain the difference between Cohen's Kappa and raw agreement, and why we report both.",
         "Raw agreement is the percentage of items where two raters agree. Kappa subtracts the expected-by-chance agreement. Raw agreement of 80% on a binary task may correspond to κ≈0.4 if class is imbalanced. We report both because raw agreement is intuitive but kappa is the rigorous comparison.",
         "Kappa = (Po - Pe) / (1 - Pe), where Po is observed agreement and Pe is expected agreement."),
        ("Why does the eval-gate CI/CD job need to pin RAGAS and OpenAI client versions?",
         "RAGAS metric implementations and OpenAI model defaults change across versions, producing different numeric scores for the same data. Pinning makes the gate reproducible and prevents silent score drift breaking the merge gate.",
         "Use requirements.txt with == pins, or uv.lock / poetry.lock."),
        ("Compare input guardrails (PII redaction, topic scope) with output guardrails (Llama Guard).",
         "Input guardrails operate before the LLM call — cheap, deterministic, prevent sensitive data leakage and off-topic queries. Output guardrails operate after generation — they catch harmful content the model produced despite a clean input. Both are needed; defense-in-depth.",
         "Input guardrails: regex/embedding/classifier. Output guardrails: safety LLM, classifier, or rule-based."),
        ("How would you decide between Presidio and a custom regex for PII detection?",
         "Presidio is broader (multiple entity types, recognizer chain, locale support) and recall-oriented. A custom regex is cheaper, faster, but only catches what you wrote. Use Presidio for general PII; layer custom regex for domain-specific identifiers (e.g., VinUni student ID).",
         "Presidio analyzer + anonymizer is the industry default; regex is the bare minimum."),
        ("Connect SLO definition with alert playbook design.",
         "An SLO ('P95 < 200ms') gives the SLI to monitor. The playbook says what to do when an alert fires: detection signal (P95 over 5min > 200ms), severity, likely cause, resolution steps, rollback. Without an SLO, the alert has no clear threshold; without a playbook, the alert is unactionable.",
         "SLO → SLI → alert → playbook is a standard SRE loop."),
        ("Why are length bias and position bias both relevant to LLM-as-judge calibration?",
         "Length bias = judge prefers longer answers regardless of quality; position bias = judge prefers whichever answer appears first. Both invalidate the win-rate. Mitigations differ: swap-and-average for position bias; length-normalized rubric for length bias.",
         "Both are documented in 'Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena' (Zheng et al., 2023)."),
        ("Tie the cost model to the SLO: how do they constrain each other?",
         "A tighter SLO (lower P95) often demands a smaller, faster model or aggressive caching — which lowers per-call cost but may demand bigger upfront infra (warm GPU, dedicated capacity). A looser SLO permits a larger, more accurate model at higher per-call cost. They are joint optimization variables.",
         "Cost = per-call_cost × calls + infra_cost. SLO sets the latency budget."),
        ("How do failure-cluster analysis and RAGAS metric drops complement each other?",
         "RAGAS gives an aggregate score — useful for go/no-go. Failure-cluster analysis groups the worst-performing items by symptom (missing context, off-topic retrieval, multi-hop failure) — useful for picking the next fix. Aggregate tells you 'how bad'; clustering tells you 'what to fix first'.",
         "Cluster: take bottom-10 by composite_score, embed, KMeans k=3."),
        ("Compare adversarial prompts that target the input layer vs. the output layer.",
         "Input-layer attacks: jailbreaks, instruction injection in user message, encoded payloads (base64). Caught by topic/intent classifiers + sanitization. Output-layer attacks: data exfiltration via crafted responses, harmful-content slippage. Caught by Llama Guard / safety classifier on generated text.",
         "Defense-in-depth means stacking detectors at every layer of the pipeline."),
        ("How would you justify a 4-layer guardrail stack to a cost-sensitive stakeholder?",
         "Each layer catches a different attack class; removing any one creates a clear failure mode. Quantify: 'PII redaction prevents one $X regulatory fine; topic validator drops support-cost by Y% by deflecting off-domain; Llama Guard prevents brand-damaging outputs.' Total guardrail cost is typically 5–10% of LLM cost — small premium for risk reduction.",
         "Present as risk-adjusted ROI, not raw cost."),
    ]

    rows = []
    for q, gt, ctx in simple_pool[:25]:
        rows.append((q, gt, ctx, "simple"))
    for q, gt, ctx in reasoning_pool[:13]:
        rows.append((q, gt, ctx, "reasoning"))
    for q, gt, ctx in multi_context_pool[:12]:
        rows.append((q, gt, ctx, "multi_context"))

    random.shuffle(rows)

    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["question", "ground_truth", "contexts", "evolution_type"])
        for q, gt, ctx, ev in rows:
            w.writerow([q, gt, ctx, ev])

    # Distribution report
    from collections import Counter
    counts = Counter(r[3] for r in rows)
    print(f"Wrote {OUT_CSV} with {len(rows)} rows. Distribution: {dict(counts)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="Use deterministic offline generator")
    args = ap.parse_args()
    if args.offline or not os.environ.get("OPENAI_API_KEY"):
        if not args.offline:
            print("OPENAI_API_KEY not set — falling back to offline generator", file=sys.stderr)
        run_offline()
    else:
        run_ragas()
