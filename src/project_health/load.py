# Reads a task export and a RAID log. Column names vary by tool, so each field
# accepts a few aliases (Jira, Smartsheet, MS Project / Planner exports).
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

TASK_ALIASES = {
    "id": ["id", "key", "issue key", "task id", "wbs"],
    "name": ["name", "summary", "task name", "title"],
    "owner": ["owner", "assignee", "assigned to", "resource names"],
    "start": ["start", "start date", "planned start"],
    "due": ["due", "due date", "finish", "end date", "planned finish"],
    "baseline_due": ["baseline_due", "baseline finish", "baseline due", "original due"],
    "status": ["status", "state"],
    "pct": ["percent_complete", "% complete", "progress", "pct"],
    "milestone": ["milestone", "type", "issue type"],
    "depends_on": ["depends_on", "predecessors", "blocked by"],
    "effort": ["effort", "estimate", "story points", "work", "hours"],
}
RAID_ALIASES = {
    "id": ["id", "key"],
    "type": ["type", "category"],
    "title": ["title", "description", "summary"],
    "owner": ["owner", "assignee"],
    "probability": ["probability", "likelihood"],
    "impact": ["impact", "severity"],
    "status": ["status", "state"],
    "due": ["due", "due date", "target date"],
    "mitigation": ["mitigation", "response", "action"],
}
DONE = {"done", "complete", "completed", "closed", "resolved"}


def _date(v: str) -> date | None:
    v = (v or "").strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d-%b-%Y", "%b %d, %Y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            pass
    return None


def _num(v: str, default: float = 0.0) -> float:
    try:
        return float(str(v).strip().rstrip("%") or default)
    except ValueError:
        return default


def _rows(path: Path, aliases: dict[str, list[str]]) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        lower = {h.strip().lower(): h for h in reader.fieldnames or []}
        colmap = {k: next((lower[a] for a in al if a in lower), None) for k, al in aliases.items()}
        return [{k: (r[c] or "").strip() if c else "" for k, c in colmap.items()} for r in reader]


@dataclass
class Task:
    id: str
    name: str
    owner: str
    start: date | None
    due: date | None
    baseline_due: date | None
    status: str
    pct: float  # 0-100
    milestone: bool
    depends_on: list[str] = field(default_factory=list)
    effort: float = 1.0

    @property
    def done(self) -> bool:
        return self.status.lower() in DONE or self.pct >= 100


@dataclass
class RaidItem:
    id: str
    type: str  # risk | assumption | issue | dependency
    title: str
    owner: str
    probability: int
    impact: int
    status: str
    due: date | None
    mitigation: str

    @property
    def open(self) -> bool:
        return self.status.lower() not in DONE

    @property
    def score(self) -> int:
        return self.probability * self.impact


def load_tasks(path: Path) -> list[Task]:
    out = []
    for r in _rows(path, TASK_ALIASES):
        pct = _num(r["pct"])
        if 0 < pct <= 1 and "." in r["pct"]:  # some tools export 0.4 instead of 40
            pct *= 100
        out.append(Task(
            r["id"], r["name"], r["owner"], _date(r["start"]), _date(r["due"]),
            _date(r["baseline_due"]) or _date(r["due"]), r["status"] or "Not Started", pct,
            r["milestone"].lower() in {"yes", "true", "1", "milestone"},
            [d.strip() for d in r["depends_on"].replace(";", ",").split(",") if d.strip()],
            _num(r["effort"], 1.0) or 1.0,
        ))
    return out


def load_raid(path: Path | None) -> list[RaidItem]:
    if not path:
        return []
    return [
        RaidItem(r["id"], r["type"].lower() or "risk", r["title"], r["owner"],
                 int(_num(r["probability"], 3)), int(_num(r["impact"], 3)), r["status"] or "Open",
                 _date(r["due"]), r["mitigation"])
        for r in _rows(path, RAID_ALIASES)
    ]
