"""NBA standings and playoff odds by simulation.

Plays out the rest of the regular season 10,000 times using each team's current
rating, then the play-in and four best-of-7 rounds. Teams get better and worse
as a season goes on, so each simulation gives every team a random end-of-season
drift (sized from how much real ratings moved in past seasons, and shrinking as
fewer games remain). Half of it applies to the remaining regular season (the
average along the way) and all of it to the playoffs.

Seeds 1-6 go straight in. Seeds 7-10 play in: 7 v 8 (winner is the 7 seed),
9 v 10 (loser is out), then the 7/8 loser hosts the 9/10 winner for the 8 seed.
Higher seed has home court; the Finals go to the better record.
Ties in the standings are broken by coin flip (the real tiebreakers need
head-to-head and division data).
"""
import random
from collections import defaultdict
import nba_model as M

SIMS = 10000
DRIFT = 70.0          # how far a rating moves from mid-December to season's end (measured on 2016-2026)
DRIFT_AT = 0.7        # share of the season still left in mid-December
HOME_GAMES = [1, 1, 0, 0, 1, 0, 1]   # 2-2-1-1-1: does the higher seed host game n?


def counts(g):
    """Does this game count in the standings? (NBA Cup final does not.)"""
    note = (g.get("note") or "").lower()
    return g["stype"] == 2 and not ("championship" in note and ("cup" in note or "in-season" in note))


def standings(games, season):
    rec = {t: [0, 0] for t in M.CONF}
    for g in games:
        if g["season"] != season or not counts(g) or not g["completed"] or g["home_score"] is None:
            continue
        hw = g["home_score"] > g["away_score"]
        rec[g["home"]][0 if hw else 1] += 1
        rec[g["away"]][1 if hw else 0] += 1
    return rec


def p_home(elo, h, a, hca):
    return M.win_prob(elo[h] - elo[a] + hca)


def play(elo, h, a, hca, rng):
    return h if rng.random() < p_home(elo, h, a, hca) else a


def series(elo, hi, lo, hca, rng):
    w = {hi: 0, lo: 0}
    for n in range(7):
        home, away = (hi, lo) if HOME_GAMES[n] else (lo, hi)
        w[play(elo, home, away, hca, rng)] += 1
        if max(w.values()) == 4:
            break
    return hi if w[hi] == 4 else lo


def simulate(games, season, ratings, sims=SIMS, seed=7):
    rng = random.Random(seed)
    hca = M.PARAMS["HCA"]
    base = standings(games, season)
    left = [g for g in games if g["season"] == season and counts(g) and not g["completed"]]
    total = sum(1 for g in games if g["season"] == season and counts(g))
    frac_left = len(left) / max(total, 1)
    sd = DRIFT * (frac_left / DRIFT_AT) ** 0.5
    out = defaultdict(lambda: defaultdict(float))
    for _ in range(sims):
        drift = {t: rng.gauss(0, sd) for t in M.CONF}
        reg = {t: ratings.get(t, 1500) + drift[t] / 2 for t in M.CONF}
        elo = {t: ratings.get(t, 1500) + drift[t] for t in M.CONF}
        wins = {t: base[t][0] for t in M.CONF}
        for g in left:
            wins[play(reg, g["home"], g["away"], 0 if g["neutral"] else hca, rng)] += 1
        champs = {}
        for conf in ("East", "West"):
            teams = [t for t in M.CONF if M.CONF[t] == conf]
            order = sorted(teams, key=lambda t: (-wins[t], rng.random()))
            for i, t in enumerate(order):
                out[t]["wins"] += wins[t]
                out[t]["top6"] += i < 6
                out[t]["playin"] += 6 <= i < 10
                out[t]["seed1"] += i == 0
            s7, s8, s9, s10 = order[6:10]
            w78 = play(elo, s7, s8, hca, rng)
            l78 = s8 if w78 == s7 else s7
            w910 = play(elo, s9, s10, hca, rng)
            eighth = play(elo, l78, w910, hca, rng)
            seeds = order[:6] + [w78, eighth]
            for t in seeds:
                out[t]["playoffs"] += 1
            # bracket: 1v8, 4v5, 3v6, 2v7; reseeding does not happen in the NBA
            r = [series(elo, seeds[0], seeds[7], hca, rng), series(elo, seeds[3], seeds[4], hca, rng),
                 series(elo, seeds[2], seeds[5], hca, rng), series(elo, seeds[1], seeds[6], hca, rng)]
            rank = {t: i for i, t in enumerate(seeds)}
            def hi_lo(a, b):
                return (a, b) if rank[a] < rank[b] else (b, a)
            semi = [series(elo, *hi_lo(r[0], r[1]), hca, rng), series(elo, *hi_lo(r[2], r[3]), hca, rng)]
            for t in semi:
                out[t]["semis"] += 1
            champ = series(elo, *hi_lo(*semi), hca, rng)
            out[champ]["conf"] += 1
            champs[conf] = champ
        e, w = champs["East"], champs["West"]
        hi, lo = (e, w) if (wins[e], rng.random()) > (wins[w], rng.random()) else (w, e)
        out[series(elo, hi, lo, hca, rng)]["title"] += 1
    res = []
    for t in M.CONF:
        o = out[t]
        res.append(dict(team=t, conf=M.CONF[t], w=base[t][0], l=base[t][1],
                        proj_w=o["wins"] / sims, top6=100 * o["top6"] / sims,
                        playin=100 * o["playin"] / sims, playoffs=100 * o["playoffs"] / sims,
                        seed1=100 * o["seed1"] / sims, conf_title=100 * o["conf"] / sims,
                        title=100 * o["title"] / sims, rating=ratings.get(t, 1500)))
    return sorted(res, key=lambda r: -r["title"])


if __name__ == "__main__":
    games = M.load()
    s = max(g["season"] for g in games)
    # pretend we're at the 2015-16 All-Star break to test with unplayed games
    test = [dict(g) for g in games if g["season"] <= s]
    for g in test:
        if g["season"] == s and g["date"] >= f"{s}-02-15":
            g["completed"] = 0
    ratings = M.run(test)
    rows = simulate(test, s, ratings, sims=2000)
    print(f"{'team':5} {'W-L':7} {'projW':>5} {'playoff':>7} {'conf':>5} {'title':>5}")
    for r in rows[:10]:
        print(f"{r['team']:5} {r['w']}-{r['l']:<4} {r['proj_w']:5.1f} {r['playoffs']:6.1f}% {r['conf_title']:4.1f}% {r['title']:4.1f}%")
    print("title odds sum:", round(sum(r['title'] for r in rows), 1), " conf sums:",
          round(sum(r['conf_title'] for r in rows if r['conf']=='East'), 1),
          round(sum(r['conf_title'] for r in rows if r['conf']=='West'), 1))
