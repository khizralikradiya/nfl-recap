"""Game predictions with a Simple Rating System (SRS).

Each team's rating = its average point margin, adjusted for how good its
opponents were (and for home-field advantage). Predicted margin for a game:
    home rating - away rating + home-field advantage
Predictions for week N only use games from weeks before N, so the accuracy
numbers are honest (no peeking at results).
"""
import nfl_injuries as NI
import nfl_elo
import versions as VER
import csv, os, datetime
from zoneinfo import ZoneInfo

PICKS_DIR = "picks"
ET = ZoneInfo("America/New_York")

BOOK_NAMES = {"draftkings": "DraftKings", "fanduel": "FanDuel"}

def line_sources(path="sportsbook_lines.csv"):
    """{game_id: (book name, pulled-at datetime)} for lines saved from sportsbooks."""
    if not os.path.exists(path):
        return {}
    out = {}
    for r in csv.DictReader(open(path)):
        when = datetime.datetime.strptime(r["pulled_at"].replace(" ET", ""), "%Y-%m-%d %H:%M").replace(tzinfo=ET)
        out[r["game_id"]] = (BOOK_NAMES.get(r["book"], r["book"]), when)
    return out

def load_epa(path="team_epa.csv"):
    """{(week, team): offensive EPA} from play-by-play (see get_epa.py)."""
    if not os.path.exists(path):
        return {}
    return {(int(r["week"]), r["team"]): float(r["epa"])
            for r in csv.DictReader(open(path)) if r["side"] == "off"}

REG_ONLY = ("REG",)
ALL_GAMES = ("REG", "WC", "DIV", "CON", "SB")
ROUNDS = {"WC": "Wild Card", "DIV": "Divisional Round", "CON": "Conference Championships", "SB": "Super Bowl"}

def week_name(games, week):
    """'Week 12', or the round's name in the playoffs."""
    for g in games:
        if g["week"] == week:
            return ROUNDS.get(g["type"], f"Week {week}")
    return f"Week {week}"

def load_games(path="games.csv", epa_path="team_epa.csv", types=REG_ONLY):
    """types: REG_ONLY, or ALL_GAMES to include the playoffs (weeks 19-22)."""
    rows = []
    src = line_sources()
    epa = load_epa(epa_path)
    for r in csv.DictReader(open(path)):
        if r["game_type"] not in types:
            continue
        num = lambda x: None if x in ("", "NA") else float(x)
        rows.append({"type": r["game_type"], "week": int(r["week"]), "home": r["home_team"], "away": r["away_team"],
                     "hs": num(r["home_score"]), "as": num(r["away_score"]),
                     "spread": num(r["spread_line"]), "total": num(r["total_line"]), "neutral": r["location"] == "Neutral",
                     "gameday": r["gameday"], "gametime": r["gametime"],
                     "line_src": src.get(r["game_id"]), "game_id": r["game_id"],
                     # starting QBs (filled in once a game is played) and weather
                     "hqb": r.get("home_qb_id") or "", "aqb": r.get("away_qb_id") or "",
                     "wind": num(r.get("wind", "")), "temp": num(r.get("temp", "")), "roof": r.get("roof", ""),
                     # EPA margin: home offense EPA minus away offense EPA
                     "epa_m": (epa[(int(r["week"]), r["home_team"])] - epa[(int(r["week"]), r["away_team"])])
                              if (int(r["week"]), r["home_team"]) in epa and (int(r["week"]), r["away_team"]) in epa else None})
    return rows

# Model settings, chosen on 2015-2024 and checked on 2025-2026
# (model_lab.py, model_lab2.py, model_lab3.py). EPA excludes garbage time (get_epa.py).
W_EPA = 0.5          # half points margin, half EPA margin
EPA_SCALE = 0.8      # EPA margins run a bit larger than point margins
QB_PENALTY = 4.0     # points taken off a team starting a backup QB
# Preseason win totals (nfl_prior_lab.py): early in a season, blend the margin with
# one implied by the sportsbooks' preseason win totals, trusting them less each week.
# Helped picks in 9 of 12 seasons and win chances in 11 of 12, but cost picks in
# 2025 and 2026, so it starts with the 2027 season. Add each new season's totals to
# history/win_totals.csv before Week 1.
WT_FROM = 2027       # first season that uses it
WT_PTS = 3.0         # points per win of difference in preseason win totals
WT_GAMES = 6         # weight on the win totals, in games (fades as games are played)
WT_HOME = 2.0        # home edge in the win-total margin
_WT = {}

