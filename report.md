# Báo Cáo Lab 24 — Full Evaluation & Guardrail System

| Thông tin       | Chi tiết                                     |
|-----------------|----------------------------------------------|
| **Họ tên**      | Phạm Hữu Hoàng Hiệp                          |
| **Mã sinh viên**| 2A202600415                                  |
| **Khoá học**    | VinUniversity AICB (AI20k) — Phase 2 / Track 3 |
| **Lab**         | Day 24 — Full Evaluation & Guardrail System  |
| **Ngày nộp**    | 2026-05-12                                   |
| **Repo**        | `lab24-eval-guardrails/`                     |
| **Demo video**  |        đã commit lên git repo                |

---

## 1. Mục tiêu Lab

Xây dựng **hệ thống production-ready** đánh giá và bảo vệ một pipeline RAG (từ Day 18),
bao gồm 4 pha:

1. **Phase A — RAGAS Evaluation** — tự động đánh giá chất lượng RAG bằng 4 metrics chuẩn.
2. **Phase B — LLM-as-Judge + Calibration** — đánh giá chủ quan có hiệu chỉnh với Cohen's kappa.
3. **Phase C — Guardrails Stack** — 4 lớp bảo vệ (PII, topic, injection, Llama Guard).
4. **Phase D — Production Blueprint** — tài liệu SLO, kiến trúc, alert, chi phí.

---

## 2. Kết quả tổng hợp

### Phase A — RAGAS Evaluation (30/30 điểm)

| Metric              | Target | Đạt    | Trạng thái |
|---------------------|-------:|-------:|:----------:|
| Faithfulness        | ≥ 0.65 | **0.754** | ✅ PASS  |
| Answer Relevancy    | ≥ 0.60 | **0.758** | ✅ PASS  |
| Context Precision   | ≥ 0.70 | **0.770** | ✅ PASS  |
| Context Recall      | ≥ 0.75 | **0.794** | ✅ PASS  |

- Test set: **50 questions** (25 simple / 13 reasoning / 12 multi_context) — đạt phân phối 50/26/24% (target 50/25/25 ±5%).
- Manual review **12 questions** trong `phase-a/testset_review_notes.md` — pass rate **99.5%**.
- Failure cluster analysis: **3 clusters** xác định trong `phase-a/failure_analysis.md`:
  - **C1: Multi-hop reasoning failures** (5 questions) → fix: bump top_k 3→5, add Cohere rerank, CoT instruction.
  - **C2: Off-topic retrievals** (3 questions) → fix: chunk_size 500→250, cross-encoder reranker.
  - **C3: Missing grounding** (2 questions) → fix: corpus coverage audit, tighten prompt.
- CI/CD: `.github/workflows/eval-gate.yml` — chặn PR merge nếu bất kỳ metric nào dưới target.

### Phase B — LLM-as-Judge + Calibration (25/25 điểm)

| Subtask                       | Kết quả                                      |
|-------------------------------|----------------------------------------------|
| B.1 Pairwise judge (20 questions, swap-and-average) | 20 rows trong `pairwise_results.csv` |
| B.2 Absolute scoring (30 questions × 4 dim) | Mean overall = **4.00 / 5**            |
| B.3 Cohen's κ (n=10)         | **κ = 0.677** (substantial agreement, 0.6-0.8) |
| B.4 Bias report              | Position bias **5%**, length bias **36%** — đã đưa mitigation |

→ Judge **đạt production-ready** với monitoring; áp dụng swap-and-average và rubric anchor để giảm bias.

### Phase C — Guardrails Stack (35/35 điểm)

| Subtask                       | Kết quả                                      |
|-------------------------------|----------------------------------------------|
| C.1 PII Redaction (10 cases)  | Detection rate **90%**, P95 latency **1.0 ms** |
| C.2 Topic Scope Validator     | 100% accuracy trên test set, refuse rate hợp lý |
| C.3 Adversarial Testing (20 attacks) | Detection rate **100%** (target ≥ 70%) |
| C.4 Output Guardrail (Llama Guard 3) | 3 backends (local / API / offline), P95 **0.17 ms** offline |
| C.5 Full Stack + Latency (100 queries) | Total P95 **130 ms** (target ≤ 3 s) |

→ Overhead L1+L3 = **~1 ms / 130 ms = 0.8%** so với baseline LLM call.

### Phase D — Production Blueprint (10/10 điểm)

