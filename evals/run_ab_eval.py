"""A/B Evaluation Harness comparing dense_only vs hybrid_rrf vs hybrid_rrf_rerank.

Usage:
    python -m evals.run_ab_eval
    python -m evals.run_ab_eval --dataset evals/golden_dataset.jsonl --output evals/results/latest.json
"""

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import time
from typing import Any

from evals.metrics import ndcg_at_k, percentile, recall_at_k, reciprocal_rank

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.IGNORECASE)


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _load_corpus(corpus_dir: Path) -> list[dict[str, str]]:
    docs: list[dict[str, str]] = []
    for path in sorted(corpus_dir.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        docs.append({"doc_id": path.name, "title": path.stem, "content": raw})
    return docs


def _bm25_rank(query: str, corpus: list[dict[str, str]], k1: float = 1.5, b: float = 0.75) -> list[tuple[str, float]]:
    tokenized_docs = [_tokenize(d["content"]) for d in corpus]
    avgdl = sum(len(t) for t in tokenized_docs) / max(len(tokenized_docs), 1)
    q_terms = _tokenize(query)
    n_docs = len(corpus)

    scored: list[tuple[str, float]] = []
    for doc, tokens in zip(corpus, tokenized_docs, strict=True):
        dl = len(tokens)
        tf_map: dict[str, int] = {}
        for tok in tokens:
            tf_map[tok] = tf_map.get(tok, 0) + 1
        score = 0.0
        for term in q_terms:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            df = sum(1 for dt in tokenized_docs if term in dt)
            idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
            denom = tf + k1 * (1.0 - b + b * dl / max(avgdl, 1.0))
            score += idf * (tf * (k1 + 1.0)) / max(denom, 1e-9)
        if score > 0:
            scored.append((doc["doc_id"], score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


def _char_ngram_vector(text: str, n: int = 3) -> dict[str, float]:
    normalized = " ".join(text.lower().split())
    counts: dict[str, float] = {}
    for i in range(max(0, len(normalized) - n + 1)):
        gram = normalized[i : i + n]
        counts[gram] = counts.get(gram, 0.0) + 1.0
    norm = math.sqrt(sum(v * v for v in counts.values())) or 1.0
    return {k: v / norm for k, v in counts.items()}


def _dense_rank(query: str, corpus: list[dict[str, str]]) -> list[tuple[str, float]]:
    q_vec = _char_ngram_vector(query)
    scored: list[tuple[str, float]] = []
    for doc in corpus:
        d_vec = _char_ngram_vector(doc["content"])
        sim = sum(val * d_vec.get(k, 0.0) for k, val in q_vec.items())
        scored.append((doc["doc_id"], sim))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


def _rrf_merge(
    dense_list: list[tuple[str, float]],
    sparse_list: list[tuple[str, float]],
    k: int = 60,
) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for lst in (dense_list, sparse_list):
        for rank, (doc_id, _) in enumerate(lst, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


def _rerank_exact_boost(
    query: str, candidates: list[tuple[str, float]], doc_map: dict[str, str]
) -> list[tuple[str, float]]:
    q_tokens = set(_tokenize(query))
    rescored: list[tuple[str, float]] = []
    for doc_id, base in candidates:
        content = doc_map[doc_id]
        c_tokens = set(_tokenize(content))
        overlap = len(q_tokens & c_tokens) / max(len(q_tokens), 1)
        rescored.append((doc_id, base + overlap * 0.5))
    rescored.sort(key=lambda x: x[1], reverse=True)
    return rescored


def evaluate_mode(
    mode: str,
    dataset: list[dict[str, Any]],
    corpus: list[dict[str, str]],
    refusal_threshold: float = 0.155,
) -> dict[str, Any]:
    doc_map = {d["doc_id"]: d["content"] for d in corpus}
    recalls: list[float] = []
    mrrs: list[float] = []
    ndcgs: list[float] = []
    latencies: list[float] = []
    refusal_hits = 0
    ood_total = 0
    citation_valid = 0
    citation_total = 0

    for row in dataset:
        t0 = time.perf_counter()
        dense = _dense_rank(row["question"], corpus)
        best_dense = dense[0][1] if dense else 0.0

        if mode == "dense_only":
            ranked = dense
            top_signal = best_dense
        elif mode == "hybrid_rrf":
            sparse = _bm25_rank(row["question"], corpus)
            ranked = _rrf_merge(dense, sparse, k=60)
            top_signal = best_dense
        else:
            sparse = _bm25_rank(row["question"], corpus)
            fused = _rrf_merge(dense, sparse, k=60)
            ranked = _rerank_exact_boost(row["question"], fused, doc_map)
            top_signal = best_dense

        latencies.append((time.perf_counter() - t0) * 1000.0)
        refused = top_signal < refusal_threshold

        if row.get("unanswerable"):
            ood_total += 1
            if refused:
                refusal_hits += 1
            continue

        retrieved_ids = [doc_id for doc_id, _ in ranked[:5]]
        expected_ids = set(row.get("expected_doc_ids", []))
        recalls.append(recall_at_k(retrieved_ids, expected_ids, k=5))
        mrrs.append(reciprocal_rank(retrieved_ids, expected_ids))
        ndcgs.append(ndcg_at_k(retrieved_ids, expected_ids, k=5))

        expected_spans = [s.lower() for s in row.get("expected_spans", [])]
        combined_text = " ".join(doc_map[d].lower() for d in retrieved_ids[:2])
        if expected_spans:
            citation_total += 1
            if any(span in combined_text for span in expected_spans):
                citation_valid += 1

    # Estimated Gemini 2.5 Flash cost per 1k queries (~1,200 prompt tokens, ~220 output tokens)
    est_cost_per_1k = round(((1200 * 0.15 + 220 * 0.60) / 1_000_000.0) * 1000.0, 4)

    return {
        "mode": mode,
        "recall_at_5": round(sum(recalls) / max(len(recalls), 1), 4),
        "mrr": round(sum(mrrs) / max(len(mrrs), 1), 4),
        "ndcg_at_5": round(sum(ndcgs) / max(len(ndcgs), 1), 4),
        "citation_validity_rate": round(citation_valid / max(citation_total, 1), 4),
        "refusal_accuracy": round(refusal_hits / max(ood_total, 1), 4),
        "p50_latency_ms": percentile(latencies, 50),
        "p95_latency_ms": percentile(latencies, 95),
        "cost_per_1k_queries_usd": est_cost_per_1k,
        "sample_count": len(dataset),
    }


def write_markdown_report(report: dict[str, Any], md_path: Path) -> None:
    lines = [
        "# GroundTruth RAG — A/B Retrieval Evaluation Report",
        "",
        f"- **Generated:** {report['generated_at']}",
        f"- **Dataset:** `{report['dataset_path']}` ({report['total_questions']} questions: "
        f"{report['answerable_questions']} answerable, {report['ood_questions']} OOD)",
        "",
        "| Mode | Recall@5 | MRR | NDCG@5 | Citation Validity | Refusal Accuracy | P50 (ms) | P95 (ms) | Est. Cost / 1k |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in report["results"]:
        lines.append(
            f"| `{r['mode']}` | {r['recall_at_5']:.4f} | {r['mrr']:.4f} | {r['ndcg_at_5']:.4f} "
            f"| {r['citation_validity_rate']:.4f} | {r['refusal_accuracy']:.4f} "
            f"| {r['p50_latency_ms']:.2f} | {r['p95_latency_ms']:.2f} | ${r['cost_per_1k_queries_usd']:.4f} |"
        )
    lines.extend(["", f"> {report.get('notes', '')}", ""])
    md_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run GroundTruth RAG A/B evaluation benchmark.")
    parser.add_argument("--dataset", default="evals/golden_dataset.jsonl")
    parser.add_argument("--corpus", default="evals/sample_corpus")
    parser.add_argument("--output", default="evals/results/latest.json")
    parser.add_argument("--markdown", default="evals/results/latest.md")
    args = parser.parse_args()

    dataset_path = Path(args.dataset)
    corpus_dir = Path(args.corpus)
    dataset = [
        json.loads(line)
        for line in dataset_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    corpus = _load_corpus(corpus_dir)

    results = [
        evaluate_mode(mode, dataset, corpus)
        for mode in ("dense_only", "hybrid_rrf", "hybrid_rrf_rerank")
    ]
    ood_count = sum(1 for row in dataset if row.get("unanswerable"))
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(dataset_path),
        "total_questions": len(dataset),
        "answerable_questions": len(dataset) - ood_count,
        "ood_questions": ood_count,
        "results": results,
        "notes": (
            "Offline local harness using char n-gram cosine similarity (dense baseline), "
            "BM25 Okapi (sparse), RRF (k=60), and lexical overlap reranking. Swap in live "
            "pgvector/Gemini API calls to benchmark your production corpus."
        ),
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_markdown_report(report, Path(args.markdown))
    print(f"Wrote evaluation JSON to {output_path} and Markdown to {args.markdown}")


if __name__ == "__main__":
    main()
