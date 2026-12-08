"""Player projections (the first step toward player props).

For each player in next week's games, the projection for a stat is:
    season average (with his current team)  x  opponent adjustment
- Opponent adjustment: how much that defense allows to his position compared
  with the league average, pulled most of the way back toward average so one
  fluky game doesn't swing it too far (25%; 50% for rushing).
Why not weight recent games more? I tested it (weeks 4-12): recent-game
weighting made projections WORSE than the plain season average for every
stat. Week-to-week swings are mostly noise. The opponent adjustment helped a
little, most for rushing yards.
Projections are locked before kickoff (props/week-XX.csv) and graded after the
games against what actually happened, and against a simple season average.
"""
import csv, os, datetime
import predict as P

PROPS_DIR = "props"
STATS = [("QB", "passing_yards", "Pass Yds"), ("RB", "rushing_yards", "Rush Yds"),
         ("WR", "receiving_yards", "Rec Yds"), ("TE", "receiving_yards", "Rec Yds"),
         ("WR", "receptions", "Receptions"), ("TE", "receptions", "Receptions"),
         ("QB", "passing_tds", "Pass TDs")]
WEIGHTS = [0.4, 0.3, 0.2, 0.1]      # last game, 2 games ago, 3 ago, 4 ago
SHRINK = {"Rush Yds": 0.5}           # how much to trust the opponent adjustment
DEFAULT_SHRINK = 0.25

def load_stats(path="player_stats.csv"):
    num = lambda x: 0.0 if x in ("", "NA") else float(x)
    rows = []
    for r in csv.DictReader(open(path)):
        if r["season_type"] != "REG":
            continue
        rows.append({"id": r["player_id"], "name": r["player_display_name"], "pos": r["position"],
                     "team": r["team"], "opp": r["opponent_team"], "week": int(r["week"]),
                     **{c: num(r[c]) for c in ("passing_yards", "attempts", "completions", "passing_tds", "rushing_yards",
                                               "carries", "receiving_yards", "receptions", "targets")}})
    return rows

_RAW = {}
CALIBRATE_FROM = 4          # first week used to learn the correction
MIN_SAMPLES = 30

def project(stats, games, week, min_games=3, calibrate=True):
    """Projections for `week`. With calibrate=True, each stat is scaled by how much
    raw projections overshot in EARLIER weeks only (median of actual / projected),
    so Overs and Unders come out balanced without peeking at the week itself."""
    raw = _raw_project(stats, games, week, min_games)
    if not calibrate:
        return raw
    factors = calibration(stats, games, week)
    out = []
    for p in raw:
        f = factors.get(p["stat"], 1.0)
        out.append(dict(p, proj=p["proj"] * f, calib=f))
    return out

def calibration(stats, games, week):
    ratios = {}
    for wk in range(CALIBRATE_FROM, week):
        actual = {(s["id"], c): s[c] for s in stats if s["week"] == wk for _, c, _ in STATS}
        for p in _raw_project(stats, games, wk):
            a = actual.get((p["id"], p["col"]))
            if a is None or p["proj"] <= 0 or p["season"] < MIN_PROJ[p["stat"]]:
                continue
            ratios.setdefault(p["stat"], []).append(a / p["proj"])
    import statistics
    return {k: statistics.median(v) for k, v in ratios.items() if len(v) >= MIN_SAMPLES}

def _raw_project(stats, games, week, min_games=3):
    key = (id(stats), len(stats), week, min_games)
    if key not in _RAW:
        _RAW[key] = _raw_project_uncached(stats, games, week, min_games)
    return _RAW[key]

