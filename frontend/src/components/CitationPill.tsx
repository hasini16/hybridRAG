import type { CitationItem } from "../types";

export function CitationPill({
  index,
  citation,
  onSelect,
}: {
  index: number;
  citation: CitationItem;
  onSelect: (citation: CitationItem) => void;
}) {
  return (
    <button
      onClick={() => onSelect(citation)}
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 hover:bg-emerald-500/25 transition"
      title={citation.quoted_span}
    >
      <span>[{index}]</span>
      <span className="truncate max-w-[160px]">{citation.title}</span>
      {citation.page ? <span className="text-emerald-400/80">p.{citation.page}</span> : null}
    </button>
  );
}
