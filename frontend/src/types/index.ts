export type RetrievalMode = "dense_only" | "hybrid_rrf" | "hybrid_rrf_rerank";

export interface TokenResponse {
  access_token: string;
  token_type: string;
  tenant_id: string;
  email: string;
  roles: string[];
}

export interface DocumentSummary {
  id: string;
  title: string;
  source_filename: string;
  content_type: string;
  content_hash: string;
  allowed_roles: string[];
  status: string;
  chunk_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentUploadResponse {
  document: DocumentSummary;
  deduplicated: boolean;
  replaced_previous: boolean;
  parent_chunk_count: number;
  child_chunk_count: number;
  message: string;
}

export interface CitationItem {
  chunk_id: string;
  document_id: string;
  title: string;
  page: number | null;
  quoted_span: string;
  verified: boolean;
  overlap_score: number;
}

export interface RetrievedSourcePreview {
  chunk_id: string;
  parent_id: string;
  document_id: string;
  title: string;
  page: number | null;
  section_title: string | null;
  score: number;
  content: string;
  char_start: number;
  char_end: number;
}

export interface StageTimingsMs {
  embed_ms: number;
  dense_ms: number;
  sparse_ms: number;
  fusion_ms: number;
  rerank_ms: number;
  llm_ms: number;
  verify_ms: number;
  total_ms: number;
}

export interface EvalConfigResult {
  mode: string;
  recall_at_5: number;
  mrr: number;
  ndcg_at_5: number;
  citation_validity_rate: number;
  refusal_accuracy: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  cost_per_1k_queries_usd: number;
  sample_count: number;
}

export interface EvalReportResponse {
  generated_at: string;
  dataset_path: string;
  total_questions: number;
  answerable_questions: number;
  ood_questions: number;
  results: EvalConfigResult[];
  notes: string | null;
}
