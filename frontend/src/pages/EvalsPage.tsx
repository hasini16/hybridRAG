import { useEffect, useState } from "react";
import { fetchLatestEval } from "../api/client";
import type { EvalReportResponse } from "../types";

export function EvalsPage() {
  const [report, setReport] = useState<EvalReportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchLatestEval()
      .then(setReport)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load eval report"));
  }, []);

  if (error) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900 p-6 text-sm text-slate-400">
        {error}
      </div>
    );
  }

  if (!report) {
    return <div className="text-sm text-slate-400">Loading benchmark results...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white">Eval Benchmarks</h2>
        <p className="text-xs text-slate-400">
          Dataset: <code className="text-slate-300">{report.dataset_path}</code> ·{" "}
          {report.total_questions} questions ({report.answerable_questions} answerable,{" "}
          {report.ood_questions} OOD)
        </p>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-950/60 text-slate-400 border-b border-slate-800">
            <tr>
              <th className="px-4 py-3">Mode</th>
              <th className="px-4 py-3">Recall@5</th>
              <th className="px-4 py-3">MRR</th>
              <th className="px-4 py-3">NDCG@5</th>
              <th className="px-4 py-3">Citation Validity</th>
              <th className="px-4 py-3">Refusal Acc.</th>
              <th className="px-4 py-3">P50 / P95 (ms)</th>
              <th className="px-4 py-3">Est. Cost / 1k</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800 font-mono">
            {report.results.map((r) => (
              <tr key={r.mode} className="hover:bg-slate-800/40">
                <td className="px-4 py-3 font-semibold text-emerald-300">{r.mode}</td>
                <td className="px-4 py-3">{r.recall_at_5.toFixed(4)}</td>
                <td className="px-4 py-3">{r.mrr.toFixed(4)}</td>
                <td className="px-4 py-3">{r.ndcg_at_5.toFixed(4)}</td>
                <td className="px-4 py-3">{r.citation_validity_rate.toFixed(4)}</td>
                <td className="px-4 py-3">{r.refusal_accuracy.toFixed(4)}</td>
                <td className="px-4 py-3">
                  {r.p50_latency_ms.toFixed(2)} / {r.p95_latency_ms.toFixed(2)}
                </td>
                <td className="px-4 py-3">${r.cost_per_1k_queries_usd.toFixed(4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {report.notes ? (
        <p className="text-xs text-slate-400 bg-slate-900 border border-slate-800 rounded-lg p-3">
          {report.notes}
        </p>
      ) : null}
    </div>
  );
}
