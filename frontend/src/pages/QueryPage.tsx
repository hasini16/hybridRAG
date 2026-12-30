import { useState, type FormEvent } from "react";
import { streamQuery } from "../api/client";
import { CitationPill } from "../components/CitationPill";
import { LatencyBar } from "../components/LatencyBar";
import { SourceDrawer } from "../components/SourceDrawer";
import type {
  CitationItem,
  RetrievalMode,
  RetrievedSourcePreview,
  StageTimingsMs,
} from "../types";

const MODES: { id: RetrievalMode; label: string }[] = [
  { id: "dense_only", label: "Dense Only" },
  { id: "hybrid_rrf", label: "Hybrid RRF" },
  { id: "hybrid_rrf_rerank", label: "Hybrid + Rerank" },
];

export function QueryPage() {
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<RetrievalMode>("hybrid_rrf_rerank");
  const [answer, setAnswer] = useState("");
  const [citations, setCitations] = useState<CitationItem[]>([]);
  const [sources, setSources] = useState<RetrievedSourcePreview[]>([]);
  const [selectedSource, setSelectedSource] = useState<RetrievedSourcePreview | null>(null);
  const [timings, setTimings] = useState<StageTimingsMs | null>(null);
  const [refused, setRefused] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAsk(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    setAnswer("");
    setCitations([]);
    setSources([]);
    setTimings(null);
    setRefused(false);

    try {
      await streamQuery(query.trim(), mode, {
        onSources: (s) => setSources(s),
        onToken: (text) => setAnswer((prev) => prev + text),
        onDone: (meta) => {
          setCitations(meta.citations);
          setRefused(meta.refused);
          setTimings(meta.timings_ms);
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query failed");
    } finally {
      setLoading(false);
    }
  }

  function openCitation(citation: CitationItem) {
    const match = sources.find((s) => s.chunk_id === citation.chunk_id);
    if (match) setSelectedSource(match);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-white">Query Studio</h2>
          <p className="text-xs text-slate-400">
            Compare retrieval modes with streaming grounded answers and clickable citations.
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-slate-800 bg-slate-900 p-1">
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
                mode === m.id
                  ? "bg-emerald-500 text-slate-950"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleAsk} className="flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask about error codes (e.g. ERR-PGV-4012), architecture, or runbooks..."
          className="flex-1 rounded-lg bg-slate-900 border border-slate-700 px-4 py-3 text-sm text-white focus:outline-none focus:border-emerald-500"
        />
        <button
          type="submit"
          disabled={loading}
          className="px-5 py-3 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm transition disabled:opacity-50"
        >
          {loading ? "Searching..." : "Ask"}
        </button>
      </form>

      {error ? (
        <div className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/30 rounded-lg p-3">
          {error}
        </div>
      ) : null}

      {(answer || loading) && (
        <div className="space-y-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
                Grounded Response
              </span>
              {refused ? (
                <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-amber-500/20 text-amber-300 border border-amber-500/30">
                  Refused / Low Confidence
                </span>
              ) : answer ? (
                <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                  Verified Sources
                </span>
              ) : null}
            </div>
            <p className="text-sm leading-relaxed text-slate-100 whitespace-pre-wrap">
              {answer || "Retrieving context..."}
            </p>
            {citations.length > 0 && (
              <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-800">
                {citations.map((c, idx) => (
                  <CitationPill
                    key={`${c.chunk_id}-${idx}`}
                    index={idx + 1}
                    citation={c}
                    onSelect={openCitation}
                  />
                ))}
              </div>
            )}
          </div>

          <LatencyBar timings={timings} />
        </div>
      )}

      <SourceDrawer source={selectedSource} onClose={() => setSelectedSource(null)} />
    </div>
  );
}
