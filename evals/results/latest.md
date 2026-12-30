# GroundTruth RAG — A/B Retrieval Evaluation Report

- **Generated:** 2026-12-30T18:00:07.729421+00:00
- **Dataset:** `evals/golden_dataset.jsonl` (30 questions: 25 answerable, 5 OOD)

| Mode | Recall@5 | MRR | NDCG@5 | Citation Validity | Refusal Accuracy | P50 (ms) | P95 (ms) | Est. Cost / 1k |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `dense_only` | 1.0000 | 0.9600 | 0.9705 | 1.0000 | 1.0000 | 0.59 | 0.93 | $0.3120 |
| `hybrid_rrf` | 1.0000 | 0.9600 | 0.9705 | 1.0000 | 1.0000 | 0.75 | 0.91 | $0.3120 |
| `hybrid_rrf_rerank` | 1.0000 | 0.9800 | 0.9852 | 1.0000 | 1.0000 | 0.87 | 0.95 | $0.3120 |

> Offline local harness using char n-gram cosine similarity (dense baseline), BM25 Okapi (sparse), RRF (k=60), and lexical overlap reranking. Swap in live pgvector/Gemini API calls to benchmark your production corpus.
