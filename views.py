"""Cleaner weekly layout: one card per game, and tabbed player tables."""
import html
import predict as P

def _line(team_fav, n):
    return "Pick'em" if not n else f"{team_fav} -{abs(n):g}"

def game_card(p, logo):
    a, h = p["away"], p["home"]
    played = p["hs"] is not None
    model_pick = h if p["model"] > 0 else a
    vegas = "—" if p["spread"] is None else _line(h if p["spread"] > 0 else a, p["spread"])
    tags = []
    if played:
        m = p["hs"] - p["as"]
        winner = h if m > 0 else a if m < 0 else None
        if p["spread"] and m and (p["spread"] > 0) != (m > 0):
            tags.append('<span class="tag upset">UPSET</span>')
        if abs(m) <= 3 and m:
            tags.append('<span class="tag close">CLOSE</span>')
        if abs(m) >= 21:
            tags.append('<span class="tag blowout">BLOWOUT</span>')
        ok, _, _ = P.grade(p)
        covered = None
        if p["spread"] is not None:
            covered = "Push" if m == p["spread"] else (h if m > p["spread"] else a)
        ou = ""
        if p.get("total") is not None:
            tot = p["hs"] + p["as"]
            ou = "Over" if tot > p["total"] else "Under" if tot < p["total"] else "Push"
            ou = f'{ou} {p["total"]:g}'
        model_txt = f'{model_pick} {"✓" if ok else "✗" if ok is False else ""}'
        mcls = "ok" if ok else "bad" if ok is False else ""
        rows = (f'<div><span>Line</span>{vegas}</div><div><span>Covered</span>{covered or "—"}</div>'
                f'<div><span>Total</span>{ou or "—"}</div><div><span>Model</span><b class="{mcls}">{model_txt}</b></div>')
        sc = lambda t, s: f'<div class="gteam{" win" if t == winner else ""}">{logo(t)}<span>{t}</span><b>{s:g}</b></div>'
        top = sc(a, p["as"]) + sc(h, p["hs"])
        status = "Final"
    else:
        total_txt = "—" if p.get("total") is None else f'{p["total"]:g}'
        rows = (f'<div><span>Line</span>{vegas}</div>'
                f'<div><span>Total</span>{total_txt}</div>'
                f'<div><span>Model</span><b>{model_pick}</b></div><div><span>Model line</span>{P.line_text(h, a, p["model"])}</div>')
        top = (f'<div class="gteam">{logo(a)}<span>{a}</span></div>'
               f'<div class="gteam">{logo(h)}<span>{h}</span></div>')
        k = P.kickoff(p)
        status = k.strftime("%a %-I:%M %p ET") if k else "Upcoming"
    lock = "🔒 " if p["status"] != "Backtested" else ""
    return (f'<div class="gcard"><div class="ghead"><span>{status}</span>{"".join(tags)}</div>'
            f'{top}<div class="gmeta">{rows}</div>'
            f'<div class="gfoot">{lock}Model pick {p["status"].lower()}</div></div>')

def games_html(games, week, logo):
    preds = P.predictions(games, week)
    if not preds:
        return ""
    played = [p for p in preds if p["hs"] is not None]
    rec = ""
    if played:
        w = sum(1 for p in played if P.grade(p)[0]); l = sum(1 for p in played if P.grade(p)[0] is False)
        rec = f'<span class="prec">Model this week: {w}-{l}</span>'
    cards = "".join(game_card(p, logo) for p in preds)
    return (f'<div class="card"><h2 class="sec">Games {rec}</h2>'
            f'<p class="sub">Final score, the Vegas line, and my model\'s pick for every game. 🔒 = locked before kickoff.</p>'
            f'<div class="ggrid">{cards}</div></div>')

def tabs_card(title, tabs, uid, cell):
    """tabs: list of (label, cols, rows). cell(col, value) -> html."""
    btns, panes = "", ""
    for i, (label, cols, rows) in enumerate(tabs):
        tid = f"{uid}-{i}"
        btns += f'<button class="ptab{" on" if i == 0 else ""}" onclick="ptab(this,\'{tid}\')">{label}</button>'
        if rows:
            head = "".join(f"<th>{c}</th>" for c in cols)
            body = "".join("<tr>" + "".join(f"<td>{cell(c, v)}</td>" for c, v in zip(cols, r)) + "</tr>" for r in rows)
            inner = f'<div class="tbl"><table><tr>{head}</tr>{body}</table></div>'
        else:
            inner = '<p class="empty">No data for this week.</p>'
        panes += f'<div class="ppane" id="{tid}" style="display:{"block" if i == 0 else "none"}">{inner}</div>'
    return f'<div class="card"><h2 class="sec">{title}</h2><div class="ptabs">{btns}</div>{panes}</div>'