def win_totals():
    if not _WT and os.path.exists("history/win_totals.csv"):
        for r in csv.DictReader(open("history/win_totals.csv")):
            _WT[(int(r["season"]), r["team"])] = float(r["win_total"])
    return _WT
QB_RECENT = 4        # the usual starter = most starts in the team's last 4 games

def _srs(played, margin_of):
    """Opponent-adjusted ratings from home margins (Simple Rating System)."""
    ms = [(g, margin_of(g)) for g in played]
    ms = [(g, m) for g, m in ms if m is not None]
    if not ms:
        return {}, 0.0
    home = [m for g, m in ms if not g["neutral"]]
    hfa = max(0.0, min(sum(home) / len(home), 4.0)) if home else 0.0   # keep home field sensible
    by_team = {}
    for g, m in ms:
        m -= 0 if g["neutral"] else hfa           # home margin with home field removed
        by_team.setdefault(g["home"], []).append((m, g["away"]))
        by_team.setdefault(g["away"], []).append((-m, g["home"]))
    r = {t: 0.0 for t in by_team}
    for _ in range(200):                          # repeat until ratings settle
        new = {t: sum(m + r[o] for m, o in gs) / len(gs) for t, gs in by_team.items()}
        mean = sum(new.values()) / len(new)
        new = {t: v - mean for t, v in new.items()}
        done = max(abs(new[t] - r[t]) for t in r) < 1e-6
        r = {t: 0.5 * r[t] + 0.5 * new[t] for t in r}   # damping keeps it stable
        if done:
            break
    return r, hfa

def ratings(games, before_week):
    """Team ratings in points: a blend of point-margin and EPA-margin ratings.
    EPA measures how well a team actually played, so it is less noisy than the score."""
    played = [g for g in games if g["week"] < before_week and g["hs"] is not None]
    if not played:
        return {}, 0.0
    rp, hp = _srs(played, lambda g: g["hs"] - g["as"])
    re_, he = _srs(played, lambda g: g.get("epa_m"))
    if not re_:
        return rp, hp
    teams = set(rp) | set(re_)
    r = {t: (1 - W_EPA) * rp.get(t, 0) + W_EPA * EPA_SCALE * re_.get(t, 0) for t in teams}
    return r, (1 - W_EPA) * hp + W_EPA * EPA_SCALE * he

QB_STATUS = "qb_status.csv"   # latest QB statuses, saved by nfl_pregame.py
INJ_PATH = ["injuries.csv"]   # the injury file in use (calibration and the labs point it at past seasons)

def load_injuries(path="injuries.csv"):
    """{(week, player id): report status} from the weekly injury reports."""
    INJ_PATH[0] = path
    if not os.path.exists(path):
        return {}
    out = {}
    for r in csv.DictReader(open(path)):
        try:
            out[(int(r["week"]), r["gsis_id"])] = r.get("report_status") or ""
        except (KeyError, ValueError):
            continue
    if path == "injuries.csv" and os.path.exists(QB_STATUS):    # live only: QB news from just before kickoff
        for r in csv.DictReader(open(QB_STATUS)):
            if r["status"].lower() in ("out", "doubtful", "injured reserve"):
                out[(int(r["week"]), r["gsis_id"])] = "Out"
    return out

def usual_qb(games, team, before_week):
    """The team's current usual starter: most starts in its last QB_RECENT games
    (ties go to the most recent starter), with his start count and all counts."""
    gs = sorted((g for g in games if g["week"] < before_week and g["hs"] is not None
                 and team in (g["home"], g["away"])), key=lambda g: g["week"])[-QB_RECENT:]
    c, last = {}, {}
    for g in gs:
        q = g["hqb"] if g["home"] == team else g["aqb"]
        if q:
            c[q] = c.get(q, 0) + 1
            last[q] = g["week"]
    if not c:
        return None, 0, c
    q = max(c, key=lambda k: (c[k], last[k]))
    return q, c[q], c

