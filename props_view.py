"""Visual layout for player props: top-pick cards plus a tabbed list by stat."""
import csv, html

def headshots(path="player_stats.csv"):
    shots = {}
    for r in csv.DictReader(open(path)):
        if r.get("headshot_url") not in (None, "", "NA"):
            shots[r["player_id"]] = r["headshot_url"]
    return shots

STAT_ORDER = ["Pass Yds", "Pass TDs", "Completions", "Rush Yds", "Rush Att", "Rec Yds", "Receptions"]

def _badge(r):
    if r["pick"] is None:
        return '<span class="pk none">No line</span>'
    pct = 100 * (r["proj"] - r["line"]) / r["line"] if r["line"] else 0
    cls = "over" if r["pick"] == "Over" else "under"
    return f'<span class="pk {cls}">{r["pick"].upper()} {pct:+.0f}%</span>'

def _result(r):
    if r["result"] == "✓": return '<span class="res win">✓ Hit</span>'
    if r["result"] == "✗": return '<span class="res loss">✗ Miss</span>'
    if r["result"] == "Push": return '<span class="res push">Push</span>'
    return ""

def props_html(rows, week, logo, shots, top_n=8):
    with_line = [r for r in rows if r["line"]]
    if not rows:
        return ""
    edge = lambda r: abs(r["proj"] - r["line"]) / r["line"]
    top = sorted(with_line, key=edge, reverse=True)[:top_n]
    cards = ""
    for r in top:
        img = shots.get(r["player_id"], "")
        actual = "" if r["actual"] is None else f'<div class="pa">Actual: <b>{r["actual"]:g}</b> {_result(r)}</div>'
        cards += (f'<div class="pcard"><div class="ptop"><img class="phead" src="{img}" alt="" onerror="this.style.visibility=\'hidden\'">'
                  f'<div><div class="pname">{html.escape(r["player"])}</div>'
                  f'<div class="pteam">{logo(r["team"])}{r["team"]} vs {r["opp"]}</div></div></div>'
                  f'<div class="pstat">{r["stat"]}</div>'
                  f'<div class="pnums"><div><span>Line</span><b>{r["line"]:g}</b></div>'
                  f'<div><span>Projection</span><b>{r["proj"]:g}</b></div></div>'
                  f'{_badge(r)}{actual}</div>')
    tabs, panes = "", ""
    for i, stat in enumerate(STAT_ORDER):
        rs = sorted((r for r in rows if r["stat"] == stat),
                    key=lambda r: (r["line"] is None, -(edge(r) if r["line"] else 0)))
        if not rs:
            continue
        tid = f"pp{week}-{i}"
        tabs += f'<button class="ptab{" on" if not tabs else ""}" onclick="ptab(this,\'{tid}\')">{stat}</button>'
        trs = ""
        for r in rs:
            img = shots.get(r["player_id"], "")
            act = "—" if r["actual"] is None else f'{r["actual"]:g}'
            line_txt = "—" if not r["line"] else f'{r["line"]:g}'
            trs += (f'<tr><td><img class="mini" src="{img}" alt="" onerror="this.style.visibility=\'hidden\'">{html.escape(r["player"])}</td>'
                    f'<td>{logo(r["team"])}{r["team"]}</td><td>{line_txt}</td>'
                    f'<td>{r["proj"]:g}</td><td>{_badge(r)}</td><td>{act} {_result(r)}</td></tr>')
        panes += (f'<div class="ppane" id="{tid}" style="display:{"block" if not panes else "none"}">'
                  f'<div class="tbl"><table><tr><th>Player</th><th>Team</th><th>Line</th><th>Proj</th>'
                  f'<th>Pick</th><th>Actual</th></tr>{trs}</table></div></div>')
    hits = sum(r["result"] == "✓" for r in with_line); misses = sum(r["result"] == "✗" for r in with_line)
    rec = f'<span class="prec">This week: {hits}-{misses}</span>' if hits + misses else ""
    return (f'<div class="card"><h2 class="sec">Top Prop Picks {rec}</h2>'
            f'<p class="sub">Biggest gaps between my projection and the DraftKings/FanDuel line. Locked before kickoff.</p>'
            f'<div class="pgrid">{cards}</div></div>'
            f'<div class="card"><h2 class="sec">All Player Projections</h2>'
            f'<div class="ptabs">{tabs}</div>{panes}</div>')