def _raw_project_uncached(stats, games, week, min_games=3):
    past = [s for s in stats if s["week"] < week]
    if not past:
        return []
    # who plays whom this week
    opp_of, starter = {}, {}
    for g in games:
        if g["week"] == week:
            opp_of[g["home"]] = g["away"]; opp_of[g["away"]] = g["home"]
            # nflverse's expected starting QB for this game (blank if not known yet)
            if g.get("hqb"): starter[g["home"]] = g["hqb"]
            if g.get("aqb"): starter[g["away"]] = g["aqb"]
    # what each defense allows per game to each position, vs league average
    allowed, team_weeks = {}, {}
    for s in past:
        k = (s["opp"], s["pos"])
        for _, col, _ in STATS:
            allowed[(k, col)] = allowed.get((k, col), 0) + s[col]
        team_weeks.setdefault(s["opp"], set()).add(s["week"])
    def per_game(defense, pos, col):
        n = len(team_weeks.get(defense, ())) or 1
        return allowed.get(((defense, pos), col), 0) / n
    defenses = list(team_weeks)
    league = {(pos, col): sum(per_game(d, pos, col) for d in defenses) / len(defenses)
              for pos, col, _ in STATS}
    # each player's recent games, only for his current team
    by_player = {}
    for s in sorted(past, key=lambda s: s["week"]):
        by_player.setdefault(s["id"], []).append(s)
    last_team_week = {}
    for s in past:
        last_team_week[s["team"]] = max(last_team_week.get(s["team"], 0), s["week"])
    out = []
    for pid, gs in by_player.items():
        cur = gs[-1]
        team = cur["team"]
        if team not in opp_of:
            continue                      # no game this week
        gs = [g for g in gs if g["team"] == team]
        if cur["pos"] == "QB":
            # QBs: project only this week's starter (nflverse's expected starter, or
            # whoever started the team's last game), using only his real starts,
            # since 1-2 throw cameos would drag his average down
            gs = [g for g in gs if g["attempts"] >= QB_MIN_ATT]
            if team in starter:
                if pid != starter[team]:
                    continue
            elif cur["week"] != last_team_week[team] or cur["attempts"] < QB_MIN_ATT:
                continue
            if len(gs) < QB_MIN_STARTS:
                continue
        elif cur["week"] != last_team_week[team] or len(gs) < min_games:
            continue                      # didn't play his team's last game, or too few games
        recent = list(reversed(gs[-4:]))
        w = WEIGHTS[:len(recent)]
        opp = opp_of[team]
        for pos, col, label in STATS:
            if cur["pos"] != pos:
                continue
            form = sum(wi * g[col] for wi, g in zip(w, recent)) / sum(w)
            season = sum(g[col] for g in gs) / len(gs)
            base = league[(pos, col)] or 1
            factor = 1 + SHRINK.get(label, DEFAULT_SHRINK) * (per_game(opp, pos, col) / base - 1)
            out.append({"week": week, "id": pid, "name": cur["name"], "pos": pos, "team": team,
                        "opp": opp, "stat": label, "col": col, "proj": season * factor,
                        "form": form, "season": season, "factor": factor})
    return out

QB_MIN_ATT = 10      # a QB game counts as a start with 10+ pass attempts
QB_MIN_STARTS = 1    # the starter needs at least 1 real start with the team

# keep the props list focused on meaningful roles (QBs: only the starter, so no cutoff)
MIN_PROJ = {"Pass Yds": 0, "Rush Yds": 35, "Rec Yds": 35, "Receptions": 3,
            "Pass TDs": 0, "Completions": 14, "Rush Att": 8}

def lock_path(week):
    return os.path.join(PROPS_DIR, f"week-{week:02d}.csv")

def lock_props(stats, games):
    """Save projections for the earliest week with unplayed games, only for
    teams whose game hasn't kicked off. Saved projections never change."""
    pending = [g for g in games if g["hs"] is None]
    if not pending:
        return None
    week = min(g["week"] for g in pending)
    now = datetime.datetime.now(P.ET)
    open_teams = set()
    for g in games:
        if g["week"] == week and g["hs"] is None and P.kickoff(g) and P.kickoff(g) > now:
            open_teams |= {g["home"], g["away"]}
    path = lock_path(week)
    done = set()
    if os.path.exists(path):
        done = {(r["player_id"], r["stat"]) for r in csv.DictReader(open(path))}
    new = [p for p in project(stats, games, week)
           if p["team"] in open_teams and p["proj"] >= MIN_PROJ[p["stat"]] and (p["id"], p["stat"]) not in done]
    if new:
        os.makedirs(PROPS_DIR, exist_ok=True)
        first = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if first:
                w.writerow(["week", "player_id", "player", "pos", "team", "opp", "stat", "projection", "locked_at"])
            for p in new:
                w.writerow([week, p["id"], p["name"], p["pos"], p["team"], p["opp"], p["stat"],
                            round(p["proj"], 1), now.strftime("%Y-%m-%d %H:%M ET")])
    return week

def load_locked(week):
    path = lock_path(week)
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []

def actual_value(stats, pid, week, stat):
    col = {"Pass Yds": "passing_yards", "Rush Yds": "rushing_yards", "Rec Yds": "receiving_yards",
           "Receptions": "receptions", "Pass TDs": "passing_tds", "Completions": "completions",
           "Rush Att": "carries"}[stat]
    for s in stats:
        if s["id"] == pid and s["week"] == week:
            return s[col]
    return None

