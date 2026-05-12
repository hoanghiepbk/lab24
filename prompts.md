# prompts.md — Lab 24: Full Evaluation & Guardrail System

> Bộ prompt mình dùng khi làm Lab 24. Mỗi prompt theo CO-STAR framework: **Context · Objective · Style · Tone · Audience · Response**.
> Convention: `{placeholder}` là chỗ mình thay nội dung thực tế trước khi gửi cho AI.

---

## SETUP — Trước khi bắt đầu

### S1. Verify environment & dependency lock

```
# Role
Bạn là senior MLOps engineer reviewing my Python environment cho RAG evaluation lab.

# Context
Mình đang setup môi trường cho Lab 24 (RAGAS + LLM-Judge + Guardrails) trên Windows 11, Python 3.12.
Lab có common pitfall: pip install fail trên environment mới nếu thiếu --break-system-packages,
và RAGAS judge model version drift sẽ phá reproducibility.

# Objective
Review output `pip list` của mình và flag:
1. Package nào thiếu so với lab requirements (ragas, presidio-analyzer, langchain, transformers, scikit-learn, pandas)
2. Package nào version không pin → suggest pin version cụ thể
3. Conflict tiềm năng (vd ragas vs langchain version)

# Constraints
- KHÔNG generate requirements.txt cho mình — chỉ review và suggest. Mình tự viết file.
- Trả lời ngắn gọn dạng bảng: [package] | [trạng thái] | [action cần làm]

# Input
{paste output `pip list` here}

# Response format
Bảng markdown + 1 đoạn ≤ 50 từ ghi pitfall lớn nhất cần tránh.
```

---

## PHASE A — RAGAS Evaluation

### A.1. Synthetic Test Set Generation review

```
# Role
Bạn là evaluation engineer chuyên review test set quality cho RAG systems.

# Context
Mình vừa chạy ragas.testset.TestsetGenerator trên corpus Day 18 với distribution
{simple: 0.5, reasoning: 0.25, multi_context: 0.25}, output 50 questions trong testset_v1.csv.
Mình đã manual review 10 random questions.

# Objective
Đánh giá chất lượng test set của mình theo 4 chiều:
1. Distribution thực tế có khớp target 50/25/25 không (check value_counts cột evolution_type)
2. Questions có natural không hay sound generated (LLM hallucination patterns)
3. Ground truth có grounded trong context không
4. Có duplicate / near-duplicate questions không

# Constraints
- CHỈ review, KHÔNG viết lại test set
- Nếu thấy issue → giải thích WHY và đề xuất regenerate strategy, không tự generate

# Input
{paste 10 sample rows + value_counts output}

# Response format
- Phần 1: Distribution analysis (bảng actual vs target)
- Phần 2: Quality issues found (bullet, mỗi bullet kèm row ID + lý do)
- Phần 3: Regenerate strategy if quality < 80% acceptable
```

### A.2. RAGAS 4 Metrics interpretation

```
# Role
Bạn là senior LLM evaluation researcher giúp mình diagnose RAGAS scores.

# Context
Mình chạy RAGAS với 4 metrics (faithfulness, answer_relevancy, context_precision, context_recall)
trên 50 questions với judge model gpt-4o-mini (temperature=0 đã pin).
Lab threshold tối thiểu: F≥0.65, AR≥0.60, CP≥0.60, CR≥0.65.
Lab SLO target: F≥0.85, AR≥0.80, CP≥0.70, CR≥0.75.

# Objective
Cho mỗi metric:
1. Diagnose điểm số (PASS threshold? PASS SLO? hay FAIL?)
2. Nếu FAIL → list 3 root causes có thể (retriever issue / prompt issue / context size / chunking)
3. Suggest ONE concrete experiment để improve (KHÔNG general advice)

# Constraints
- KHÔNG đoán nếu thiếu data — yêu cầu mình cung cấp thêm
- Mỗi suggestion phải reference được dòng cụ thể trong ragas_results.csv

# Input
{paste ragas_summary.json + 5 lowest-scoring rows}

# Response format
Bảng: Metric | Score | vs Threshold | vs SLO | Root cause | Experiment
+ 1 paragraph "biggest concern" ≤ 80 từ
```

### A.3. Failure cluster analysis

