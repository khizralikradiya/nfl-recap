"""Builds the NBA tab of the site (called from build_page.py).

Picks are locked: the first time the nightly run sees an upcoming game, it saves
the model's pick to nba/picks.csv and never changes it. The season record on the
page is graded only from that file, so it can't be rewritten after the fact.
"""
import csv, html, os, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nba_model as M
import nba_playoffs as PO
sys.path.insert(0, os.path.dirname(HERE))
import scorecard as SC
import versions as VER
import nba_players as PL
import markdown

PICKS = os.path.join(HERE, "picks.csv")
INJURIES = os.path.join(HERE, "data", "injuries.csv")
LOCK_BEFORE = timedelta(minutes=75)   # lock each pick in the last run before tip-off
PICK_FIELDS = ["id", "date", "home", "away", "pick", "prob", "model_line", "vegas_line", "locked_at", "version"]
ET = ZoneInfo("America/New_York")
NAMES = {"ATL": "Hawks", "BOS": "Celtics", "BKN": "Nets", "CHA": "Hornets", "CHI": "Bulls",
         "CLE": "Cavaliers", "DET": "Pistons", "IND": "Pacers", "MIA": "Heat", "MIL": "Bucks",
         "NY": "Knicks", "ORL": "Magic", "PHI": "76ers", "TOR": "Raptors", "WSH": "Wizards",
         "DAL": "Mavericks", "DEN": "Nuggets", "GS": "Warriors", "HOU": "Rockets", "LAC": "Clippers",
         "LAL": "Lakers", "MEM": "Grizzlies", "MIN": "Timberwolves", "NO": "Pelicans", "OKC": "Thunder",
         "PHX": "Suns", "POR": "Trail Blazers", "SA": "Spurs", "SAC": "Kings", "UTAH": "Jazz"}


def logo(t):
    big = f"https://a.espncdn.com/i/teamlogos/nba/500/{t.lower()}.png"
    small = f"https://a.espncdn.com/combiner/i?img=/i/teamlogos/nba/500/{t.lower()}.png&w=80&h=80"
    return f'<img class="logo" src="{small}" alt="" onerror="this.onerror=null;this.src=\'{big}\'">'


def team(t):
    return f"{logo(t)}{t}" if t in NAMES else html.escape(str(t))


TEAM_COLS = {"Team", "Pick", "Winner"}


def cell(c, v):
    if v is None:
        return "—"
    if c in TEAM_COLS:
        return team(v)
    if c == "Game" and " @ " in str(v):
        a, h = str(v).split(" @ ")
        return f"{team(a)} @ {team(h)}"
    return html.escape(str(v))


def fmt_line(home, line):
    """Home-view line (-3.5 = home favored by 3.5) -> 'BOS -3.5'."""
    if line is None:
        return "—"
    if abs(line) < 0.25:
        return "Pick'em"
    return f"{home} {line:+.1f}" if line < 0 else f"{home} +{line:.1f}"


def read_picks():
    if not os.path.exists(PICKS):
        return {}
    return {r["id"]: r for r in csv.DictReader(open(PICKS))}


def read_injuries():
    if not os.path.exists(INJURIES):
        return []
    return list(csv.DictReader(open(INJURIES)))