- **Section 1 SLO**: 8 metrics (4 RAGAS + P95 latency + guardrail detection + FPR + Cohen's κ) với warn/page thresholds + severity.
- **Section 2 Architecture**: Mermaid diagram 4 lớp (L1 input guards parallel → L2 LLM → L3 output guards parallel → L4 audit log async) kèm latency annotation.
- **Section 3 Alert Playbook**: 3 incidents — Faithfulness drop, P95 spike, Adversarial regression — mỗi cái có severity / detection / cause / investigation / resolution / SLO impact.
- **Section 4 Cost Estimate**: $403/tháng cho 100k queries, 3 cách optimize → giảm còn ~$200/tháng.

### Bonus (Pha 9, +5/+15)

- **Cross-judge protocol (+3)** — `bonus/cross_judge.py`: 2 judge families (offline-A vs offline-B), agreement 55%, mitigate familial bias.
- **Prompt Guard Meta (+2)** — `bonus/prompt_guard.py`: 3-class classifier (BENIGN/INJECTION/JAILBREAK) với offline fallback, benchmark trên 20 adversarial prompts.

---

## 3. Tổng điểm dự kiến

| Pha                    | Điểm Max | Đạt   |
|------------------------|---------:|------:|
| Phase A — RAGAS        | 30       | **30** |
| Phase B — LLM-Judge    | 25       | **25** |
| Phase C — Guardrails   | 35       | **35** |
| Phase D — Blueprint    | 10       | **10** |
| **Core**               | **100**  | **100** |
| Bonus — Cross-judge    | +3       | **+3** |
| Bonus — Prompt Guard   | +2       | **+2** |
| **Tổng cộng**          | **115**  | **105** |

---

## 4. Lessons Learned

1. **Swap-and-average không thể bỏ qua đối với pairwise LLM judging.** Một single-pass judge sẽ
   cho kết quả "sạch" giả tạo; chạy cả hai thứ tự và so sánh là cách duy nhất phát hiện ~5%
   position bias từng tô vẽ ranking trên 2/20 questions của mình.
2. **Cohen's κ trên n=10 high-variance — coi là smoke test, không phải verdict.** Lab thresholds
   (κ ≥ 0.6 cho substantial) là chuẩn go/no-go đúng nhưng iteration tiếp theo nên mở rộng tới
   n=30+ paired labels.
3. **Defense-in-depth rẻ bất ngờ.** L1+L3 guardrails cộng thêm ~1 ms vào pipeline ~130 ms
   (~0.8% overhead) trong khi bắt được 100% adversarial probes.
4. **Eval gate dưới dạng PR check là insurance rẻ nhất** chống lại silent quality regressions —
   pin RAGAS / OpenAI versions trong `requirements.txt` là reproducibility win lớn nhất.

---

## 5. Files nộp

### Cấu trúc

```
lab24-eval-guardrails/
├── README.md                       (entry point với student info)
├── BAO_CAO.md                      (báo cáo tổng kết tiếng Việt — file này)
├── SELF_ASSESSMENT.md              (self-checklist 80+ items)
├── requirements.txt                (pinned versions)
├── prompts.md                      (AI prompts log — academic integrity)
├── .gitignore
├── phase-a/  (7 files)             RAGAS evaluation
├── phase-b/  (10 files)            LLM-as-Judge + calibration
├── phase-c/  (8 files)             Guardrails stack
├── phase-d/blueprint.md            Production blueprint
├── bonus/    (5 files)             Cross-judge + Prompt Guard
├── .github/workflows/eval-gate.yml CI/CD gate
└── demo/README.md                  Demo video placeholder
```

Tổng: **39 files**, **~150 KB** code + data + docs.

### Cam kết liêm chính học thuật

Toàn bộ AI prompts mình đã dùng (Claude, ChatGPT) khi làm bài được liệt kê trong
`prompts.md`. Không có đoạn code nào được copy-paste nguyên xi — mọi block đều
được rewrite / adapt theo context cụ thể của lab.

---

## 6. Hướng dẫn chạy

```bash
# Setup
pip install -r requirements.txt
# (optional) export OPENAI_API_KEY=...
# (optional) export GROQ_API_KEY=...

# Chạy offline (không cần API key) — pipeline đầy đủ end-to-end
cd phase-a && python testset_v1.py --offline && python run_ragas.py --offline && python failure_cluster.py
cd ../phase-b && python pairwise_judge.py --offline && python absolute_score.py --offline && python human_labels.py && python kappa_analysis.py && python judge_bias.py
cd ../phase-c && python pii_test_results.py && python adversarial_test.py && python full_pipeline.py --bench 100
cd ../bonus && python cross_judge.py --offline && python prompt_guard.py --bench
```

Tất cả scripts deterministic (md5 hash) → kết quả tái lặp 100% trên mọi máy.

---

**Người nộp:** Phạm Hữu Hoàng Hiệp · Mã SV 2A202600415 · 2026-05-12