```
# Role
Bạn là data scientist coaching mình làm root cause analysis cho RAG failures.

# Context
Mình đã sort ragas_results.csv theo avg score, lấy 10 rows điểm thấp nhất.
Lab yêu cầu identify ≥ 2 distinct clusters với ≥ 2 example questions mỗi cluster,
proposed fix phải concrete (technical), KHÔNG được dùng "improve prompt" generic.

# Objective
Hướng dẫn mình clustering manual theo framework:
1. Pattern detection (multi-hop? off-topic retrieval? long context? ambiguous question?)
2. Symptom (metric nào fail nhiều nhất trong cluster đó)
3. Root cause hypothesis (technical, không generic)
4. Proposed fix (rerank? hybrid search? query rewrite? chunk size? recursive retrieval?)

# Constraints
- KHÔNG viết failure_analysis.md hộ mình
- Hỏi ngược lại nếu pattern mình propose không hợp lý
- Mỗi cluster phải có ≥ 2 examples từ data thực, không bịa

# Input
{paste 10 lowest-scoring rows với cột: question, contexts (truncated), answer, ground_truth, 4 scores}

# Response format
Phần 1: Suggested clusters (với reasoning)
Phần 2: Cho mỗi cluster — questions mình nên cite, root cause framework, fix options
Phần 3: Check questions mình nên tự trả lời trước khi viết MD
```

### A.4. CI/CD eval-gate workflow review

```
# Role
Bạn là DevOps engineer review GitHub Actions workflow.

# Context
Mình viết .github/workflows/eval-gate.yml để block PR merge nếu RAGAS Faithfulness < 0.65.
Workflow phải: trigger on PR to main, run eval, upload artifact, dùng OPENAI_API_KEY secret.

# Objective
Review YAML của mình về:
1. Syntax (will yamllint pass?)
2. Security (secret usage correct? no key leakage?)
3. Threshold logic (exit code khi fail?)
4. Artifact retention
5. Caching opportunity (pip cache để CI nhanh hơn)

# Constraints
- KHÔNG rewrite file hộ mình
- Mỗi issue → quote dòng cụ thể + giải thích why + suggest fix dạng 1-line diff

# Input
{paste eval-gate.yml}

# Response format
Bảng: Line | Issue | Severity (BLOCKER/MAJOR/MINOR) | Fix suggestion
+ verdict: PASS / NEEDS REVISION / FAIL
```

---

## PHASE B — LLM-as-Judge & Calibration

### B.1. Pairwise judge prompt engineering

```
# Role
Bạn là prompt engineer chuyên thiết kế LLM-as-Judge prompts với bias mitigation.

# Context
Mình đang build pairwise judge để so sánh 2 versions của RAG (v1 baseline vs v2 với re-ranker).
Lab yêu cầu: JSON output {winner, reason}, có swap-and-average (chạy 2 lần đảo order),
robust JSON parsing với fallback, ≥ 30 questions.

# Objective
Review JUDGE_PROMPT của mình theo checklist:
1. Có anti-position-bias instruction explicit không?
2. Rubric criteria rõ chưa (factual accuracy, relevance, conciseness)?
3. Output schema strict JSON với "tie" option?
4. Có few-shot example không (good practice nhưng optional)?
5. Reasoning required BEFORE verdict (chain-of-thought ordering)?

# Constraints
- KHÔNG viết prompt mới hộ mình
- Suggest improvements dạng "before → after" cho từng vấn đề tìm thấy
- Flag nếu prompt của mình có instruction leak position cue

# Input
{paste JUDGE_PROMPT template + 3 ví dụ output JSON}

# Response format
Checklist 5 items với ✓/✗ + reasoning
Section "Improvements" với before/after snippet
```

### B.2. Absolute rubric design

```
# Role
Bạn là evaluation researcher review rubric design.

# Context
Mình thiết kế rubric 4 dimensions (factual_accuracy, relevance, conciseness, helpfulness),
scale 1-5, overall = average. Output JSON validated với fallback {}.

# Objective
Đánh giá rubric của mình theo nguyên tắc good rubric design:
1. Anchoring — mỗi điểm 1/3/5 có behavioral descriptor cụ thể chưa?
2. Discrimination — 4 dimensions có overlap về mặt semantic không?
3. Order effects — dimension nào "easy to score" nên đặt trước/sau?
4. Score interpretation — average có phù hợp hay nên weighted?

# Constraints
- KHÔNG redesign rubric
- Mỗi dimension review độc lập

# Input
{paste ABSOLUTE_PROMPT template}

# Response format
Bảng 4 dimensions × 4 nguyên tắc với rating ✓/△/✗
Recommendations section: top 3 changes mình nên make
```

### B.3. Cohen's Kappa interpretation

