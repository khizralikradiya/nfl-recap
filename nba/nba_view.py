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
import markdown

PICKS = os.path.join(HERE, "picks.csv")
PICK_FIELDS = ["id", "date", "home", "away", "pick", "prob", "model_line", "vegas_line", "locked_at"]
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


def lock_picks(games):
    """Save a pick for every unplayed game on the next 2 game days that isn't locked yet."""
    picks = read_picks()
    today = datetime.now(ET).date().isoformat()
    days = sorted({g["date"] for g in games if not g["completed"] and g["date"] >= today})[:2]
    now = datetime.now(ET).strftime("%Y-%m-%d %H:%M ET")
    new = 0
    for g in games:
        if g["completed"] or g["id"] in picks or g["date"] not in days:
            continue
        home_fav = g["home_prob"] >= 0.5
        picks[g["id"]] = {"id": g["id"], "date": g["date"], "home": g["home"], "away": g["away"],
                          "pick": g["home"] if home_fav else g["away"],
                          "prob": round(max(g["home_prob"], 1 - g["home_prob"]), 3),
                          "model_line": round(-g["pred_margin"], 1),
                          "vegas_line": "" if M.home_line(g) is None else M.home_line(g),
                          "locked_at": now}
        new += 1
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
        rows.append({**p, "winner": winner, "right": winner == p["pick"], "ats": ats,
                     "score": f"{g['away']} {g['away_score']} - {g['home']} {g['home_score']}"})
    return sorted(rows, key=lambda r: r["date"])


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


def nba_html(V):
    seasons = [int(f[6:10]) for f in os.listdir(M.DATA) if f.startswith("games-")]
    if not seasons:
        return card("NBA", '<p class="empty">NBA data not downloaded yet.</p>')
    games = M.load()
    ratings = M.run(games)
    season = max(seasons)
    cur = [g for g in games if g["season"] == season]
    picks = lock_picks(cur)
    body = ""

    # Next slate
    today = datetime.now(ET).date().isoformat()
    upcoming = sorted({g["date"] for g in cur if not g["completed"] and g["date"] >= today})
    if upcoming:
        day = upcoming[0]
        rows = []
        for g in [x for x in cur if x["date"] == day and not x["completed"]]:
            p = picks.get(g["id"])
            if not p:
                continue
            rows.append((f"{g['away']} @ {g['home']}", p["pick"], f"{float(p['prob']):.0%}",
                         fmt_line(g["home"], float(p["model_line"])),
                         fmt_line(g["home"], float(p["vegas_line"])) if p["vegas_line"] != "" else "—"))
        nice = datetime.fromisoformat(day).strftime("%A, %b %-d")
        body += card(f"Picks for {nice}", V.table_html(["Game", "Pick", "Win chance", "My line", "Vegas"], rows, cell, limit=15)
                     if rows else '<p class="empty">No games.</p>',
                     "Locked before tip-off. My line comes from the ratings below plus home court and rest.")

    # Record
    gr = graded(cur, picks)
    if gr:
        w = sum(r["right"] for r in gr)
        aw = sum(r["ats"] == "W" for r in gr); al = sum(r["ats"] == "L" for r in gr)
        ats = f" · Against the spread {aw}-{al} ({aw / max(aw + al, 1):.0%})" if aw + al else ""
        recent = [(r["date"], r["score"], r["pick"], "✓" if r["right"] else "✗") for r in reversed(gr)]
        body += card("Season record", V.table_html(["Date", "Final", "Pick", "Right?"], recent, cell),
                     f"<b>{w}-{len(gr) - w} picking winners ({w / len(gr):.0%})</b>{ats}. Only picks locked before tip-off count.")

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
    body += card("Power ratings", V.table_html(["Rank", "Team", "Record", "Rating", "vs average team"], rows, cell),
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
        body += V.tabs_card("Playoff and title odds", tabs, "nbapo", cell,
                            "5,000 simulations of the rest of the season, the play-in and every playoff round. Each simulation lets teams get better or worse as the season goes, by about as much as real teams have since 2016.")
    return body
