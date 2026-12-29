"""Cleaner weekly layout: one card per game, and tabbed player tables."""
import html
import predict as P
import calibration as CAL

def _line(team_fav, n):
    return "Pick'em" if not n else f"{team_fav} -{abs(n):g}"

def game_card(p, logo):
    a, h = p["away"], p["home"]
    lock_icon = ' <span title="Locked before kickoff">🔒</span>' if p["status"] != "Backtested" else ""
    played = p["hs"] is not None
    model_pick = h if p["model"] > 0 else a
    chance = f' <small class="wp">{100 * CAL.win_prob(p["model"], p["week"]):.0f}%</small>'
    vegas = "—" if p["spread"] is None else _line(h if p["spread"] > 0 else a, p["spread"])
    tags = []
    if played:
        m = p["hs"] - p["as"]
        winner = h if m > 0 else a if m < 0 else None
        if p["spread"] and m and (p["spread"] > 0) != (m > 0):
            tags.append('<span class="tag upset">Upset</span>')
        if abs(m) <= 3 and m:
            tags.append('<span class="tag close">Close</span>')
        if abs(m) >= 21:
            tags.append('<span class="tag blowout">Blowout</span>')
        if p.get("wind") is not None and p["wind"] >= 15 and p.get("roof") in ("outdoors", "open"):
            tags.append(f'<span class="tag windy" title="{p["wind"]:g} mph wind">Windy</span>')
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
                f'<div><span>Total</span>{ou or "—"}</div><div><span>Model</span><b class="{mcls}">{model_txt}</b>{chance}{lock_icon}</div>')
        sc = lambda t, s: f'<div class="gteam{" win" if t == winner else ""}">{logo(t)}<span>{t}</span><b>{s:g}</b></div>'
        top = sc(a, p["as"]) + sc(h, p["hs"])
        status = "Final"
    else:
        total_txt = "—" if p.get("total") is None else f'{p["total"]:g}'
        rows = (f'<div><span>Line</span>{vegas}</div>'
                f'<div><span>Total</span>{total_txt}</div>'
                f'<div><span>Model</span><b>{model_pick}</b>{chance}{lock_icon}</div><div><span>Model line</span>{P.line_text(h, a, p["model"])}</div>')
        top = (f'<div class="gteam">{logo(a)}<span>{a}</span></div>'
               f'<div class="gteam">{logo(h)}<span>{h}</span></div>')
        k = P.kickoff(p)
        status = k.strftime("%a %-I:%M %p ET") if k else "Upcoming"
    src = ""
    if p.get("line_src"):
        book, when = p["line_src"]
        t = when.strftime("%a %-I:%M %p ET")
        k = P.kickoff(p)
        closing = played and k is not None and (k - when).total_seconds() <= 3600
        label = f"{book} closing line, {t}" if closing else f"{book} line as of {t}"
        src = f'<div class="gsrc">{label}</div>'
    return (f'<div class="gcard"><div class="ghead"><span>{status}</span>{"".join(tags)}</div>'
            f'{top}<div class="gmeta">{rows}</div>{src}</div>')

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
            f'<p class="sub">Final score, the Vegas line, and my model\'s pick with its win chance for every game. 🔒 = locked before kickoff.</p>'
            f'<div class="ggrid">{cards}</div></div>')

def table_html(cols, rows, cell, limit=10):
    """A table that shows the first `limit` rows, with a Show all button for the rest."""
    head = "".join(f"<th>{c}</th>" for c in cols)
    body = ""
    for i, r in enumerate(rows):
        cls = ' class="more"' if i >= limit else ""
        body += f"<tr{cls}>" + "".join(f"<td>{cell(c, v)}</td>" for c, v in zip(cols, r)) + "</tr>"
    btn = (f'<button class="showall" onclick="showAll(this)">Show all {len(rows)}</button>'
           if len(rows) > limit else "")
    return f'<div class="tbl"><table><tr>{head}</tr>{body}</table></div>{btn}'

def tabs_card(title, tabs, uid, cell, note=""):
    """tabs: list of (label, cols, rows). cell(col, value) -> html."""
    btns, panes = "", ""
    for i, (label, cols, rows) in enumerate(tabs):
        tid = f"{uid}-{i}"
        btns += f'<button class="ptab{" on" if i == 0 else ""}" onclick="ptab(this,\'{tid}\')">{label}</button>'
        if rows:
            inner = table_html(cols, rows, cell)
        else:
            inner = '<p class="empty">No data for this week.</p>'
        panes += f'<div class="ppane" id="{tid}" style="display:{"block" if i == 0 else "none"}">{inner}</div>'
    sub = f'<p class="sub">{note}</p>' if note else ""
    return f'<div class="card"><h2 class="sec">{title}</h2>{sub}<div class="ptabs">{btns}</div>{panes}</div>'

def disagreements_html(games, week, logo, top=5):
    """Games where the model's line differs most from Vegas, plus how those calls have done this season."""
    preds = [p for p in P.predictions(games, week) if p["spread"] is not None]
    if not preds:
        return ""
    # season record when the model and Vegas differed by 3+ points
    w = l = pu = 0
    last = max((g["week"] for g in games if g["hs"] is not None), default=0)
    for wk in range(3, last + 1):
        for q in P.predictions(games, wk):
            if q["hs"] is None or q["spread"] is None or abs(q["model"] - q["spread"]) < 3:
                continue
            _, _, ats = P.grade(q)
            w += ats == "W"; l += ats == "L"; pu += ats == "P"
    rows = ""
    for p in sorted(preds, key=lambda p: -abs(p["model"] - p["spread"]))[:top]:
        a, h = p["away"], p["home"]
        side = h if p["model"] > p["spread"] else a
        rows += (f'<tr><td>{logo(a)}{a} @ {logo(h)}{h}</td><td>{P.line_text(h, a, p["spread"])}</td>'
                 f'<td>{P.line_text(h, a, p["model"])}</td><td>{abs(p["model"] - p["spread"]):.1f}</td>'
                 f'<td>{logo(side)}{side}</td></tr>')
    rec = f"{w}-{l}" + (f"-{pu}" if pu else "")
    pct = f" ({100 * w / (w + l):.0f}%)" if w + l else ""
    return (f'<div class="card"><h2 class="sec">{P.week_name(games, week)}: where the model disagrees with Vegas</h2>'
            f'<p class="sub">The games where my model\'s line is furthest from the Vegas line, and the side it likes '
            f'against the spread. This season, when the gap was 3+ points, that side went <b>{rec}{pct}</b> against the '
            f'spread. About 52.4% is needed to break even after the sportsbook\'s cut, so treat these as a second '
            f'opinion, not betting advice.</p>'
            f'<div class="tbl"><table><tr><th>Game</th><th>Vegas</th><th>Model</th><th>Gap (pts)</th>'
            f'<th>Model likes</th></tr>{rows}</table></div></div>')