def backup_qb(games, g, side, injuries):
    """True if this team is starting (or expected to start) a backup QB.
    Played games use the actual starter. Upcoming games use nflverse's expected
    starter, plus the injury report: a usual starter listed Out or Doubtful means
    the backup is expected to play."""
    team = g[side]
    main, n, counts = usual_qb(games, team, g["week"])
    if not main or n < 3:                          # needs a clear usual starter
        return False
    starter = g["hqb"] if side == "home" else g["aqb"]
    listed_backup = bool(starter) and starter != main and counts.get(starter, 0) < n
    if g["hs"] is not None:                       # played: the actual starter decides
        return listed_backup
    # upcoming: nflverse's expected starter, or the usual starter Out/Doubtful
    return listed_backup or injuries.get((g["week"], main), "") in ("Out", "Doubtful")

def predict(games, week):
    r, hfa = ratings(games, week)
    injuries = load_injuries()
    out = []
    for g in sorted((g for g in games if g["week"] == week), key=lambda g: (g["gameday"], g["gametime"])):
        margin = r.get(g["home"], 0) - r.get(g["away"], 0) + (0 if g["neutral"] else hfa)
        qb = {"home": backup_qb(games, g, "home", injuries), "away": backup_qb(games, g, "away", injuries)}
        margin += (-QB_PENALTY if qb["home"] else 0) + (QB_PENALTY if qb["away"] else 0)
        margin += NI.adjustment(week, g["home"], g["away"], INJ_PATH[0])   # non-QB starters Out/Doubtful
        season = int(g["game_id"][:4]) if g.get("game_id") else 0
        em = nfl_elo.margins(season) if season >= 2026 else {}
        if (week, g["home"]) in em:                      # 50/50 blend with Elo (nfl_elo.py)
            margin = (1 - nfl_elo.BLEND) * margin + nfl_elo.BLEND * em[(week, g["home"])]
        wt = win_totals()
        if season >= WT_FROM and (season, g["home"]) in wt and (season, g["away"]) in wt:
            w = (week - 1) / (week - 1 + WT_GAMES)
            prior = WT_PTS * (wt[(season, g["home"])] - wt[(season, g["away"])]) + (0 if g["neutral"] else WT_HOME)
            margin = w * margin + (1 - w) * prior
        out.append(dict(g, model=margin, backup_qb=qb))
    return out

def kickoff(g):
    try:
        return datetime.datetime.strptime(f"{g['gameday']} {g['gametime']}", "%Y-%m-%d %H:%M").replace(tzinfo=ET)
    except ValueError:
        return None

def lock_path(week):
    return os.path.join(PICKS_DIR, f"week-{week:02d}.csv")

def load_locks(week, full=False):
    """{(away, home): (margin, locked at)}, or the whole saved row with full=True."""
    path = lock_path(week)
    if not os.path.exists(path):
        return {}
    if full:
        return {(r["away"], r["home"]): r for r in csv.DictReader(open(path))}
    return {(r["away"], r["home"]): (float(r["model_margin"]), r["locked_at"])
            for r in csv.DictReader(open(path))}

LOCK_WINDOW = datetime.timedelta(minutes=75)   # inactives come out 90 minutes before kickoff

def pending_week(games):
    """The earliest week with unplayed games, or None."""
    return min((g["week"] for g in games if g["hs"] is None), default=None)

def lock_picks(games):
    """Save the model's picks for games kicking off within the next 75 minutes.
    Only the earliest week with unplayed games is locked, because the ratings for a
    week depend on every result before it. Saved picks are never recalculated."""
    week = pending_week(games)
    if week is None:
        return None
    locks = load_locks(week)
    now = datetime.datetime.now(ET)
    # The pregame job (nfl_pregame.py) rebuilds the page inside this window, right
    # after a last QB check. Always before kickoff.
    new = [p for p in predict(games, week)
           if p["hs"] is None and (p["away"], p["home"]) not in locks
           and kickoff(p) is not None and now < kickoff(p) <= now + LOCK_WINDOW]
    if new:
        os.makedirs(PICKS_DIR, exist_ok=True)
        path = lock_path(week); first = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if first:
                w.writerow(["week", "away", "home", "model_margin", "locked_at", "version"])
            for p in new:
                w.writerow([week, p["away"], p["home"], round(p["model"], 2), now.strftime("%Y-%m-%d %H:%M ET"),
                            VER.current("NFL")])
    return week

