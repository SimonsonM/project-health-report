# HTML for people to read, Markdown for pasting into email/Teams/Slack.
from __future__ import annotations

from datetime import date
from html import escape

RAG = {"green": "#9ece6a", "amber": "#f7c948", "red": "#ff5c6c"}


def _d(x: date | None) -> str:
    return x.strftime("%b %d") if x else "—"


def markdown(a: dict, project: str) -> str:
    lines = [f"## {project} status, {a['as_of']:%b %d, %Y}: {a['overall'].upper()}",
             "", a["headline"], "",
             f"Progress {a['earned']:.0f}% vs {a['planned']:.0f}% planned (SPI {a['spi']:.2f}) · "
             f"{a['tasks_done']}/{a['tasks_total']} tasks done", ""]
    for d in a["dimensions"]:
        lines.append(f"- **{d.name}: {d.rag.upper()}**" + (f": {'; '.join(d.reasons)}" if d.reasons else ""))
    nxt = [m for m in a["milestones"] if not m.done][:3]
    if nxt:
        lines += ["", "**Next milestones**"] + [f"- {m.name}: {_d(m.due)}" + (f" (baseline {_d(m.baseline_due)})" if m.due != m.baseline_due else "") for m in nxt]
    top = [r for r in a["raid_open"] if r.type == "risk"][:3]
    if top:
        lines += ["", "**Top risks**"] + [f"- {r.id} ({r.score}) {r.title}. Owner: {r.owner or 'unassigned'}" for r in top]
    if a["overdue"]:
        lines += ["", "**Overdue**"] + [f"- {t.id} {t.name} ({t.owner or 'no owner'}, due {_d(t.due)})" for t in a["overdue"][:8]]
    return "\n".join(lines) + "\n"


def _heatmap(raid) -> str:
    cells = {}
    for r in raid:
        if r.type == "risk":
            cells.setdefault((r.probability, r.impact), []).append(r.id)
    rows = ""
    for p in range(5, 0, -1):
        rows += f"<tr><th>{p}</th>"
        for i in range(1, 6):
            s = p * i
            bg = "#5a1f27" if s >= 15 else "#5a4a1a" if s >= 10 else "#1f3a2a" if s >= 5 else "#1a2130"
            ids = cells.get((p, i), [])
            rows += f"<td style='background:{bg}' title='{escape(', '.join(ids))}'>{len(ids) or ''}</td>"
        rows += "</tr>"
    rows += "<tr><th></th>" + "".join(f"<th>{i}</th>" for i in range(1, 6)) + "</tr>"
    return f"<table class='heat'>{rows}</table><div class='axis'>impact →  ·  ↑ probability</div>"


