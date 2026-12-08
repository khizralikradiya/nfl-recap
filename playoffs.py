"""Playoff odds by Monte Carlo simulation.

Plays out the rest of the season 10,000 times. Each remaining game's winner
is random, weighted by the rating model in predict.py: predicted margin plus
normal noise (NFL games land about 13 points from the prediction on average).
Each simulated season, the 4 division winners and 3 wild cards per conference
make the playoffs, then the bracket is played out (seeds 2-7 in the wild card
round, the 1 seed plays the lowest seed left, higher seed at home, Super Bowl
on a neutral field). Simplification: ties in the standings are broken by point
differential plus a coin flip, not the NFL's full tiebreaker rules.
"""
import csv, random
import predict as P

SIMS = 10000
NOISE = 13.0

def load_divisions(path="teams.csv", teams=None):
    d = {}
    for r in csv.DictReader(open(path)):
        if teams is None or r["team_abbr"] in teams:
            d[r["team_abbr"]] = (r["team_conf"], r["team_division"])
    return d

def simulate(games, sims=SIMS, seed=42):
    teams = {g["home"] for g in games} | {g["away"] for g in games}
    div = load_divisions(teams=teams)
    r, hfa = P.ratings(games, 999)
    wins = {t: 0.0 for t in teams}; pd = {t: 0.0 for t in teams}; wlt = {t: [0, 0, 0] for t in teams}
    left = []
    for g in games:
        if g["hs"] is None:
            margin = r.get(g["home"], 0) - r.get(g["away"], 0) + (0 if g["neutral"] else hfa)
            left.append((g["home"], g["away"], margin))
            continue
        m = g["hs"] - g["as"]
        for t, mm in ((g["home"], m), (g["away"], -m)):
            pd[t] += mm
            wins[t] += 1 if mm > 0 else 0.5 if mm == 0 else 0
            wlt[t][0 if mm > 0 else 1 if mm < 0 else 2] += 1
    rng = random.Random(seed)
    made = {t: 0 for t in teams}; won_div = {t: 0 for t in teams}; top = {t: 0 for t in teams}
    conf_win = {t: 0 for t in teams}; sb_win = {t: 0 for t in teams}
    def play(h, a, neutral=False):
        m = r.get(h, 0) - r.get(a, 0) + (0 if neutral else hfa)
        return h if rng.gauss(m, NOISE) > 0 else a
    for _ in range(sims):
        w = dict(wins); p = dict(pd)
        for h, a, m in left:
            sim = rng.gauss(m, NOISE)
            if sim > 0: w[h] += 1
            else: w[a] += 1
            p[h] += sim; p[a] -= sim
        key = lambda t: (w[t], p[t] + rng.random())
        champ = {}
        for conf in ("AFC", "NFC"):
            cteams = [t for t in teams if div[t][0] == conf]
            winners = []
            for dv in sorted({div[t][1] for t in cteams}):
                best = max((t for t in cteams if div[t][1] == dv), key=key)
                winners.append(best)
            winners.sort(key=key, reverse=True)
            rest = sorted((t for t in cteams if t not in winners), key=key, reverse=True)
            seeds = winners + rest[:3]                     # seeds 1-7 in order
            for t in seeds: made[t] += 1
            for t in winners: won_div[t] += 1
            top[winners[0]] += 1
            seed_of = {t: i for i, t in enumerate(seeds)}
            alive = [seeds[0]] + [play(seeds[i], seeds[7 - i]) for i in (1, 2, 3)]
            alive.sort(key=seed_of.get)
            alive = [play(alive[0], alive[3]), play(alive[1], alive[2])]
            alive.sort(key=seed_of.get)
            champ[conf] = play(alive[0], alive[1])
            conf_win[champ[conf]] += 1
        sb_win[play(champ["AFC"], champ["NFC"], neutral=True)] += 1
    out = {}
    for t in teams:
        out[t] = dict(conf=div[t][0], record="-".join(str(x) for x in (wlt[t] if wlt[t][2] else wlt[t][:2])),
                      playoff=100 * made[t] / sims, division=100 * won_div[t] / sims, seed1=100 * top[t] / sims,
                      conf_win=100 * conf_win[t] / sims, sb=100 * sb_win[t] / sims)
    return out

def fmt(x):
    if x >= 99.95: return ">99.9"
    if 0 < x < 0.05: return "<0.1"
    return f"{x:.1f}"

def conference_table(games, conf, results=None):
    res = results or simulate(games)
    rows = sorted(((t, v) for t, v in res.items() if v["conf"] == conf),
                  key=lambda tv: (-tv[1]["playoff"], -tv[1]["division"]))
    cols = ["Team", "Record", "Playoff %", "Win Division %", "#1 Seed %"]
    return cols, [[t, v["record"], fmt(v["playoff"]), fmt(v["division"]), fmt(v["seed1"])] for t, v in rows]

def super_bowl_table(results, conf):
    rows = sorted(((t, v) for t, v in results.items() if v["conf"] == conf and v["playoff"] > 0),
                  key=lambda tv: (-tv[1]["conf_win"], -tv[1]["sb"]))
    cols = ["Team", "Record", "Playoff %", f"Win {conf} %", "Win Super Bowl %"]
    return cols, [[t, v["record"], fmt(v["playoff"]), fmt(v["conf_win"]), fmt(v["sb"])] for t, v in rows]

def projected_matchup(results):
    pick = {c: max((t for t, v in results.items() if v["conf"] == c), key=lambda t: results[t]["conf_win"])
            for c in ("AFC", "NFC")}
    return pick["AFC"], pick["NFC"]

if __name__ == "__main__":
    import time
    g = P.load_games(); t0 = time.time(); res = simulate(g); print("secs", round(time.time() - t0, 1))
    for c in ("AFC", "NFC"):
        cols, rows = conference_table(g, c, res); print(c, cols); [print(r) for r in rows]
    print("sum playoff per conf", sum(v["playoff"] for v in res.values() if v["conf"] == "AFC"))
    print("sum conf_win AFC", round(sum(v["conf_win"] for v in res.values() if v["conf"] == "AFC"), 2),
          "sum sb", round(sum(v["sb"] for v in res.values()), 2))
    cols, rows = super_bowl_table(res, 'AFC'); print(cols); [print(r) for r in rows[:10]]
    print("projected", projected_matchup(res))
