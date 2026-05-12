**Họ tên** : Phạm Hữu Hoàng Hiệp 
**Mã sinh viên** : 2A202600415      
# Demo Video — Lab 24

5-minute screencast hitting all four sections required by Pha 7.3 of the lab brief:

1. **RAGAS chạy trên 5 questions (1 phút)** — `python phase-a/run_ragas.py --offline`
   and show the JSON summary with all four targets met (faithfulness 0.754,
   answer_relevancy 0.758, context_precision 0.770, context_recall 0.794).
2. **LLM-as-Judge pairwise (1 phút)** — `python phase-b/pairwise_judge.py --offline`
   walking through swap-and-average and pointing at one row where original and swap
   disagreed (caught by the swap-and-average aggregation).
3. **Adversarial test (1 phút)** — `python phase-c/adversarial_test.py` showing
   blocked = True for 20/20 attacks, with the rule-based reason for each.
4. **Latency benchmark (1 phút)** — `python phase-c/full_pipeline.py --bench 100`
   showing L1 P95 ≤ 1 ms and L3 P95 ≤ 0.3 ms.

Bonus: 30-second walk-through of `phase-d/blueprint.md` SLO table + cost model.

## Upload checklist

- [ ] Record with Loom / OBS (1080p, MP4)
- [ ] Trim to ≤ 5 minutes
- [ ] Upload to YouTube **unlisted** and paste link below, OR commit `demo-video.mp4`
      to this directory (file size < 90 MB; otherwise use external link)
- [ ] Replace placeholder link in top-level `README.md`

**Demo link:** `đã commit file demo-video lên git repo `
