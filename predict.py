"""Game predictions with a Simple Rating System (SRS).

Each team's rating = its average point margin, adjusted for how good its
opponents were (and for home-field advantage). Predicted margin for a game:
    home rating - away rating + home-field advantage
Predictions for week N only use games from weeks before N, so the accuracy
numbers are honest (no peeking at results).
"""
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

def load_games(path="games.csv"):
    rows = []
    src = line_sources()
    for r in csv.DictReader(open(path)):
        if r["game_type"] != "REG":
            continue
        num = lambda x: None if x in ("", "NA") else float(x)
        rows.append({"week": int(r["week"]), "home": r["home_team"], "away": r["away_team"],
                     "hs": num(r["home_score"]), "as": num(r["away_score"]),
                     "spread": num(r["spread_line"]), "total": num(r["total_line"]), "neutral": r["location"] == "Neutral",
                     "gameday": r["gameday"], "gametime": r["gametime"],
                     "line_src": src.get(r["game_id"])})
    return rows

def ratings(games, before_week):
    played = [g for g in games if g["week"] < before_week and g["hs"] is not None]
    if not played:
        return {}, 0.0
    home = [g["hs"] - g["as"] for g in played if not g["neutral"]]
    hfa = sum(home) / len(home) if home else 0.0
    hfa = max(0.0, min(hfa, 4.0))           # keep home field in a sensible range
    games_by_team = {}
    for g in played:
        adj = 0 if g["neutral"] else hfa
        m = g["hs"] - g["as"] - adj           # home margin with home field removed
        games_by_team.setdefault(g["home"], []).append((m, g["away"]))
        games_by_team.setdefault(g["away"], []).append((-m, g["home"]))
    r = {t: 0.0 for t in games_by_team}
    for _ in range(200):                      # repeat until ratings settle
        new = {t: sum(m + r[o] for m, o in gs) / len(gs) for t, gs in games_by_team.items()}
        mean = sum(new.values()) / len(new)
        new = {t: v - mean for t, v in new.items()}
        done = max(abs(new[t] - r[t]) for t in r) < 1e-6
        r = {t: 0.5 * r[t] + 0.5 * new[t] for t in r}   # damping keeps it stable
        if done:
            break
    return r, hfa

def predict(games, week):
    r, hfa = ratings(games, week)
    out = []
    for g in sorted((g for g in games if g["week"] == week), key=lambda g: (g["gameday"], g["gametime"])):
        margin = r.get(g["home"], 0) - r.get(g["away"], 0) + (0 if g["neutral"] else hfa)
        out.append(dict(g, model=margin))
    return out

def kickoff(g):
    try:
        return datetime.datetime.strptime(f"{g['gameday']} {g['gametime']}", "%Y-%m-%d %H:%M").replace(tzinfo=ET)
    except ValueError:
        return None

def lock_path(week):
    return os.path.join(PICKS_DIR, f"week-{week:02d}.csv")

def load_locks(week):
    path = lock_path(week)
    if not os.path.exists(path):
        return {}
    return {(r["away"], r["home"]): (float(r["model_margin"]), r["locked_at"])
            for r in csv.DictReader(open(path))}

def lock_picks(games):
    """Save the model's picks for the next week's games that haven't kicked off.
    Only the earliest week with unplayed games is locked, because the ratings for a
    week depend on every result before it. Saved picks are never recalculated."""
    pending = [g for g in games if g["hs"] is None]
    if not pending:
        return None
    week = min(g["week"] for g in pending)
    locks = load_locks(week)
    now = datetime.datetime.now(ET)
    new = [p for p in predict(games, week)
           if p["hs"] is None and (p["away"], p["home"]) not in locks
           and kickoff(p) is not None and kickoff(p) > now]
    if new:
        os.makedirs(PICKS_DIR, exist_ok=True)
        path = lock_path(week); first = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if first:
                w.writerow(["week", "away", "home", "model_margin", "locked_at"])
            for p in new:
                w.writerow([week, p["away"], p["home"], round(p["model"], 2), now.strftime("%Y-%m-%d %H:%M ET")])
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
            ["Vegas favorites", f"{rec['vegas'][0]}-{rec['vegas'][1]}", pct(rec["vegas"])],
            ["Model against the spread", "-".join(map(str, rec["ats"])), pct(rec["ats"])]]
    return ["Picking Winners", "Record", "%"], rows

if __name__ == "__main__":
    g = load_games()
    print("locked week", lock_picks(g))
    print(accuracy_table(g))
    c, rows = picks_table(g, 13)
    print(c); [print(r) for r in rows]
    r, hfa = ratings(g, 14)
    print("HFA", round(hfa, 2)); print(sorted(((round(v, 1), t) for t, v in r.items()), reverse=True)[:6])
