"""Gather every summary.csv under experiments/results into one Markdown file,
ALL_RESULTS.md, so all experiment results can be read (or shared) in one place.

Usage: python experiments/collect_results.py
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def fmt(value: str) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return value or "—"
    return f"{number:.4f}"


def main():
    files = sorted(RESULTS.rglob("summary.csv"))
    if not files:
        print("No results yet.")
        return 1
    lines = ["# All experiment results", ""]
    for path in files:
        with open(path, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if not rows:
            continue
        cols = list(rows[0])
        lines += [f"## {path.parent.relative_to(RESULTS).as_posix()}", "",
                  "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        lines += ["| " + " | ".join(fmt(r[c]) for c in cols) + " |" for r in rows]
        lines.append("")
    out = RESULTS / "ALL_RESULTS.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Collected {len(files)} result tables into {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