def lock_picks(games):
    """Lock the pick for every game tipping off within the next 75 minutes.
    The pre-game job runs every 30 minutes, so each pick is made 45-75 minutes
    before tip, after most injury news is out. Never after tip-off."""
    picks = read_picks()
    now = datetime.now(ET)
    stamp = now.strftime("%Y-%m-%d %H:%M ET")
    new = 0
    for g in games:
        if g["completed"] or g["id"] in picks or not g.get("tip"):
            continue
        if not (now < g["tip"] <= now + LOCK_BEFORE):
            continue
        home_fav = g["home_prob"] >= 0.5
        picks[g["id"]] = {"id": g["id"], "date": g["date"], "home": g["home"], "away": g["away"],
                          "pick": g["home"] if home_fav else g["away"],
                          "prob": round(max(g["home_prob"], 1 - g["home_prob"]), 3),
                          "model_line": round(-g["pred_margin"], 1),
                          "vegas_line": "" if M.home_line(g) is None else M.home_line(g),
                          "locked_at": stamp, "version": VER.current("NBA")}
        new += 1
    # ESPN sometimes posts a line late. The pick never looks at the line, so a
    # missing one can be filled in by any later run that's still before tip-off.
    by_id = {g["id"]: g for g in games}
    for pid, p in picks.items():
        g = by_id.get(pid)
        if p["vegas_line"] in ("", None) and g and not g["completed"] and g.get("tip") and now < g["tip"]:
            line = M.home_line(g)
            if line is not None:
                p["vegas_line"] = line
    for p in picks.values():                 # picks from before versions were saved
        p["version"] = VER.of("NBA", p)
    with open(PICKS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PICK_FIELDS)
        w.writeheader()
        w.writerows(sorted(picks.values(), key=lambda r: (r["date"], r["id"])))
    print(f"NBA: locked {new} new pick(s), {len(picks)} total")
    return picks


def graded(games, picks):
    by_id = {g["id"]: g for g in games}
    rows = []
    for p in picks.values():
        g = by_id.get(p["id"])
        if not g or not g["completed"] or g["home_score"] is None:
            continue
        margin = g["home_score"] - g["away_score"]
        winner = g["home"] if margin > 0 else g["away"]
        ats = None
        if p["vegas_line"] not in ("", None):
            line = float(p["vegas_line"])
            res = margin + line                       # >0: home covered
            side = float(p["model_line"]) < line      # model thinks home is better than Vegas does
            ats = "push" if res == 0 else ("W" if (res > 0) == side else "L")
        rows.append({**p, "margin": margin, "winner": winner, "right": winner == p["pick"], "ats": ats,
                     "score": f"{g['away']} {g['away_score']} - {g['home']} {g['home_score']}"})
    return sorted(rows, key=lambda r: r["date"])


def injury_line(g, missing, names, status):
    """'DEN @ UTAH · DEN: Nikola Jokic (Out)' for players who matter, or ''."""
    scale = M.PARAMS["INJ"] / M.PARAMS["ELO_PER_PT"]      # player value -> points
    parts = []
    for side in ("away", "home"):
        lost = missing.get((g["id"], side), [])
        pts = sum(v for v, _, _ in lost) * scale
        if pts < 0.5:                     # under half a point: not worth listing
            continue
        who = ", ".join(f"{html.escape(names.get(pid, ''))} ({html.escape(status.get(pid, ''))})"
                        for v, pid, _ in lost if v * scale >= 0.3 and names.get(pid))
        parts.append(f"{g[side]}: {who}")
    return f"<b>{g['away']} @ {g['home']}</b> · " + " · ".join(parts) if parts else ""


def pct(v, digits=0):
    """Never show 100% or 0% for something that isn't certain."""
    if 0 < v < 0.5 * 10 ** -digits:
        return "<1%" if digits == 0 else f"<{10 ** -digits:g}%"
    if 100 - 0.5 * 10 ** -digits <= v < 100:
        return ">99%" if digits == 0 else f">{100 - 10 ** -digits:g}%"
    return f"{v:.{digits}f}%"


def card(title, inner, note=""):
    sub = f'<p class="sub">{note}</p>' if note else ""
    return f'<div class="card"><h2 class="sec">{title}</h2>{sub}{inner}</div>'


def calibration(games, seasons):
    """How often picks at each confidence level won, on the given seasons."""
    b = {}
    for g in games:
        if g["season"] not in seasons or not g["completed"] or g["home_score"] is None or g["home_score"] == g["away_score"]:
            continue
        p = max(g["home_prob"], 1 - g["home_prob"])
        won = (g["home_prob"] >= 0.5) == (g["home_score"] > g["away_score"])
        k = min(int(p * 10), 9)
        b.setdefault(k, [0, 0, 0.0])
        b[k][0] += 1; b[k][1] += won; b[k][2] += p
    return [(f"{k * 10}-{k * 10 + 10}%", n, f"{100 * e / n:.0f}%", f"{100 * w / n:.0f}%")
            for k, (n, w, e) in sorted(b.items())]