def predictions(games, week):
    """Model picks for a week, using the locked pick wherever one was saved."""
    locks = load_locks(week)
    out = []
    for p in predict(games, week):
        key = (p["away"], p["home"])
        if key in locks:
            p["model"], when = locks[key]
            p["status"] = "Locked " + when.split(" ")[0]
        else:
            p["status"] = "Backtested"
        out.append(p)
    return out

def line_text(home, away, margin):
    if margin is None: return "—"
    if round(margin * 2) / 2 == 0: return "Pick'em"
    return f"{home if margin > 0 else away} -{abs(round(margin * 2) / 2):g}"

def grade(p):
    """Returns (model winner right?, vegas favorite right?, model ATS result) or Nones."""
    if p["hs"] is None or p["hs"] == p["as"]:
        return None, None, None
    actual = p["hs"] - p["as"]
    model_ok = (p["model"] > 0) == (actual > 0)
    vegas_ok = None if not p["spread"] else (p["spread"] > 0) == (actual > 0)
    ats = None
    if p["spread"] is not None and abs(p["model"] - p["spread"]) >= 0.5:
        if actual == p["spread"]:
            ats = "P"
        else:
            # model takes the home side if it likes home more than Vegas does
            ats = "W" if (p["model"] > p["spread"]) == (actual > p["spread"]) else "L"
    return model_ok, vegas_ok, ats

def picks_table(games, week):
    cols = ["Matchup", "Model Line", "Vegas Line", "Model Pick", "Final", "Result"]
    rows = []
    for p in predictions(games, week):
        pick = p["home"] if p["model"] > 0 else p["away"]
        final = "—" if p["hs"] is None else f"{p['as']:g} - {p['hs']:g}"
        ok, _, _ = grade(p)
        result = "Upcoming" if p["hs"] is None else ("Tie" if ok is None else ("✓" if ok else "✗"))
        rows.append([f"{p['away']} @ {p['home']}", line_text(p["home"], p["away"], p["model"]),
                     line_text(p["home"], p["away"], p["spread"]), pick, final, result])
    return cols, rows

def accuracy_table(games, start_week=3):
    last = max((g["week"] for g in games if g["hs"] is not None), default=0)
    rec = {k: [0, 0, 0] for k in ("bt", "lk", "vegas", "ats")}
    for wk in range(start_week, last + 1):
        for p in predictions(games, wk):
            ok, vok, ats = grade(p)
            if ok is not None:
                rec["lk" if p["status"] != "Backtested" else "bt"][0 if ok else 1] += 1
            if vok is not None:
                rec["vegas"][0 if vok else 1] += 1
            if ats:
                rec["ats"]["WLP".index(ats)] += 1
    pct = lambda r: round(100 * r[0] / (r[0] + r[1]), 1) if r[0] + r[1] else "—"
    rows = [["Model, locked before kickoff", f"{rec['lk'][0]}-{rec['lk'][1]}", pct(rec["lk"])],
            ["Model, backtested", f"{rec['bt'][0]}-{rec['bt'][1]}", pct(rec["bt"])],
            ["Model, all of the above", f"{rec['bt'][0] + rec['lk'][0]}-{rec['bt'][1] + rec['lk'][1]}",
             pct([rec["bt"][i] + rec["lk"][i] for i in (0, 1)])],
            ["Vegas favorites", f"{rec['vegas'][0]}-{rec['vegas'][1]}", pct(rec["vegas"])],
            ["Model against the spread", "-".join(map(str, rec["ats"])), pct(rec["ats"])]]
    return ["Picking Winners", "Record", "%"], rows

if __name__ == "__main__":
    g = load_games(types=ALL_GAMES)
    print("locked week", lock_picks(g))
    print(accuracy_table(g))
    c, rows = picks_table(g, 13)
    print(c); [print(r) for r in rows]
    r, hfa = ratings(g, 14)
    print("HFA", round(hfa, 2)); print(sorted(((round(v, 1), t) for t, v in r.items()), reverse=True)[:6])
