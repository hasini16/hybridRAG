# Benchmarks & Evaluation Guide

## Running the Built-In A/B Harness

```bash
python3 -m evals.run_ab_eval \
  --dataset evals/golden_dataset.jsonl \
  --corpus evals/sample_corpus \
  --output evals/results/latest.json \
  --markdown evals/results/latest.md
```

This writes both JSON (served by `GET /api/v1/evals/latest` and rendered in the React Eval Benchmarks dashboard) and Markdown reports.

## Current Offline Snapshot

Run on `evals/golden_dataset.jsonl` (25 answerable technical questions + 5 out-of-domain unanswerable questions):

| Mode | Recall@5 | MRR | NDCG@5 | Citation Validity | Refusal Accuracy | P50 (ms) | P95 (ms) | Est. Cost / 1k |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `dense_only` | 1.0000 | 0.9600 | 0.9705 | 1.0000 | 1.0000 | 0.59 | 0.93 | $0.3120 |
| `hybrid_rrf` | 1.0000 | 0.9600 | 0.9705 | 1.0000 | 1.0000 | 0.75 | 0.91 | $0.3120 |
| `hybrid_rrf_rerank` | 1.0000 | 0.9800 | 0.9852 | 1.0000 | 1.0000 | 0.87 | 0.95 | $0.3120 |

> **Honesty note:** The built-in runner executes locally with zero API calls using char n-gram cosine similarity as the dense baseline, BM25 Okapi as the sparse channel, RRF (`k=60`), and lexical overlap reranking. Estimated cost per 1k queries assumes Gemini 2.5 Flash pricing ($0.15/1M input, $0.60/1M output) at ~1,200 prompt tokens and ~220 completion tokens per query.

## Expanding to 100+ Questions from Your Own Docs

```bash
python3 -m evals.expand_dataset \
  --corpus /path/to/your/docs \
  --output evals/my_golden_dataset.jsonl \
  --max-per-doc 10
```

Review and refine the generated `expected_spans` and `reference_answer` fields, add 10–15 out-of-domain questions marked `"unanswerable": true`, and re-run `evals.run_ab_eval`.
