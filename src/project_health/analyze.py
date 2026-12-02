# Turns tasks + RAID into a RAG status with reasons. Thresholds are the usual
# PMO rules of thumb; change them in THRESHOLDS rather than in the logic.
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .load import RaidItem, Task

THRESHOLDS = {
    "spi_red": 0.85, "spi_amber": 0.95,     # earned / planned progress
    "slip_amber_days": 5,                    # milestone forecast vs baseline
    "risk_red": 15, "risk_amber": 10,        # probability x impact, 1-5 scales
    "due_soon_days": 7,
}
ORDER = {"green": 0, "amber": 1, "red": 2}


@dataclass
class Dimension:
    name: str
    rag: str = "green"
    reasons: list[str] = field(default_factory=list)

    def flag(self, rag: str, reason: str):
        if ORDER[rag] > ORDER[self.rag]:
            self.rag = rag
        self.reasons.append(reason)


def planned_pct(t: Task, as_of: date) -> float:
    """Where the task should be today if work were spread evenly from start to due."""
    if not t.due:
        return 0.0
    start = t.start or t.due
    if as_of >= t.due:
        return 100.0
    if as_of <= start:
        return 0.0
    return 100.0 * (as_of - start).days / max(1, (t.due - start).days)


def analyze(tasks: list[Task], raid: list[RaidItem], as_of: date) -> dict:
    th = THRESHOLDS
    by_id = {t.id: t for t in tasks}

    # Schedule: effort-weighted earned vs planned, a poor man's SPI.
    work = [t for t in tasks if not t.milestone]
    total = sum(t.effort for t in work) or 1
    earned = sum(t.effort * min(t.pct, 100) for t in work) / total
    planned = sum(t.effort * planned_pct(t, as_of) for t in work) / total
    spi = earned / planned if planned else 1.0

    overdue = [t for t in tasks if not t.done and t.due and t.due < as_of]
    due_soon = [t for t in tasks if not t.done and t.due and as_of <= t.due <= date.fromordinal(as_of.toordinal() + th["due_soon_days"])]
    blocked = [(t, d) for t in tasks if not t.done for d in t.depends_on
               if d in by_id and not by_id[d].done and by_id[d].due and by_id[d].due < as_of]
    unassigned = [t for t in tasks if not t.done and not t.owner]

    sched = Dimension("Schedule")
    if spi < th["spi_red"]:
        sched.flag("red", f"SPI {spi:.2f}: {earned:.0f}% done vs {planned:.0f}% planned")
    elif spi < th["spi_amber"]:
        sched.flag("amber", f"SPI {spi:.2f}: {earned:.0f}% done vs {planned:.0f}% planned")
    if overdue:
        sched.flag("amber" if len(overdue) < 4 else "red", f"{len(overdue)} task(s) past due")
    if blocked:
        n = len({t.id for t, _ in blocked})
        sched.flag("amber", f"{n} task(s) waiting on a late predecessor")

    ms = Dimension("Milestones")
    milestones = sorted([t for t in tasks if t.milestone], key=lambda t: t.due or date.max)
    for m in milestones:
        slip = (m.due - m.baseline_due).days if m.due and m.baseline_due else 0
        if not m.done and m.due and m.due < as_of:
            ms.flag("red", f"{m.name} missed ({m.due})")
        elif not m.done and slip > th["slip_amber_days"]:
            ms.flag("amber", f"{m.name} forecast {slip} days past baseline")

    risk = Dimension("Risks & issues")
    open_raid = [r for r in raid if r.open]
    for r in open_raid:
        late = r.due and r.due < as_of
        if r.type == "risk" and r.score >= th["risk_red"] and (not r.mitigation or late):
            risk.flag("red", f"{r.id} scored {r.score} with {'no mitigation' if not r.mitigation else 'mitigation overdue'}")
        elif r.type == "risk" and r.score >= th["risk_amber"]:
            risk.flag("amber", f"{r.id} high risk ({r.score}): {r.title}")
        elif r.type == "issue" and late:
            risk.flag("amber", f"{r.id} issue past its target date")
        elif r.type == "dependency" and late:
            risk.flag("amber", f"{r.id} external dependency overdue")

    res = Dimension("Resourcing")
    if unassigned:
        res.flag("amber", f"{len(unassigned)} open task(s) with no owner")
    load = {}
    for t in overdue + due_soon:
        if t.owner:
            load[t.owner] = load.get(t.owner, 0) + 1
    for owner, n in load.items():
        if n >= 4:
            res.flag("amber", f"{owner} has {n} tasks overdue or due this week")

    dims = [sched, ms, risk, res]
    overall = max((d.rag for d in dims), key=ORDER.get)
    # Two or more reds is a project in trouble; one amber alone shouldn't scare anyone.
    if sum(d.rag == "red" for d in dims) >= 2:
        headline = "Off track. Needs a recovery plan and sponsor attention."
    elif overall == "red":
        headline = "At risk. One area needs escalation."
    elif overall == "amber":
        headline = "Watch. Manageable within the team, but trending the wrong way."
    else:
        headline = "On track."

    return {
        "as_of": as_of, "overall": overall, "headline": headline, "dimensions": dims,
        "earned": earned, "planned": planned, "spi": spi,
        "tasks_total": len(tasks), "tasks_done": sum(t.done for t in tasks),
        "overdue": sorted(overdue, key=lambda t: t.due), "due_soon": sorted(due_soon, key=lambda t: t.due),
        "blocked": blocked, "unassigned": unassigned, "milestones": milestones,
        "raid_open": sorted(open_raid, key=lambda r: -r.score), "raid_all": raid,
    }
