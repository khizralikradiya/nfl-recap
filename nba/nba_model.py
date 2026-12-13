"""NBA team ratings and win chances.

Elo-style ratings that update after every game, scaled by margin of victory
(a blowout moves ratings more than a 2-point win, with a damper so a favorite
running up the score doesn't count too much). Before each game:

    expected margin = (home rating - away rating + home court - rest penalty) / ELO_PER_PT
    win chance      = Elo logistic on the same rating gap

Between seasons each team keeps CARRY of its rating and the rest is pulled
back to 1500, because rosters change.
"""
import csv, glob, math, os
from collections import defaultdict
from datetime import date

EAST = ["ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DET", "IND", "MIA", "MIL", "NY", "ORL", "PHI", "TOR", "WSH"]
WEST = ["DAL", "DEN", "GS", "HOU", "LAC", "LAL", "MEM", "MIN", "NO", "OKC", "PHX", "POR", "SA", "SAC", "UTAH"]
CONF = {**{t: "East" for t in EAST}, **{t: "West" for t in WEST}}

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# Tuned in nba/nba_lab.py on 2016-2024, checked on 2025 onward.
PARAMS = dict(K=15.0, HCA=50.0, CARRY=0.65, B2B=40.0, ELO_PER_PT=22.5,
              INJ=6.0, INJ_UPDATE=0, ROSTER_W=0.2, ROSTER_S=24.0,
              F34=0.0, ALT=0.0, TRIP=0.0)
# ROSTER_W/ROSTER_S: at each season start, blend 20% toward what the roster is worth
#      (player values; see nba_players.roster_priors).
# F34: penalty for a 3rd game in 4 nights. ALT: extra home edge in Denver and Utah.
# TRIP: penalty per road game in a row beyond the 2nd (capped at 4 extra).
# INJ: Elo points per unit of player-value shortfall (who's missing tonight vs the
#      team's recent games; see nba_players.py). 0 = ignore injuries.
# INJ_UPDATE: 1 = judge results against the injury-adjusted expectation, so a
#      team that loses without its star isn't marked down as much.


def load(seasons=None):
    games = []
    for p in sorted(glob.glob(os.path.join(DATA, "games-*.csv"))):
        s = int(p[-8:-4])
        if seasons and s not in seasons:
            continue
        for r in csv.DictReader(open(p)):
            if r["home"] not in CONF or r["away"] not in CONF:
                continue          # All-Star and exhibition games
            r["season"] = s
            r.setdefault("note", "")
            r["tip"] = tip_time(r.get("tip"))
            r["stype"] = int(r["stype"])
            r["completed"] = int(r["completed"])
            r["neutral"] = int(r["neutral"])
            for k in ("home_score", "away_score"):
                r[k] = int(float(r[k])) if r[k] not in ("", None) else None
            r["spread"] = float(r["spread"]) if r["spread"] not in ("", None) else None
            games.append(r)
    games.sort(key=lambda g: (g["date"], g["id"]))
    return games


