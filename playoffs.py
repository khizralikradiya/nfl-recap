"""Playoff odds by Monte Carlo simulation.

Plays out the rest of the season 10,000 times. Each remaining game's winner
is random, weighted by the live model in predict.py (ratings blended with Elo): predicted margin plus
normal noise (NFL games land about 13 points from the prediction on average).
Each simulated season, the 4 division winners and 3 wild cards per conference
make the playoffs, then the bracket is played out (seeds 2-7 in the wild card
round, the 1 seed plays the lowest seed left, higher seed at home, Super Bowl
on a neutral field). Once real playoff games are scheduled, the real bracket and
results are used. Simplification: ties in the standings are broken by point
differential plus a coin flip, not the NFL's full tiebreaker rules.
"""
import csv, random
import predict as P
import nfl_elo as E

SIMS = 10000
NOISE = 13.0

def load_divisions(path="teams.csv", teams=None):
    d = {}
    for r in csv.DictReader(open(path)):
        if teams is None or r["team_abbr"] in teams:
            d[r["team_abbr"]] = (r["team_conf"], r["team_division"])
    return d

def rate(games):
    """The live model's view of any matchup: margin(home, away, neutral), blending the
    points/EPA ratings 50/50 with Elo exactly like predict.py does for picks."""
    r, hfa = P.ratings(games, 999)
    season = next((int(g["game_id"][:4]) for g in games if g.get("game_id")), 0)
    elo = E.current(season) if season >= 2026 else {}
    def margin(h, a, neutral=False):
        m = r.get(h, 0) - r.get(a, 0) + (0 if neutral else hfa)
        if h in elo and a in elo:
            m = (1 - E.BLEND) * m + E.BLEND * (elo[h] - elo[a] + (0 if neutral else E.HFA)) / E.PER_PT
        return m
    return margin

def next_margins(games):
    """This week's games use the full pick (injuries and backup QBs too), so odds match the picks page."""
    wk = P.pending_week(games)
    if wk is None:
        return {}
    return {(wk, p["home"], p["away"]): p["model"] for p in P.predictions(games, wk) if p["hs"] is None}

def simulate(games, sims=SIMS, seed=42):
    teams = {g["home"] for g in games} | {g["away"] for g in games}
    div = load_divisions(teams=teams)
    margin, soon = rate(games), next_margins(games)
    wins = {t: 0.0 for t in teams}; pd = {t: 0.0 for t in teams}; wlt = {t: [0, 0, 0] for t in teams}
    left = []
    real = {}          # playoff games on the schedule: {round: {frozenset(teams): game}}
    for g in games:
        if g["type"] != "REG":
            real.setdefault(g["type"], {})[frozenset((g["home"], g["away"]))] = g
            continue
        if g["hs"] is None:
            left.append((g["home"], g["away"], soon.get((g["week"], g["home"], g["away"]),
                                                        margin(g["home"], g["away"], g["neutral"]))))
            continue
        m = g["hs"] - g["as"]
        for t, mm in ((g["home"], m), (g["away"], -m)):
            pd[t] += mm
            wins[t] += 1 if mm > 0 else 0.5 if mm == 0 else 0
            wlt[t][0 if mm > 0 else 1 if mm < 0 else 2] += 1
    rng = random.Random(seed)
    made = {t: 0 for t in teams}; won_div = {t: 0 for t in teams}; top = {t: 0 for t in teams}
    conf_win = {t: 0 for t in teams}; sb_win = {t: 0 for t in teams}
    memo = {}
    def play(rnd, h, a, neutral=False):
        """Winner of a playoff game: the real result if it's been played."""
        g = real.get(rnd, {}).get(frozenset((h, a)))
        if g and g["hs"] is not None:
            return g["home"] if g["hs"] > g["as"] else g["away"]
        if (h, a, neutral) not in memo:
            memo[(h, a, neutral)] = margin(h, a, neutral)
        m = memo[(h, a, neutral)]
        if g:                                          # scheduled: use this week's full pick
            h, a = g["home"], g["away"]
            m = soon.get((g["week"], h, a), margin(h, a, g["neutral"]))
        return h if rng.gauss(m, NOISE) > 0 else a
    def real_round(rnd, conf):
        return [g for g in real.get(rnd, {}).values() if div[g["home"]][0] == conf]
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
            wc = real_round("WC", conf)
            if len(wc) == 3:                           # the real bracket is set
                homes = sorted((g["home"] for g in wc), key=key, reverse=True)
                opp = {g["home"]: g["away"] for g in wc}
                bye = max((t for t in cteams if t not in homes and t not in opp.values()), key=key)
                winners = [bye] + homes
                seeds = winners + [opp[t] for t in reversed(homes)]     # 2 hosts 7, 3 hosts 6, 4 hosts 5
            else:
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
            alive = [seeds[0]] + [play("WC", seeds[i], seeds[7 - i]) for i in (1, 2, 3)]
            alive.sort(key=seed_of.get)
            pairs = [(alive[0], alive[3]), (alive[1], alive[2])]
            dv = real_round("DIV", conf)
            if len(dv) == 2:                           # the real divisional matchups
                pairs = [(g["home"], g["away"]) for g in dv]
            alive = [play("DIV", h, a) for h, a in pairs]
            alive.sort(key=seed_of.get)
            champ[conf] = play("CON", alive[0], alive[1])
            conf_win[champ[conf]] += 1
        sb_win[play("SB", champ["AFC"], champ["NFC"], neutral=True)] += 1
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
    g = P.load_games(types=P.ALL_GAMES); t0 = time.time(); res = simulate(g); print("secs", round(time.time() - t0, 1))
    for c in ("AFC", "NFC"):
        cols, rows = conference_table(g, c, res); print(c, cols); [print(r) for r in rows]
    print("sum playoff per conf", sum(v["playoff"] for v in res.values() if v["conf"] == "AFC"))
    print("sum conf_win AFC", round(sum(v["conf_win"] for v in res.values() if v["conf"] == "AFC"), 2),
          "sum sb", round(sum(v["sb"] for v in res.values()), 2))
    cols, rows = super_bowl_table(res, 'AFC'); print(cols); [print(r) for r in rows[:10]]
    print("projected", projected_matchup(res))
