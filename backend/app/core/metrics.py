"""Prometheus counters and histograms for retrieval, generation, cache, and ingestion."""

from prometheus_client import Counter, Histogram

QUERY_TOTAL = Counter(
    "groundtruth_queries_total",
    "Total RAG queries processed",
    ["mode", "cache_hit", "refused"],
)

CACHE_EVENTS = Counter(
    "groundtruth_cache_events_total",
    "Redis query cache hits and misses",
    ["outcome"],
)

CITATION_EVENTS = Counter(
    "groundtruth_citations_total",
    "Verified vs dropped citations after deterministic verification",
    ["status"],
)

INGESTION_DOCUMENTS = Counter(
    "groundtruth_ingestion_documents_total",
    "Documents processed by ingestion pipeline",
    ["status"],
)

STAGE_DURATION_MS = Histogram(
    "groundtruth_stage_duration_ms",
    "Latency per RAG pipeline stage in milliseconds",
    ["stage"],
    buckets=(5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000),
)