def tip_time(s):
    """ESPN's '2026-12-13T00:00Z' -> aware UTC datetime, or None for old files."""
    from datetime import datetime, timezone
    if not s:
        return None
    try:
        return datetime.strptime(s[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def home_line(g):
    """Vegas line from the home team's view (negative = home favored), or None."""
    if g["spread"] is None or not g["fav"]:
        return None
    if g["fav"] == "EVEN":
        return 0.0
    if g["fav"] == g["home"]:
        return -g["spread"]
    if g["fav"] == g["away"]:
        return g["spread"]
    return None


def win_prob(diff):
    return 1.0 / (1.0 + 10 ** (-diff / 400.0))


def mov_mult(margin, diff):
    # 538's NBA multiplier: grows with margin, shrinks when the favorite wins big
    return ((abs(margin) + 3) ** 0.8) / (7.5 + 0.006 * diff)


def run(games, p=None, short=None, prior=None):
    """Walks games in date order. Adds pred fields to each game dict (before the
    game is played) and returns the final ratings dict.
    short: {game_id: (home shortfall, away shortfall)} from nba_players, optional.
    prior: {season: {team: roster value vs league average}}, optional. Blends each
           team's starting rating toward what its current roster is worth."""
    p = {**PARAMS, **(p or {})}
    elo = defaultdict(lambda: 1500.0)
    last_day = {}
    recent = defaultdict(list)          # team -> dates of its recent games
    away_run = defaultdict(int)         # team -> road games in a row
    season = None
    for g in games:
        if g["season"] != season:
            season = g["season"]
            for t in list(elo):
                elo[t] = 1500 + p["CARRY"] * (elo[t] - 1500)
            if prior and season in prior and p.get("ROSTER_W"):
                for t, rv in prior[season].items():
                    elo[t] = (1 - p["ROSTER_W"]) * elo[t] + p["ROSTER_W"] * (1500 + p["ROSTER_S"] * rv)
            last_day = {}
            recent = defaultdict(list); away_run = defaultdict(int)
        d = date.fromisoformat(g["date"])
        h, a = g["home"], g["away"]
        rest = 0.0
        if last_day.get(h) and (d - last_day[h]).days == 1:
            rest -= p["B2B"]
        if last_day.get(a) and (d - last_day[a]).days == 1:
            rest += p["B2B"]
        for t, sign in ((h, -1), (a, 1)):
            if p["F34"] and len([x for x in recent[t] if (d - x).days <= 3]) >= 2:
                rest += sign * p["F34"]                  # tonight is a 3rd game in 4 nights
        if p["TRIP"]:
            rest += p["TRIP"] * min(max(away_run[a] + 1 - 2, 0), 4)
        hca = 0.0 if g["neutral"] else p["HCA"]
        if not g["neutral"] and h in ("DEN", "UTAH"):
            hca += p["ALT"]
        inj = 0.0
        if short and g["id"] in short and p["INJ"]:
            sh, sa = short[g["id"]]
            inj = p["INJ"] * (sh - sa)
        g["inj"] = inj
        diff = elo[h] - elo[a] + hca + rest + inj
        g["core_margin"] = (elo[h] - elo[a] + hca) / p["ELO_PER_PT"]   # ratings + home court only
        g["pred_margin"] = diff / p["ELO_PER_PT"]
        g["home_prob"] = win_prob(diff)
        g["home_elo"], g["away_elo"] = elo[h], elo[a]
        if not g["completed"] or g["home_score"] is None:
            continue
        last_day[h] = last_day[a] = d
        recent[h] = [x for x in recent[h] if (d - x).days <= 3] + [d]
        recent[a] = [x for x in recent[a] if (d - x).days <= 3] + [d]
        away_run[a] += 1
        away_run[h] = 0
        margin = g["home_score"] - g["away_score"]
        won = 1.0 if margin > 0 else 0.0
        if not p["INJ_UPDATE"]:
            diff -= inj
        fav_diff = diff if margin > 0 else -diff
        shift = p["K"] * mov_mult(margin, fav_diff) * (won - win_prob(diff))
        elo[h] += shift
        elo[a] -= shift
    return dict(elo)


def score(games, seasons):
    """Accuracy numbers for completed games in the given seasons."""
    n = right = 0
    brier = miss = 0.0
    ats_w = ats_l = ats_p = 0
    for g in games:
        if g["season"] not in seasons or not g["completed"] or g["home_score"] is None:
            continue
        margin = g["home_score"] - g["away_score"]
        if margin == 0:
            continue
        n += 1
        right += (g["home_prob"] > 0.5) == (margin > 0)
        brier += (g["home_prob"] - (margin > 0)) ** 2
        miss += abs(g["pred_margin"] - margin)
        line = home_line(g)
        if line is not None:
            # model takes home if it expects home to beat the line
            edge = g["pred_margin"] + line
            res = margin + line
            if edge == 0 or res == 0:
                ats_p += res == 0
                continue
            if (edge > 0) == (res > 0):
                ats_w += 1
            else:
                ats_l += 1
    return dict(n=n, acc=right / max(n, 1), brier=brier / max(n, 1),
                miss=miss / max(n, 1), ats=(ats_w, ats_l, ats_p))


if __name__ == "__main__":
    g = load()
    run(g)
    for s in sorted({x["season"] for x in g}):
        r = score(g, {s})
        print(s, f"{r['n']} games  winners {r['acc']:.1%}  brier {r['brier']:.4f}  avg miss {r['miss']:.2f}  ATS {r['ats']}")


# Blend with a second, margin-based rating (nba_srs.py). Tested in nba_lab4.py:
# on unseen seasons a 25% blend picked more winners with better win chances.
SRS_BLEND = 0.25
SRS_SETTINGS = dict(half=60, carry=0.6, iters=10)


def blend_srs(games, srs, B=SRS_BLEND):
    """Moves each game's predicted margin B of the way from the Elo rating gap to the
    margin rating's, keeping the rest/injury adjustments. Call after run()."""
    for g in games:
        if g["id"] in srs and "core_margin" in g:
            g["pred_margin"] += B * (srs[g["id"]] - g["core_margin"])
            g["home_prob"] = win_prob(g["pred_margin"] * PARAMS["ELO_PER_PT"])