def graded(stats, week):
    """Locked projections joined to sportsbook lines and actual results."""
    import odds
    lines = odds.load_lines(week)
    out = []
    for r in load_locked(week):
        proj = float(r["projection"])
        n = odds.norm(r["player"])
        line = lines.get((n, f"{r['team']}@{r['opp']}", r["stat"]), lines.get((n, f"{r['opp']}@{r['team']}", r["stat"])))
        a = actual_value(stats, r["player_id"], week, r["stat"])
        pick = result = None
        if line is not None:
            pick = "Over" if proj > line else "Under"
            if a is not None:
                result = "Push" if a == line else ("✓" if (a > line) == (pick == "Over") else "✗")
        out.append(dict(r, proj=proj, line=line, actual=a, pick=pick, result=result))
    return out

def props_table(stats, week):
    """Locked projections for a week, with the sportsbook line, our pick, and the result."""
    rows = graded(stats, week)
    order = {"Pass Yds": 0, "Pass TDs": 1, "Completions": 2, "Rush Yds": 3, "Rush Att": 4, "Rec Yds": 5, "Receptions": 6}
    rows.sort(key=lambda r: (r["line"] is None, order[r["stat"]], -abs(r["proj"] - (r["line"] or r["proj"]))))
    cols = ["Player", "Team", "Opp", "Stat", "Projection", "Line", "Edge", "Pick", "Actual", "Result"]
    out = []
    for r in rows:
        edge = "—" if r["line"] is None else f"{r['proj'] - r['line']:+.1f}"
        out.append([r["player"], r["team"], r["opp"], r["stat"], f"{r['proj']:g}",
                    "—" if r["line"] is None else f"{r['line']:g}", edge, r["pick"] or "—",
                    "—" if r["actual"] is None else f"{r['actual']:g}", r["result"] or "—"])
    return cols, out

def prop_record(stats, weeks):
    """Over/under record against real sportsbook lines, overall and when the edge is big."""
    rec = {"all": [0, 0, 0], "big": [0, 0, 0]}
    for wk in weeks:
        for r in graded(stats, wk):
            if r["result"] is None:
                continue
            i = {"✓": 0, "✗": 1, "Push": 2}[r["result"]]
            rec["all"][i] += 1
            if abs(r["proj"] - r["line"]) >= 0.1 * r["line"]:
                rec["big"][i] += 1
    pct = lambda x: round(100 * x[0] / (x[0] + x[1]), 1) if x[0] + x[1] else "—"
    rows = [["All prop picks", "-".join(map(str, rec["all"])), pct(rec["all"])],
            ["Big edge (projection 10%+ off the line)", "-".join(map(str, rec["big"])), pct(rec["big"])]]
    return ["Picks vs Sportsbook Lines", "Record", "%"], rows

def backtest(stats, games, start_week=4):
    """How far off the projections are on average (lower is better),
    compared with just using each player's season average."""
    last = max(s["week"] for s in stats)
    err = {}; base = {}; n = {}
    for wk in range(start_week, last + 1):
        actual = {(s["id"], c): s[c] for s in stats if s["week"] == wk for _, c, _ in STATS}
        for p in project(stats, games, wk):
            if p["season"] < MIN_PROJ[p["stat"]] or (p["id"], p["col"]) not in actual:
                continue
            a = actual[(p["id"], p["col"])]
            k = p["stat"]
            err[k] = err.get(k, 0) + abs(p["proj"] - a)
            base[k] = base.get(k, 0) + abs(p["season"] - a)
            n[k] = n.get(k, 0) + 1
    cols = ["Stat", "Projections Tested", "Model Avg Miss", "Season-Avg Miss", "Improvement"]
    rows = []
    for k in ("Pass Yds", "Pass TDs", "Completions", "Rush Yds", "Rush Att", "Rec Yds", "Receptions"):
        if n.get(k):
            m, b = err[k] / n[k], base[k] / n[k]
            rows.append([k, n[k], round(m, 2 if m < 5 else 1), round(b, 2 if b < 5 else 1), f"{100 * (b - m) / b:.1f}%"])
    return cols, rows

if __name__ == "__main__":
    g = P.load_games(); s = load_stats()
    print(backtest(s, g))
    pr = sorted(project(s, g, 13), key=lambda p: -p["proj"])
    for stat in ("Pass Yds", "Rush Yds", "Rec Yds", "Receptions"):
        print(stat, [(p["name"], p["team"], p["opp"], round(p["proj"], 1), round(p["factor"], 2)) for p in pr if p["stat"] == stat][:5])
