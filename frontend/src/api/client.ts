import type {
  CitationItem,
  DocumentSummary,
  DocumentUploadResponse,
  EvalReportResponse,
  RetrievalMode,
  RetrievedSourcePreview,
  StageTimingsMs,
  TokenResponse,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") || "http://localhost:8000";

const TOKEN_KEY = "gt_rag_token";
const EMAIL_KEY = "gt_rag_email";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getEmail(): string | null {
  return localStorage.getItem(EMAIL_KEY);
}

export function saveAuth(token: string, email: string): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(EMAIL_KEY, email);
}

export function clearAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(EMAIL_KEY);
}

function authHeaders(): HeadersInit {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export async function registerUser(email: string, password: string, defaultRole = "admin"): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE}/api/v1/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, default_role: defaultRole }),
  });
  return handleJson<TokenResponse>(res);
}

export async function loginUser(email: string, password: string): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return handleJson<TokenResponse>(res);
}

export async function fetchDocuments(): Promise<DocumentSummary[]> {
  const res = await fetch(`${API_BASE}/api/v1/documents`, { headers: authHeaders() });
  return handleJson<DocumentSummary[]>(res);
}

export async function uploadDocument(
  file: File,
  allowedRoles: string,
  title?: string
): Promise<DocumentUploadResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("allowed_roles", allowedRoles);
  if (title) form.append("title", title);
  const res = await fetch(`${API_BASE}/api/v1/documents/upload`, {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  return handleJson<DocumentUploadResponse>(res);
}

export async function deleteDocument(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/documents/${id}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to delete document");
}

export async function fetchLatestEval(): Promise<EvalReportResponse> {
  const res = await fetch(`${API_BASE}/api/v1/evals/latest`, { headers: authHeaders() });
  return handleJson<EvalReportResponse>(res);
}

export interface StreamHandlers {
  onSources: (sources: RetrievedSourcePreview[]) => void;
  onToken: (text: string) => void;
  onDone: (payload: {
    grounded: boolean;
    refused: boolean;
    citations: CitationItem[];
    timings_ms: StageTimingsMs;
  }) => void;
}

export async function streamQuery(
  query: string,
  mode: RetrievalMode,
  handlers: StreamHandlers
): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/query/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ query, mode, top_n: 5 }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Query failed (${res.status})`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let eventName = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        const data = JSON.parse(line.slice(5).trim());
        if (eventName === "sources") handlers.onSources(data.sources);
        else if (eventName === "token") handlers.onToken(data.text);
        else if (eventName === "done") handlers.onDone(data);
      }
    }
  }
}
