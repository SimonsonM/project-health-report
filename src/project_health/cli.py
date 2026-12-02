from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .analyze import analyze
from .load import load_raid, load_tasks
from .report import html, markdown


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="project-health",
                                description="RAG status report from a task export and a RAID log.")
    p.add_argument("tasks", type=Path, help="task CSV (Jira, Smartsheet, MS Project, Planner exports work)")
    p.add_argument("--raid", type=Path, help="RAID log CSV")
    p.add_argument("--project", default="Project", help="project name for the report header")
    p.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    p.add_argument("--out", type=Path, default=Path("out"))
    a = p.parse_args(argv)

    r = analyze(load_tasks(a.tasks), load_raid(a.raid), a.as_of)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "status.html").write_text(html(r, a.project), encoding="utf-8")
    md = markdown(r, a.project)
    (a.out / "status.md").write_text(md, encoding="utf-8")
    (a.out / "status.json").write_text(json.dumps({
        "project": a.project, "as_of": str(a.as_of), "overall": r["overall"], "headline": r["headline"],
        "spi": round(r["spi"], 3), "earned_pct": round(r["earned"], 1), "planned_pct": round(r["planned"], 1),
        "dimensions": [{"name": d.name, "rag": d.rag, "reasons": d.reasons} for d in r["dimensions"]],
    }, indent=2))
    print(md)
    print(f"-> {a.out / 'status.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