def html(a: dict, project: str) -> str:
    dims = "".join(
        f"<div class='dim'><div class='dot' style='background:{RAG[d.rag]}'></div><div><b>{d.name}</b>"
        f"<div class='muted'>{escape('; '.join(d.reasons) or 'No issues')}</div></div></div>"
        for d in a["dimensions"])
    ms_rows = ""
    for m in a["milestones"]:
        slip = (m.due - m.baseline_due).days if m.due and m.baseline_due else 0
        state = "done" if m.done else ("missed" if m.due and m.due < a["as_of"] else ("slipping" if slip > 0 else "on plan"))
        col = {"done": "#8b90a0", "missed": RAG["red"], "slipping": RAG["amber"], "on plan": RAG["green"]}[state]
        ms_rows += (f"<tr><td>{escape(m.name)}</td><td>{_d(m.baseline_due)}</td><td>{_d(m.due)}</td>"
                    f"<td>{'+' + str(slip) + 'd' if slip > 0 else ''}</td><td style='color:{col}'>{state}</td></tr>")
    od_rows = "".join(f"<tr><td>{escape(t.id)}</td><td>{escape(t.name)}</td><td>{escape(t.owner or '—')}</td>"
                      f"<td>{_d(t.due)}</td><td>{(a['as_of'] - t.due).days}d</td><td>{t.pct:.0f}%</td></tr>"
                      for t in a["overdue"])
    blk_rows = "".join(f"<tr><td>{escape(t.id)}</td><td>{escape(t.name)}</td><td>waiting on {escape(d)}</td></tr>"
                       for t, d in a["blocked"])
    raid_rows = "".join(
        f"<tr><td>{escape(r.id)}</td><td>{escape(r.type)}</td><td>{escape(r.title)}</td><td>{escape(r.owner or '—')}</td>"
        f"<td>{r.score if r.type == 'risk' else ''}</td><td>{_d(r.due)}</td><td class='muted'>{escape(r.mitigation or '—')}</td></tr>"
        for r in a["raid_open"])
    pct = min(100, a["earned"])
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(project)} · status {a['as_of']}</title>
<style>
body{{margin:0;background:#0f1117;color:#d7dae0;font:14px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:32px 24px}}h1{{font-size:22px;margin:0}}
h2{{font-size:13px;color:#8b90a0;text-transform:uppercase;letter-spacing:.06em;margin:28px 0 10px}}
.muted{{color:#8b90a0;font-size:13px}}
.hero{{display:flex;gap:18px;align-items:center;background:#171a23;border:1px solid #262a36;border-radius:12px;padding:18px 20px;margin-top:18px}}
.badge{{font-weight:700;font-size:15px;color:#111;padding:6px 14px;border-radius:8px;text-transform:uppercase}}
.prog{{flex:1}}.bar{{height:10px;background:#262a36;border-radius:5px;position:relative;margin-top:8px}}
.bar span{{position:absolute;left:0;top:0;bottom:0;background:#7aa2f7;border-radius:5px}}
.bar i{{position:absolute;top:-4px;bottom:-4px;width:2px;background:#d7dae0}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
.dim{{display:flex;gap:12px;background:#171a23;border:1px solid #262a36;border-radius:10px;padding:12px 14px}}
.dot{{width:12px;height:12px;border-radius:50%;margin-top:5px;flex:none}}
table{{width:100%;border-collapse:collapse;font-size:13px}}th,td{{text-align:left;padding:7px 9px;border-bottom:1px solid #262a36}}
th{{color:#8b90a0;font-weight:500}}
.two{{display:grid;grid-template-columns:2fr 1fr;gap:24px;align-items:start}}
.heat td{{width:38px;height:30px;text-align:center;border:2px solid #0f1117;font-weight:600}}.heat th{{border:0;text-align:center;padding:2px}}
.axis{{color:#8b90a0;font-size:12px;margin-top:4px}}
</style></head><body><main>
<h1>{escape(project)}</h1><div class="muted">Status as of {a['as_of']:%A, %B %d, %Y}</div>
<div class="hero"><div class="badge" style="background:{RAG[a['overall']]}">{a['overall']}</div>
<div class="prog"><b>{escape(a['headline'])}</b>
<div class="muted">{a['earned']:.0f}% complete vs {a['planned']:.0f}% planned · SPI {a['spi']:.2f} · {a['tasks_done']}/{a['tasks_total']} tasks done</div>
<div class="bar"><span style="width:{pct:.1f}%"></span><i style="left:{min(100, a['planned']):.1f}%" title="planned"></i></div></div></div>
<h2>Health by area</h2><div class="grid">{dims}</div>
<div class="two"><div><h2>Milestones</h2><table><tr><th>Milestone</th><th>Baseline</th><th>Forecast</th><th>Slip</th><th></th></tr>{ms_rows}</table></div>
<div><h2>Risk heat map (open)</h2>{_heatmap(a['raid_open'])}</div></div>
<h2>Overdue tasks ({len(a['overdue'])})</h2><table><tr><th>ID</th><th>Task</th><th>Owner</th><th>Due</th><th>Late</th><th>Done</th></tr>{od_rows or '<tr><td colspan=6 class=muted>None</td></tr>'}</table>
{'<h2>Blocked by late predecessors</h2><table>' + blk_rows + '</table>' if blk_rows else ''}
<h2>Open RAID items ({len(a['raid_open'])})</h2><table><tr><th>ID</th><th>Type</th><th>Item</th><th>Owner</th><th>Score</th><th>Due</th><th>Mitigation / action</th></tr>{raid_rows}</table>
</main></body></html>"""
