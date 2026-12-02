# project-health-report

Turns a task export and a RAID log into a weekly status report: an overall red/amber/green, the reasons behind it, slipping milestones, overdue and blocked work, and a risk heat map. You get an HTML page for the steering committee and a Markdown version to paste into email or Teams.

![Status report](docs/status.png)

Most status reports are written by hand on Friday afternoon from whatever the PM remembers, and the RAG is a feeling. This makes the RAG come from the plan. If you disagree with it, that tells you something too: either the plan is out of date or the gut call is wrong.

## Run it

Python 3.11+, no dependencies.

```bash
git clone https://github.com/SimonsonM/project-health-report
cd project-health-report
pip install -e .

project-health sample/tasks.csv --raid sample/raid.csv \
  --project "ERP Implementation" --as-of 2026-12-01
```

You get `out/status.html`, `out/status.md` (shown below), and `out/status.json` for anything downstream.

```
## ERP Implementation status, Dec 01, 2026: RED

Off track. Needs a recovery plan and sponsor attention.

Progress 41% vs 58% planned (SPI 0.70) · 6/23 tasks done

- **Schedule: RED**: SPI 0.70: 41% done vs 58% planned; 4 task(s) past due; 4 task(s) waiting on a late predecessor
- **Milestones: AMBER**: Configuration complete forecast 7 days past baseline; Go-live forecast 7 days past baseline
- **Risks & issues: RED**: R1 scored 16 with mitigation overdue; R2 scored 20 with no mitigation; ...
- **Resourcing: AMBER**: 1 open task(s) with no owner
```

The sample is a made-up ERP rollout at a made-up manufacturer, three months in and quietly slipping. Data cleanup is late, configuration is late, and the finance lead is about to get pulled into year-end close.

## How the RAG is decided

Four areas, each scored separately. The overall is the worst of the four.

| area | red | amber |
|---|---|---|
| Schedule | SPI < 0.85, or 4+ overdue tasks | SPI < 0.95, any overdue task, or work blocked by a late predecessor |
| Milestones | a milestone date has passed without completion | forecast more than 5 days past baseline |
| Risks & issues | a risk scoring ≥ 15 with no mitigation, or a mitigation past due | risk ≥ 10, an issue past its target date, an overdue external dependency |
| Resourcing | — | open tasks with no owner, or one person with 4+ tasks overdue or due this week |

SPI here is effort-weighted percent complete divided by where the plan says you should be today, assuming work spreads evenly between each task's start and due date. It's a simplification of earned value, without the cost side. All of the thresholds are in one dictionary in `analyze.py`.

## Input files

**Tasks.** Column names are matched loosely, so exports from Jira, Smartsheet, MS Project or Planner usually work as-is:

| field | also accepts |
|---|---|
| `id` | Issue key, Task ID, WBS |
| `name` | Summary, Task Name |
| `owner` | Assignee, Resource Names |
| `start`, `due` | Start Date, Finish, Due date |
| `baseline_due` | Baseline Finish (falls back to `due`) |
| `status`, `percent_complete` | % Complete, Progress (0.4 and 40 both work) |
| `milestone` | yes/true, or Type = Milestone |
| `depends_on` | Predecessors, Blocked by (comma or semicolon separated) |
| `effort` | Story Points, Estimate, Work, Hours (defaults to 1) |

Dates can be `2026-12-01`, `12/01/2026`, `01-Dec-2026` or `Dec 01, 2026`.

**RAID log.** Columns: `id, type (risk|assumption|issue|dependency), title, owner, probability (1-5), impact (1-5), status, due, mitigation`.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Limitations

- The schedule math is linear. It doesn't know about weekends, holidays or front-loaded tasks, so very short tasks can look worse than they are.
- No critical path. "Blocked by a late predecessor" is one level deep.
- Predecessor IDs have to match task IDs exactly. MS Project's "12FS+2d" style isn't parsed yet.
- It reports; it doesn't track history. Comparing this week to last week is the next thing I'd add.

MIT licensed.
