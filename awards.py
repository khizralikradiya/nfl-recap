"""Award races: who leads each major award right now, by a simple stated formula.

These are not betting odds or voter predictions, just transparent scores
from this season's stats (regular season only):

  MVP     QBs: total EPA (passing + rushing) per game, plus team win %
  OPOY    non-QBs: yards from scrimmage + 20 per scrimmage TD
  DPOY    2 per sack, 3 per INT, 2 per forced fumble, 1 per TFL,
          0.5 per QB hit, 0.5 per pass defended, 6 per defensive TD
  OROY    rookies on offense: PPR fantasy points
  DROY    rookies on defense: the DPOY score
  Coach   biggest jump in win % from last season (ties: current win %)
"""
import csv, os
from collections import defaultdict

DEF_POS = {"DL", "LB", "DB"}

def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0

def records(path):
    """{team: [wins, losses, ties]} from a schedule file (regular season, played games)."""
    rec = defaultdict(lambda: [0, 0, 0])
    if not os.path.exists(path):
        return rec
    for g in csv.DictReader(open(path)):
        if g["game_type"] != "REG" or g["home_score"] in ("", "NA"):
            continue
        m = num(g["home_score"]) - num(g["away_score"])
        rec[g["home_team"]][0 if m > 0 else 1 if m < 0 else 2] += 1
        rec[g["away_team"]][0 if m < 0 else 1 if m > 0 else 2] += 1
    return rec

def pct(r):
    n = sum(r)
    return (r[0] + 0.5 * r[2]) / n if n else 0.0

def rec_txt(r):
    return "-".join(str(x) for x in (r if r[2] else r[:2]))

def rookies(path="rosters.csv"):
    """Set of rookie player ids, or None if the roster file isn't there."""
    if not os.path.exists(path):
        return None
    out = set()
    for r in csv.DictReader(open(path)):
        exp = r.get("years_exp", "")
        if exp in ("0", "0.0") or (r.get("rookie_year") and r.get("rookie_year") == r.get("season")):
            if r.get("gsis_id"):
                out.add(r["gsis_id"])
    return out

def season_totals(path="player_stats.csv"):
    tot = {}
    for r in csv.DictReader(open(path)):
        if r.get("season_type") != "REG":
            continue
        p = tot.setdefault(r["player_id"], {"name": r["player_display_name"], "pos": r["position"],
                                             "group": r["position_group"], "games": 0, "s": defaultdict(float)})
        p["team"] = r["team"]                      # latest team
        p["games"] += 1
        for k, v in r.items():
            if k.startswith(("passing_", "rushing_", "receiving_", "def_", "fantasy_", "carries", "receptions",
                             "attempts", "completions", "targets")):
                p["s"][k] += num(v)
    return tot

def dpoy_score(s):
    return (2 * s["def_sacks"] + 3 * s["def_interceptions"] + 2 * s["def_fumbles_forced"]
            + s["def_tackles_for_loss"] + 0.5 * s["def_qb_hits"] + 0.5 * s["def_pass_defended"] + 6 * s["def_tds"])

def races(stats_path="player_stats.csv", games_path="games.csv", last_path="games_last.csv", roster_path="rosters.csv"):
    """[(label, cols, rows)] for each award, top 10."""
    tot = season_totals(stats_path)
    rec, last = records(games_path), records(last_path)
    team_games = {t: sum(r) for t, r in rec.items()}
    rk = rookies(roster_path)
    out = []

    # MVP: QBs who started most of their team's games
    qbs = []
    for pid, p in tot.items():
        s = p["s"]
        if p["pos"] != "QB" or s["attempts"] < 20 * 0.6 * team_games.get(p["team"], 0) or p["games"] == 0:
            continue
        epa_g = (s["passing_epa"] + s["rushing_epa"]) / p["games"]
        qbs.append((epa_g + 20 * (pct(rec[p["team"]]) - 0.5), p, epa_g))
    qbs.sort(key=lambda x: -x[0])
    out.append(("MVP", ["Player", "Team", "Team Record", "EPA / Game", "Pass Yds", "Pass TD", "INT", "Score"],
                [[p["name"], p["team"], rec_txt(rec[p["team"]]), f"{e:.1f}", int(p["s"]["passing_yards"]),
                  int(p["s"]["passing_tds"]), int(p["s"]["passing_interceptions"]), f"{sc:.1f}"] for sc, p, e in qbs[:10]]))

    def scrim(s):
        return s["rushing_yards"] + s["receiving_yards"], s["rushing_tds"] + s["receiving_tds"]
    off = [(y + 20 * td, p, y, td) for p in tot.values() if p["pos"] in ("RB", "WR", "TE", "FB")
           for y, td in [scrim(p["s"])]]
    off.sort(key=lambda x: -x[0])
    out.append(("Offensive POY", ["Player", "Pos", "Team", "Scrimmage Yds", "TD", "Score"],
                [[p["name"], p["pos"], p["team"], int(y), int(td), int(sc)] for sc, p, y, td in off[:10]]))

    dfn = [(dpoy_score(p["s"]), p) for p in tot.values() if p["group"] in DEF_POS]
    dfn.sort(key=lambda x: -x[0])
    dcols = ["Player", "Pos", "Team", "Sacks", "INT", "FF", "TFL", "Score"]
    drow = lambda sc, p: [p["name"], p["pos"], p["team"], f"{p['s']['def_sacks']:g}", int(p["s"]["def_interceptions"]),
                          int(p["s"]["def_fumbles_forced"]), int(p["s"]["def_tackles_for_loss"]), f"{sc:.1f}"]
    out.append(("Defensive POY", dcols, [drow(sc, p) for sc, p in dfn[:10]]))

    if rk is not None:
        ids = {id(p): pid for pid, p in tot.items()}
        oroy = sorted((p for pid, p in tot.items() if pid in rk and p["group"] not in DEF_POS and p["pos"] != "K"
                       and p["pos"] != "P"), key=lambda p: -p["s"]["fantasy_points_ppr"])
        out.append(("Offensive ROY", ["Player", "Pos", "Team", "Pass Yds", "Scrimmage Yds", "Total TD", "PPR Pts"],
                    [[p["name"], p["pos"], p["team"], int(p["s"]["passing_yards"]), int(sum(scrim(p["s"])[:1])),
                      int(p["s"]["passing_tds"] + scrim(p["s"])[1]), f"{p['s']['fantasy_points_ppr']:.1f}"] for p in oroy[:10]]))
        droy = [(sc, p) for sc, p in dfn if ids[id(p)] in rk]
        out.append(("Defensive ROY", dcols, [drow(sc, p) for sc, p in droy[:10]]))

    coach = {}
    for g in csv.DictReader(open(games_path)):
        if g["game_type"] == "REG" and g["home_score"] not in ("", "NA"):
            coach[g["home_team"]] = g.get("home_coach", ""); coach[g["away_team"]] = g.get("away_coach", "")
    if last:
        rows = sorted(rec, key=lambda t: (-(pct(rec[t]) - pct(last[t])), -pct(rec[t])))
        out.append(("Coach", ["Coach", "Team", "Record", "Last Season", "Win % Change"],
                    [[coach.get(t, ""), t, rec_txt(rec[t]), rec_txt(last[t]), f"{100 * (pct(rec[t]) - pct(last[t])):+.0f}"]
                     for t in rows[:10]]))
    return out

if __name__ == "__main__":
    for label, cols, rows in races():
        print("\n" + label, cols)
        for r in rows[:5]:
            print("  ", r)
