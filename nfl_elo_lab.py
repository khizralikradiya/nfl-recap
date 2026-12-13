"""NFL test: blend the live model with an Elo rating (the 538 style).

Elo moves after every game, more for bigger wins (with a damper for favorites),
and carries part of each rating into the next season. Its predicted margin is
blended with the live model's:  margin' = (1-B)*live + B*elo_margin.
Tuned on 2015-2024, judged on 2025-2026.     python3 nfl_elo_lab.py
"""
import csv, math, itertools
from collections import defaultdict
import calibration as C
from nfl_weather_lab import rows

ALIAS = {"OAK": "LV", "SD": "LAC", "STL": "LA"}     # keep franchises continuous


def elo_margins(K=20, HFA=48, carry=0.67, per_pt=25):
    """{(season, week, home): Elo predicted home margin before the game}"""
    elo = defaultdict(lambda: 1500.0); out = {}
    for s in range(2014, 2027):
        path = f"history/games-{s}.csv" if s < 2026 else "games.csv"
        try:
            gs = [r for r in csv.DictReader(open(path)) if r["game_type"] in ("REG", "WC", "DIV", "CON", "SB")]
        except FileNotFoundError:
            continue
        for t in list(elo):
            elo[t] = 1500 + carry * (elo[t] - 1500)
        gs.sort(key=lambda r: (r["gameday"], r["gametime"]))
        for r in gs:
            h, a = ALIAS.get(r["home_team"], r["home_team"]), ALIAS.get(r["away_team"], r["away_team"])
            hfa = 0 if r["location"] == "Neutral" else HFA
            diff = elo[h] - elo[a] + hfa
            if r["game_type"] == "REG":
                out[(s, int(r["week"]), r["home_team"])] = diff / per_pt
            if r["home_score"] in ("", "NA"):
                continue
            m = float(r["home_score"]) - float(r["away_score"])
            exp = 1 / (1 + 10 ** (-diff / 400)); res = 1.0 if m > 0 else 0.0 if m < 0 else 0.5
            mult = math.log(abs(m) + 1) * 2.2 / ((diff if m > 0 else -diff) * 0.001 + 2.2)
            shift = K * mult * (res - exp)
            elo[h] += shift; elo[a] -= shift
    return out


def score(rs, em=None, B=0.0):
    n = right = 0; brier = miss = 0.0
    for r in rs:
        m = r["margin"]
        if em and B:
            m = (1 - B) * m + B * em[(r["season"], r["week"], r["home"])]
        p = C.win_prob(m, r["week"]); won = (m > 0) == (r["actual"] > 0)
        n += 1; right += won; brier += (p - won) ** 2; miss += abs(m - r["actual"])
    return dict(acc=right / n, brier=brier / n, miss=miss / n)


if __name__ == "__main__":
    rs = rows()
    train = [r for r in rs if r["season"] < 2025]; test = [r for r in rs if r["season"] >= 2025]
    show = lambda name, a, b: print(f"  {name:38} train {a['acc']:.1%} brier {a['brier']:.4f} miss {a['miss']:.2f} | test {b['acc']:.1%} brier {b['brier']:.4f} miss {b['miss']:.2f}")
    show("live model", score(train), score(test))
    best = None
    for K, HFA, carry in itertools.product((25, 35, 45), (55, 70), (0.8, 0.9)):
        em = elo_margins(K, HFA, carry)
        for B in (0.4, 0.5, 0.65, 0.8):
            r = score(train, em, B); obj = r["brier"] + r["miss"] / 1000
            if best is None or obj < best[0]:
                best = (obj, K, HFA, carry, B, em)
    _, K, HFA, carry, B, em = best
    show(f"blend K={K} HFA={HFA} carry={carry} B={B}", score(train, em, B), score(test, em, B))
    show("Elo alone", score(train, em, 1.0), score(test, em, 1.0))