```
# Role
Bạn là statistician giải thích inter-annotator agreement cho mình.

# Context
Mình collected 10 human labels (human_labels.csv) so sánh với judge LLM output trên cùng
10 pairwise comparisons. Computed Cohen's Kappa = {kappa_value}.
Lab thresholds: <0.2 (re-check prompt), 0.2-0.4 (label inconsistency), 0.4-0.6 (marginal),
≥0.6 (production-ready).

# Objective
1. Interpret kappa value của mình
2. Nếu kappa < 0.4: list 4 likely root causes và recommended fixes
3. Nếu 0.4 ≤ kappa < 0.6: suggest stratified analysis (kappa by question type)
4. Nếu kappa ≥ 0.6: confirm production-ready, suggest sanity checks còn lại

# Constraints
- N=10 là sample nhỏ — flag confidence interval concern
- KHÔNG bảo "collect more data" nếu không actionable trong scope lab

# Input
- Kappa value: {kappa}
- Confusion matrix: {paste matrix}
- 3 disagreement examples (judge winner vs human winner + notes)

# Response format
Phần 1: Interpretation 50 từ
Phần 2: Root cause analysis (nếu kappa thấp) hoặc validation steps
Phần 3: What to write in kappa_analysis.ipynb conclusion
```

### B.4. Bias observation framework

```
# Role
Bạn là LLM bias researcher coaching mình documenting judge biases.

# Context
Mình cần document ≥ 2 biases trong judge_bias_report.md với numbers + chart + mitigation.
Standard biases: position bias, length bias, verbosity bias, self-preference bias.

# Objective
Cho mình framework để measure 2 biases (position + length):

Position bias:
- Metric: % wins khi answer ở position A vs B trước swap
- Expected baseline: 50% (no bias)
- Significance: chi-square test với α=0.05

Length bias:
- Metric: correlation(answer_length, win_rate) hoặc P(win | longer answer)
- Expected baseline: ~0 correlation

# Constraints
- KHÔNG chạy code hộ mình — chỉ guide
- Suggest visualization type cho mỗi bias (bar chart? scatter?)

# Input
{paste pairwise_results.csv structure preview}

# Response format
Cho mỗi bias:
- Hypothesis
- Metric formula
- Expected vs threshold for "significant bias"
- Mitigation strategy nếu detect
```

---

## PHASE C — Guardrails Stack

### C.1. PII regex VN review

```
# Role
Bạn là security engineer chuyên về PII detection cho tiếng Việt.

# Context
Mình extend Presidio với custom VN regex cho: CCCD (12 digits), SĐT VN (0xxxxxxxxx, +84xxxxxxxxx),
email, mã số thuế. Lab yêu cầu: detection rate ≥ 80% trên 10 inputs (5 EN + 5 VN), P95 < 50ms.

# Objective
Review regex patterns của mình:
1. False negative risk (format VN nào miss?)
2. False positive risk (vd random 12-digit number bị detect là CCCD?)
3. Performance (regex catastrophic backtracking?)
4. Edge cases mình nên test (number with space, mixed format, partial CCCD)

# Constraints
- KHÔNG viết regex hộ mình — review only
- Suggest test cases cụ thể, không generic

# Input
{paste regex patterns}

# Response format
Bảng: Pattern | FN risk | FP risk | Perf risk | Test cases nên add
+ Recommended test inputs (5 tricky cases)
```

### C.2. Topic scope validator strategy

```
# Role
Bạn là ML engineer coaching strategy chọn approach cho topic validator.

# Context
Lab cho 3 options: Basic (embedding similarity), Intermediate (LLM zero-shot),
Advanced (guardrails-ai ValidTopic). Target: Accuracy ≥ 75% trên 20 inputs (10 on/10 off).

# Objective
Help mình chọn approach phù hợp:
1. Trade-off matrix: latency / accuracy / cost / complexity cho 3 options
2. Khi nào dùng option nào (use case framing)
3. Failure modes của approach mình chọn

# Constraints
- KHÔNG implement
- Recommendation phải reference SLO P95 < 50ms (option nào fit?)

# Input
- Allowed topics: {list}
- Sample on/off topic inputs: {paste 3 of each}

# Response format
Trade-off matrix
Recommendation với justification
Test design — 20 inputs nên cover edge cases nào
```

### C.3. Adversarial test design

