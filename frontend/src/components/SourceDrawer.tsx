import type { RetrievedSourcePreview } from "../types";

export function SourceDrawer({
  source,
  onClose,
}: {
  source: RetrievedSourcePreview | null;
  onClose: () => void;
}) {
  if (!source) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/50 backdrop-blur-xs">
      <div className="w-full max-w-lg bg-slate-900 border-l border-slate-800 p-6 flex flex-col gap-4 overflow-y-auto">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 className="font-semibold text-white">{source.title}</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              {source.section_title || "Passage"} · Page {source.page ?? 1} · Score{" "}
              {source.score.toFixed(4)}
            </p>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white text-sm px-2 py-1 rounded border border-slate-700"
          >
            Close
          </button>
        </div>
        <div className="text-xs text-slate-400 font-mono">
          Offsets: {source.char_start}–{source.char_end}
        </div>
        <pre className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200 bg-slate-950 p-4 rounded-lg border border-slate-800 font-sans">
          {source.content}
        </pre>
      </div>
    </div>
  );
}
