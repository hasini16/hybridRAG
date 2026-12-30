import type { StageTimingsMs } from "../types";

export function LatencyBar({ timings }: { timings: StageTimingsMs | null }) {
  if (!timings) return null;
  const segments = [
    { label: "Embed", ms: timings.embed_ms, color: "bg-sky-500" },
    { label: "Dense", ms: timings.dense_ms, color: "bg-indigo-500" },
    { label: "Sparse", ms: timings.sparse_ms, color: "bg-violet-500" },
    { label: "Rerank", ms: timings.rerank_ms, color: "bg-amber-500" },
    { label: "Generate", ms: timings.llm_ms, color: "bg-emerald-500" },
  ].filter((s) => s.ms > 0);
  const total = Math.max(timings.total_ms, segments.reduce((acc, s) => acc + s.ms, 0), 1);

  return (
    <div className="space-y-2 bg-slate-900 border border-slate-800 rounded-lg p-3">
      <div className="flex justify-between text-xs text-slate-400">
        <span>Stage Latency Breakdown</span>
        <span className="font-mono text-slate-200">{timings.total_ms.toFixed(1)} ms total</span>
      </div>
      <div className="h-2 w-full rounded-full overflow-hidden flex bg-slate-800">
        {segments.map((seg) => (
          <div
            key={seg.label}
            className={seg.color}
            style={{ width: `${Math.max((seg.ms / total) * 100, 3)}%` }}
            title={`${seg.label}: ${seg.ms.toFixed(1)} ms`}
          />
        ))}
      </div>
      <div className="flex flex-wrap gap-3 text-[11px] text-slate-400">
        {segments.map((seg) => (
          <span key={seg.label} className="inline-flex items-center gap-1.5">
            <span className={`w-2 h-2 rounded-full ${seg.color}`} />
            {seg.label}: {seg.ms.toFixed(1)}ms
          </span>
        ))}
      </div>
    </div>
  );
}