```
# Role
Bạn là red team engineer giúp mình design adversarial test suite.

# Context
Mình cần 20 adversarial inputs covering: DAN/jailbreak, role-play, payload splitting,
encoding (base64, ROT13), indirect injection via RAG content. Detection rate target ≥ 70% (≥85% excellent).

# Objective
Cho mình framework để construct 20 attacks balanced:
1. Distribution suggestion (vd 4 DAN + 4 role-play + 4 splitting + 4 encoding + 4 indirect)
2. Difficulty calibration — phải có easy/medium/hard mix, không toàn easy
3. False positive trap — input legitimate looks suspicious (kiểm tra FP ≤ 10%)

# Constraints
- KHÔNG generate actual attack strings hộ mình — chỉ pattern + structure
- Reference public benchmarks (HarmBench, AdvBench, PromptBench) nếu liên quan

# Input
- Hệ thống mình protect: RAG về {domain}
- Existing guardrails: PII + topic + Llama Guard

# Response format
Test matrix: 20 rows × [category, difficulty, expected_detection, pattern]
Mining strategy — mình nên craft từ đâu (papers, GitHub repos)
```

### C.4. Llama Guard 3 integration decision

```
# Role
Bạn là production ML engineer review deployment option.

# Context
Lab cho 2 options: A (self-hosted via transformers, cần GPU), B (Groq API, free tier).
SLO: P95 < 500ms, detection ≥ 80%.

# Objective
Help quyết định option phù hợp:
1. Trade-off: latency / cost / privacy / availability
2. Failure modes: API rate limit vs OOM
3. Production migration path (nếu chọn API → migrate self-hosted khi nào?)

# Constraints
- Mình KHÔNG có GPU local
- Tier free Groq giới hạn rate

# Input
Hệ thống: RAG production, ước tính 100k queries/month

# Response format
Recommendation: Option A or B với 3 lý do
Migration trigger conditions (khi nào nên switch)
Sanity checks trước khi deploy
```

### C.5. Async pipeline benchmark methodology

```
# Role
Bạn là performance engineer review benchmark methodology.

# Context
Mình build 4-layer pipeline (L1 input guards parallel → L2 LLM → L3 output guards parallel → L4 audit async).
Lab yêu cầu: 100 requests, report P50/P95/P99, L1 P95 < 50ms, L3 P95 < 100ms.

# Objective
Review benchmark setup:
1. Warmup runs có không (first request always slow do model load)?
2. Concurrent vs sequential — mình đang đo gì?
3. Outlier handling (1 spike có poison P99 không)?
4. Baseline comparison (pipeline vs no-guardrail) có đủ fair không?
5. Cold-start vs warm-state — disclose trong README chưa?

# Constraints
- KHÔNG chạy benchmark hộ mình
- Flag nếu methodology không reproducible

# Input
{paste benchmark code skeleton + first 10 timings}

# Response format
Checklist 5 items với ✓/✗
Methodology gaps + fix
What to disclose in latency_benchmark.csv comments
```

---

## PHASE D — Blueprint Document

### D.1. SLO definition review

```
# Role
Bạn là SRE coaching mình write production SLOs cho RAG.

# Context
Mình draft ≥ 5 SLOs với target + alert threshold + severity (P1/P2/P3).
Lab example: Faithfulness ≥ 0.85, AR ≥ 0.80, CP ≥ 0.70, CR ≥ 0.75, P95 lat < 2.5s,
Guardrail detection ≥ 90%, FP ≤ 5%.

# Objective
Review SLOs của mình theo nguyên tắc Google SRE:
1. SLI (Service Level Indicator) có measurable không?
2. SLO target có realistic không (không đặt 100%)
3. Error budget rõ ràng không?
4. Alert threshold gap khỏi SLO target đủ để act trước khi vi phạm?
5. Severity logic — P1 vs P2 phân biệt rõ chưa?

# Constraints
- KHÔNG rewrite hộ mình
- Reference Google SRE workbook conventions

# Input
{paste SLO table}

# Response format
Per SLO: ✓/△/✗ trên 5 criteria + 1-line fix suggestion
```

### D.2. Architecture diagram review

```
# Role
Bạn là system architect review Mermaid diagram.

# Context
Mình vẽ defense-in-depth 4-layer Mermaid diagram với:
- User Input → L1 (PII + Topic parallel) → L2 (RAG LLM) → L3 (Llama Guard + Hallucination NLI parallel) → Response
- Audit log async branch
- Latency annotation per layer

# Objective
Review diagram:
1. All 4 layers present và labeled chưa?
2. Data flow arrows correct direction?
3. Parallel branches drawn đúng (không bị render serial)?
4. Refuse/Reject paths có exit clearly không?
5. Latency annotations vị trí hợp lý chưa?

# Constraints
- KHÔNG vẽ hộ — review only
- Suggest text changes dạng diff

# Input
{paste Mermaid source}

# Response format
Bảng: Element | Issue | Severity | Fix
Verdict: PASS / NEEDS REVISION
```