def nba_html(V):
    """Returns {"tonight": html, "standings": html, "model": html}."""
    seasons = [int(f[6:10]) for f in os.listdir(M.DATA) if f.startswith("games-")]
    if not seasons:
        empty = card("NBA", '<p class="empty">NBA data not downloaded yet.</p>')
        return {"tonight": empty, "standings": empty, "model": empty}
    games = M.load()
    injuries = read_injuries()
    try:
        box = PL.load_box()
        short, missing, _ = PL.shortfalls_all(games, box, injuries=injuries)
        prior = PL.roster_priors(games, box)
    except Exception as e:             # no box scores yet: run without injuries or roster ratings
        print("::warning::NBA injury and roster adjustments skipped:", e)
        short, missing, prior = {}, {}, {}
    ratings = M.run(games, short=short, prior=prior)
    import nba_srs
    M.blend_srs(games, nba_srs.predictions(games, **M.SRS_SETTINGS))
    names = {r["player_id"]: r["player"] for r in injuries}
    season = max(seasons)
    cur = [g for g in games if g["season"] == season]
    picks = lock_picks(cur)
    body = ""                # Tonight tab
    stand = ""               # Standings & odds tab
    mdl = ""                 # Model tab

    # Next slate: locked picks, or the live projection until it locks
    today = datetime.now(ET).date().isoformat()
    upcoming = sorted({g["date"] for g in cur if not g["completed"] and g["date"] >= today})
    if upcoming:
        day = upcoming[0]
        rows, inj_lines = [], []
        inj_status = {r["player_id"]: r["status"] for r in injuries}
        for g in sorted([x for x in cur if x["date"] == day and not x["completed"]], key=lambda x: x.get("tip") or 0):
            p = picks.get(g["id"])
            if p:
                pick, prob, mline = p["pick"], float(p["prob"]), float(p["model_line"])
                t = datetime.strptime(p["locked_at"][:16], "%Y-%m-%d %H:%M")
                status = "Locked " + t.strftime("%-I:%M %p")
            elif g.get("tip") and datetime.now(ET) >= g["tip"]:
                rows.append((f"{g['away']} @ {g['home']}", g["tip"].astimezone(ET).strftime("%-I:%M %p"),
                             "—", "—", "—", "—", "—", "Started before a pick locked (not counted)"))
                continue
            else:
                pick = g["home"] if g["home_prob"] >= 0.5 else g["away"]
                prob, mline = max(g["home_prob"], 1 - g["home_prob"]), -g["pred_margin"]
                status = "Updating (locks ~1 hr before tip)"
            tip = g["tip"].astimezone(ET).strftime("%-I:%M %p") if g.get("tip") else ""
            inj_lines.append(injury_line(g, missing, names, inj_status))
            vl = M.home_line(g) if not p else (float(p["vegas_line"]) if p["vegas_line"] != "" else None)
            rows.append((f"{g['away']} @ {g['home']}", tip, pick, f"{prob:.0%}", fmt_line(g["home"], mline),
                         fmt_line(g["home"], vl), status))
        nice = datetime.fromisoformat(day).strftime("%A, %b %-d")
        body += card(f"Picks for {nice}",
                     V.table_html(["Game", "Tip (ET)", "Pick", "Win chance", "My line", "Vegas", "Status"],
                                  rows, cell, limit=15) if rows else '<p class="empty">No games.</p>',
                     "Picks update with the injury report and lock about an hour before tip-off. "
                     "Only locked picks count in the record.")
        inj_lines = [x for x in inj_lines if x]
        body += card("Injuries that move the line",
                     ("<ul class=\"defs\">" + "".join(f"<li>{x}</li>" for x in inj_lines) + "</ul>") if inj_lines
                     else '<p class="empty">No injuries that change tonight\'s lines.</p>',
                     "From ESPN's injury report. Only players whose absence changes my line are listed; "
                     "long-term injuries already show in each team's recent games.")

    # Record
    gr = graded(cur, picks)
    if gr:
        w = sum(r["right"] for r in gr)
        aw = sum(r["ats"] == "W" for r in gr); al = sum(r["ats"] == "L" for r in gr)
        ats = f" · Against the spread {aw}-{al} ({aw / max(aw + al, 1):.0%})" if aw + al else ""
        recent = [(r["date"], r["score"], r["pick"], "✓" if r["right"] else "✗") for r in reversed(gr)]
        summary = f"<b>{w}-{len(gr) - w} picking winners ({w / len(gr):.0%})</b>{ats}. Only picks locked before tip-off count."
        mdl += card("Season record (locked picks)", V.table_html(["Date", "Final", "Pick", "Right?"], recent, cell, limit=15), summary)
        last = max(r["date"] for r in gr)
        lr = [x for x in recent if x[0] == last]
        lw = sum(x[3] == "✓" for x in lr)
        body += card(f"How the picks did ({datetime.fromisoformat(last).strftime('%b %-d')})",
                     V.table_html(["Date", "Final", "Pick", "Right?"], lr, cell, limit=15),
                     f"{lw}-{len(lr) - lw} that night. Season: {summary}")

    # Recap
    rec_dir = os.path.join(HERE, "recaps")
    recs = sorted(f for f in os.listdir(rec_dir) if f.endswith(".md")) if os.path.isdir(rec_dir) else []
    if recs:
        day = recs[-1][:-3]
        nice = datetime.fromisoformat(day).strftime("%b %-d")
        body += card(f"Last night in the NBA ({nice})",
                     f'<div class="recap">{markdown.markdown(open(os.path.join(rec_dir, recs[-1])).read())}</div>',
                     "Written by Gemini from ESPN box scores, then fact-checked by code: every number and player must match the data or it's rewritten.")

    # Power ratings
    rec = PO.standings(games, season)
    order = sorted(M.CONF, key=lambda t: -ratings.get(t, 1500))
    rows = [(i + 1, t, f"{rec[t][0]}-{rec[t][1]}", round(ratings.get(t, 1500)),
             f"{(ratings.get(t, 1500) - 1500) / M.PARAMS['ELO_PER_PT']:+.1f}") for i, t in enumerate(order)]
    stand += card("Power ratings", V.table_html(["Rank", "Team", "Record", "Rating", "vs average team"], rows, cell),
                 "Ratings move after every game, more for bigger wins. 'vs average team' = expected margin on a neutral court.")

    # Playoff odds
    if any(not g["completed"] for g in cur if PO.counts(g)):
        sim = PO.simulate(games, season, ratings, sims=5000)
        tabs = []
        for conf in ("East", "West"):
            rs = sorted([r for r in sim if r["conf"] == conf], key=lambda r: (-r["proj_w"], -r["title"]))
            tabs.append((conf, ["Team", "Record", "Proj. wins", "Top 6", "Play-in", "Playoffs", "Conf. title", "Title"],
                         [(r["team"], f"{r['w']}-{r['l']}", f"{r['proj_w']:.0f}", pct(r["top6"]),
                           pct(r["playin"]), pct(r["playoffs"]), pct(r["conf_title"], 1),
                           pct(r["title"], 1)) for r in rs]))
        stand += V.tabs_card("Playoff and title odds", tabs, "nbapo", cell,
                            "5,000 simulations of the rest of the season, the play-in and every playoff round. Each simulation lets teams get better or worse as the season goes, by about as much as real teams have since 2016.")

    # Model tab: how well it's been tested
    test = {s for s in seasons if 2025 <= s < season}
    if test:
        r = M.score(games, test)
        mdl = card("Tested on seasons it never saw",
                   V.table_html(["Confidence", "Picks", "Expected to win", "Actually won"], calibration(games, test), cell),
                   f"Settings were tuned on 2016-2024, then run on {r['n']:,} games from "
                   f"{min(test) - 1}-{str(min(test))[2:]} to {max(test) - 1}-{str(max(test))[2:]}: "
                   f"<b>{r['acc']:.1%} of winners picked</b>. Picks it called 70-80% likely should win about 75% of the time; "
                   "this table shows they do. Full method on the How it works tab.") + mdl
    if gr:
        mdl = SC.card(SC.nba_rows(gr), V, "nbasc", "Vegas is ESPN's line around the time my pick locked.") + mdl
    return {"tonight": body, "standings": stand, "model": mdl}
