"""Helper CLI to expand the golden JSONL dataset from your own Markdown/TXT corpus."""

import argparse
import json
from pathlib import Path
import re


def generate_candidates(corpus_dir: Path, max_per_doc: int = 10) -> list[dict[str, object]]:
    heading_re = re.compile(r"^#{1,3}\s+(.+?)\s*$", re.MULTILINE)
    rows: list[dict[str, object]] = []
    idx = 1

    for path in sorted(corpus_dir.rglob("*")):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        headings = heading_re.findall(text)
        for heading in headings[:max_per_doc]:
            rows.append(
                {
                    "id": f"exp_{idx:03d}",
                    "question": f"What does {path.name} specify about {heading.strip()}?",
                    "expected_doc_ids": [path.name],
                    "expected_spans": [heading.strip()],
                    "reference_answer": f"Review section '{heading.strip()}' in {path.name} and refine this answer.",
                    "unanswerable": False,
                }
            )
            idx += 1
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate draft golden QA entries from local docs.")
    parser.add_argument("--corpus", required=True, help="Directory containing .md or .txt files")
    parser.add_argument("--output", default="evals/expanded_dataset.jsonl")
    parser.add_argument("--max-per-doc", type=int, default=10)
    args = parser.parse_args()

    rows = generate_candidates(Path(args.corpus), max_per_doc=args.max_per_doc)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    print(f"Generated {len(rows)} draft golden QA items in {out}")


if __name__ == "__main__":
    main()
