"""A second NBA rating: opponent-adjusted point margin (SRS), recent games weighted more.

Before each game day, every team's rating is solved from this season's games so far:
    rating = weighted average of (point margin - home court + opponent's rating)
with each game's weight halving every HALF games, plus a prior pulling toward
CARRY x last season's final rating (worth PRIOR_GAMES games), so early-season ratings
aren't wild. Predicted margin = home rating - away rating + home court.
"""
from collections import defaultdict

HCA = 2.2


def predictions(games, half=20.0, carry=0.5, prior_games=8.0, iters=25):
    """{game_id: predicted home margin} for every game, using only earlier games."""
    out = {}
    by_season = defaultdict(list)
    for g in games:
        by_season[g["season"]].append(g)
    last_final = {}
    for season in sorted(by_season):
        gs = by_season[season]
        prior = {t: carry * last_final.get(t, 0.0) for t in {x["home"] for x in gs} | {x["away"] for x in gs}}
        played = []                    # (date, home, away, margin, neutral)
        r = dict(prior)
        dates = sorted({x["date"] for x in gs})
        idx = 0
        for d in dates:
            # rate teams from games before today
            if played:
                n_games = defaultdict(int)
                for x in played:
                    n_games[x[1]] += 1; n_games[x[2]] += 1
                # weights: by how many games ago, per team -> use league game order as proxy
                total = len(played)
                w = [0.5 ** ((total - 1 - i) / (half * 15)) for i in range(total)]   # ~15 games league-wide per team-game
                for _ in range(iters):
                    num = defaultdict(float); den = defaultdict(float)
                    for wi, (_, h, a, m, neu) in zip(w, played):
                        hc = 0.0 if neu else HCA
                        num[h] += wi * (m - hc + r[a]); den[h] += wi
                        num[a] += wi * (-m + hc + r[h]); den[a] += wi
                    new = {}
                    for t in prior:
                        new[t] = (num[t] + prior_games * prior[t]) / (den[t] + prior_games)
                    mean = sum(new.values()) / len(new)
                    r = {t: v - mean for t, v in new.items()}
            today = [x for x in gs if x["date"] == d]
            for x in today:
                out[x["id"]] = r.get(x["home"], 0) - r.get(x["away"], 0) + (0 if x["neutral"] else HCA)
            for x in today:
                if x["completed"] and x["home_score"] is not None:
                    played.append((d, x["home"], x["away"], x["home_score"] - x["away_score"], x["neutral"]))
        last_final = r
    return out
