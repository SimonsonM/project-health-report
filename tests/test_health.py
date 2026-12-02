from datetime import date
from pathlib import Path

from project_health.analyze import analyze, planned_pct
from project_health.load import RaidItem, Task, load_raid, load_tasks

SAMPLE = Path(__file__).parent.parent / "sample"
AS_OF = date(2026, 12, 1)


def task(id, due, pct=0, start=None, status="In Progress", **kw):
    return Task(id, f"Task {id}", kw.get("owner", "Pat"), start, due, kw.get("baseline", due), status, pct,
                kw.get("milestone", False), kw.get("deps", []), kw.get("effort", 1))


def test_planned_pct_is_linear_between_start_and_due():
    t = task("A", date(2026, 12, 11), start=date(2026, 12, 1))
    assert planned_pct(t, date(2026, 12, 6)) == 50
    assert planned_pct(t, date(2026, 11, 1)) == 0
    assert planned_pct(t, date(2027, 1, 1)) == 100


def test_on_track_project_is_green():
    tasks = [task("A", date(2026, 12, 11), pct=50, start=date(2026, 12, 1))]
    r = analyze(tasks, [], date(2026, 12, 6))
    assert r["overall"] == "green" and round(r["spi"], 2) == 1.0


def test_behind_schedule_goes_red():
    tasks = [task("A", date(2026, 12, 11), pct=10, start=date(2026, 12, 1))]
    r = analyze(tasks, [], date(2026, 12, 6))
    assert r["dimensions"][0].rag == "red"


def test_missed_milestone_is_red_but_done_milestone_isnt_flagged_for_slip():
    ms = [task("M1", date(2026, 11, 20), milestone=True),
          task("M2", date(2026, 10, 10), baseline=date(2026, 10, 1), milestone=True, status="Done", pct=100)]
    dim = analyze(ms, [], AS_OF)["dimensions"][1]
    assert dim.rag == "red" and len(dim.reasons) == 1


def test_unmitigated_high_risk_is_red():
    raid = [RaidItem("R1", "risk", "x", "Pat", 4, 5, "Open", None, "")]
    assert analyze([], raid, AS_OF)["dimensions"][2].rag == "red"


def test_closed_raid_items_are_ignored():
    raid = [RaidItem("R1", "risk", "x", "Pat", 5, 5, "Closed", None, "")]
    assert analyze([], raid, AS_OF)["overall"] == "green"


def test_blocked_by_late_predecessor():
    tasks = [task("A", date(2026, 11, 20)), task("B", date(2026, 12, 20), deps=["A"])]
    r = analyze(tasks, [], AS_OF)
    assert [t.id for t, _ in r["blocked"]] == ["B"]


def test_jira_style_headers(tmp_path):
    f = tmp_path / "jira.csv"
    f.write_text("Issue key,Summary,Assignee,Status,Due date,Story Points\n"
                 "ERP-1,Configure GL,Sam,Done,11/20/2026,5\nERP-2,Load vendors,,To Do,12/15/2026,3\n")
    tasks = load_tasks(f)
    assert [t.id for t in tasks] == ["ERP-1", "ERP-2"]
    assert tasks[0].done and tasks[0].due == date(2026, 11, 20) and tasks[1].effort == 3


def test_sample_project_is_red():
    r = analyze(load_tasks(SAMPLE / "tasks.csv"), load_raid(SAMPLE / "raid.csv"), AS_OF)
    assert r["overall"] == "red"
    assert {t.id for t in r["overdue"]} == {"T07", "T08", "T09", "T10"}