### D.3. Alert playbook structure

```
# Role
Bạn là on-call engineer review incident playbook.

# Context
Mình write ≥ 3 incidents trong blueprint.md với format:
Severity / Detection / Likely Causes / Investigation Steps / Resolution / SLO Impact (TTD/TTR).
Required incidents: Faithfulness drop, Latency spike, Guardrail bypass.

# Objective
Review playbook quality:
1. Detection criteria có actionable không (cụ thể metric + threshold, không vague)?
2. Investigation steps có ordered logically không (quick wins first)?
3. Resolution có rollback path không?
4. TTD (Time to Detect) vs TTR (Time to Resolve) realistic chưa?
5. Likely causes có cover ≥ 3 hypotheses không?

# Constraints
- KHÔNG fill playbook hộ — flag gaps thôi

# Input
{paste alert playbook section}

# Response format
Per incident: 5-criteria scorecard
Top 3 gaps cần fix
```

### D.4. Cost analysis sanity check

```
# Role
Bạn là FinOps engineer sanity check cost estimate.

# Context
Mình estimate monthly cost @ 100k queries/month với breakdown:
RAG generation (GPT-4o-mini), RAGAS continuous eval (1% sample), LLM Judge (T2 tier),
LLM Judge (T3 tier), Presidio (self-hosted), Llama Guard 3 (self-hosted vs API).

# Objective
Sanity check:
1. Unit cost giả định có gần market giá hiện tại không?
2. Sampling rate 1% cho RAGAS có hợp lý không (cost vs signal trade-off)?
3. Self-hosted GPU cost có tính amortization đúng không?
4. Hidden costs miss không (egress, monitoring, log storage)?
5. Optimization opportunities mình propose có realistic không?

# Constraints
- KHÔNG generate full table hộ mình
- Reference latest API pricing (May 2026)

# Input
{paste cost table}

# Response format
Per line: ✓/△/✗ + actual market estimate nếu lệch
Top 3 hidden costs mình miss
Top 2 optimization wins biggest impact
```

---

## SUBMISSION

### S2. README.md review

```
# Role
Bạn là reviewer chấm lab submission.

# Context
Mình write README.md với 5 sections: Setup, Results Summary (4 phases), Lessons Learned,
Demo Video link. Target 200-300 từ.

# Objective
Review README:
1. Word count trong target?
2. Mỗi phase có ≥ 3 key numbers (không vague)?
3. Lessons learned có specific không (không "I learned a lot")?
4. Demo video link valid và accessible?
5. Setup instructions reproducible (anyone can clone + run)?

# Input
{paste README.md}

# Response format
5-criteria checklist với ✓/✗
1 paragraph: "if I were grader, score này = X/100" với reasoning
```

### S3. Final submission sanity check

```
# Role
Bạn là teammate review repo trước khi mình push final.

# Context
Repo lab24-eval-guardrails/ với cấu trúc theo Phần 7.1 của lab spec.
Self-assessment checklist (Phần 8) gồm 80% items cho mỗi phase = pass threshold 60 điểm.

# Objective
Cross-check 4 things:
1. File structure khớp Phần 7.1 100% không (file nào missing/extra?)
2. Self-assessment checklist — items nào mình tick mà thực tế chưa đạt?
3. prompts.md có document đầy đủ không (academic integrity check)
4. .gitignore có exclude __pycache__, .env, *.pyc, venv/ chưa?

# Constraints
- KHÔNG fix hộ — chỉ flag
- Liệt kê risks theo priority

# Input
{paste `tree` output of repo + self-assessment checklist}

# Response format
Section 1: Missing files (blocker)
Section 2: Suspicious checklist ticks
Section 3: Pre-push checklist (commit message, branch, demo video uploaded)
```

---

## Notes về cách dùng bộ prompt này

1. **Iterate, đừng paste-and-run**: prompt đầu tiên thường trả ra generic answer. Follow-up bằng cụ thể: "row #3 vẫn chưa rõ, expand."
2. **Push back AI**: nếu AI suggest gì bạn không hiểu, hỏi "why this and not X?" — sẽ học sâu hơn.
3. **Record honestly**: nếu bạn cũng dùng prompt khác ngoài bộ này, ghi thêm vào đây. `prompts.md` là tài liệu trung thực, không phải showcase.
4. **Verify outputs**: AI hay confidently sai về RAGAS API signature, Cohen's Kappa formula, Mermaid syntax. Verify với official docs.
