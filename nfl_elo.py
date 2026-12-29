"""NFL Elo ratings (538 style), blended 50/50 with the main model in predict.py.

Elo moves after every game, more for bigger wins (with a damper so favorites
running up the score don't count too much), and keeps 90% of each rating into the
next season. Tested in nfl_elo_lab.py: over 12 seasons the blend picked 14 more
winners, and its average miss was smaller in every one of the 12 seasons.

Ratings at the start of a season live in history/nfl_elo_start-YYYY.csv. Every
nightly run also saves history/nfl_elo_end-YYYY.csv (ratings after the latest game),
which becomes next season's start.
"""
import csv, math, os
from collections import defaultdict

K, HFA, CARRY, PER_PT = 25, 70, 0.9, 25
BLEND = 0.5
ALIAS = {"OAK": "LV", "SD": "LAC", "STL": "LA"}     # keep franchises continuous
TYPES = ("REG", "WC", "DIV", "CON", "SB")


def walk(rows, elo):
    """Updates elo in place game by game; returns {(week, home): predicted home margin}."""
    out = {}
    rows = sorted((r for r in rows if r["game_type"] in TYPES), key=lambda r: (r["gameday"], r["gametime"]))
    for r in rows:
        h, a = ALIAS.get(r["home_team"], r["home_team"]), ALIAS.get(r["away_team"], r["away_team"])
        diff = elo[h] - elo[a] + (0 if r["location"] == "Neutral" else HFA)
        out[(int(r["week"]), r["home_team"])] = diff / PER_PT
        if r["home_score"] in ("", "NA", None):
            continue
        m = float(r["home_score"]) - float(r["away_score"])
        exp = 1 / (1 + 10 ** (-diff / 400)); res = 1.0 if m > 0 else 0.0 if m < 0 else 0.5
        mult = math.log(abs(m) + 1) * 2.2 / ((diff if m > 0 else -diff) * 0.001 + 2.2)
        shift = K * mult * (res - exp)
        elo[h] += shift; elo[a] -= shift
    return out


def _read(path):
    return {r["team"]: float(r["elo"]) for r in csv.DictReader(open(path))}


def _write(path, elo):
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["team", "elo"])
        for t in sorted(elo):
            w.writerow([t, round(elo[t], 2)])


def start_ratings(season):
    p = f"history/nfl_elo_start-{season}.csv"
    if os.path.exists(p):
        return _read(p)
    prev = f"history/nfl_elo_end-{season - 1}.csv"
    if os.path.exists(prev):
        elo = {t: 1500 + CARRY * (v - 1500) for t, v in _read(prev).items()}
        _write(p, elo)
        return elo
    return {}


_cache = {}


def margins(season, path="games.csv"):
    """{(week, home): Elo predicted home margin} for the current season ({} if no start file)."""
    if season in _cache:
        return _cache[season]
    start = start_ratings(season)
    if not start:
        _cache[season] = {}
        return {}
    elo = defaultdict(lambda: 1500.0, start)
    out = walk([r for r in csv.DictReader(open(path)) if r.get("season", str(season)) == str(season)], elo)
    _write(f"history/nfl_elo_end-{season}.csv", elo)
    _cache[season] = out
    return out


def current(season=2026):
    """{team: Elo after the latest game}; {} if this season has no ratings."""
    path = f"history/nfl_elo_end-{season}.csv"
    return _read(path) if margins(season) and os.path.exists(path) else {}


def build_start(first=2015, season=2026):
    """One-time: ratings entering `season`, from history/games-YYYY.csv since `first`."""
    elo = defaultdict(lambda: 1500.0)
    for s in range(first, season):
        for t in list(elo):
            elo[t] = 1500 + CARRY * (elo[t] - 1500)
        walk(list(csv.DictReader(open(f"history/games-{s}.csv"))), elo)
    elo = {t: 1500 + CARRY * (v - 1500) for t, v in elo.items()}
    _write(f"history/nfl_elo_start-{season}.csv", elo)
    return elo


if __name__ == "__main__":
    e = build_start()
    print("saved history/nfl_elo_start-2026.csv:", sorted(e.items(), key=lambda kv: -kv[1])[:4])
