"""Game predictions with a Simple Rating System (SRS).

Each team's rating = its average point margin, adjusted for how good its
opponents were (and for home-field advantage). Predicted margin for a game:
    home rating - away rating + home-field advantage
Predictions for week N only use games from weeks before N, so the accuracy
numbers are honest (no peeking at results).
"""
import csv

def load_games(path="games.csv"):
    rows = []
    for r in csv.DictReader(open(path)):
        if r["game_type"] != "REG":
            continue
        num = lambda x: None if x in ("", "NA") else float(x)
        rows.append({"week": int(r["week"]), "home": r["home_team"], "away": r["away_team"],
                     "hs": num(r["home_score"]), "as": num(r["away_score"]),
                     "spread": num(r["spread_line"]), "neutral": r["location"] == "Neutral",
                     "gameday": r["gameday"], "gametime": r["gametime"]})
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
    for p in predict(games, week):
        pick = p["home"] if p["model"] > 0 else p["away"]
        final = "—" if p["hs"] is None else f"{p['as']:g} - {p['hs']:g}"
        ok, _, _ = grade(p)
        result = "Upcoming" if p["hs"] is None else ("Tie" if ok is None else ("✓" if ok else "✗"))
        rows.append([f"{p['away']} @ {p['home']}", line_text(p["home"], p["away"], p["model"]),
                     line_text(p["home"], p["away"], p["spread"]), pick, final, result])
    return cols, rows

def accuracy_table(games, start_week=3):
    last = max((g["week"] for g in games if g["hs"] is not None), default=0)
    mw = ml = vw = vl = aw = al = ap = 0
    for wk in range(start_week, last + 1):
        for p in predict(games, wk):
            ok, vok, ats = grade(p)
            if ok is not None:
                mw += ok; ml += not ok
            if vok is not None:
                vw += vok; vl += not vok
            if ats == "W": aw += 1
            elif ats == "L": al += 1
            elif ats == "P": ap += 1
    pct = lambda w, l: round(100 * w / (w + l), 1) if w + l else None
    cols = ["Stat", "Record", "%"]
    rows = [["Model picking winners", f"{mw}-{ml}", pct(mw, ml)],
            ["Vegas favorites picking winners", f"{vw}-{vl}", pct(vw, vl)],
            ["Model against the spread", f"{aw}-{al}-{ap}", pct(aw, al)]]
    return cols, rows

if __name__ == "__main__":
    g = load_games()
    print(accuracy_table(g))
    c, rows = picks_table(g, 13)
    print(c); [print(r) for r in rows]
    r, hfa = ratings(g, 14)
    print("HFA", round(hfa, 2)); print(sorted(((round(v, 1), t) for t, v in r.items()), reverse=True)[:6])
