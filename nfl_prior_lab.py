"""NFL test: start each season from the sportsbooks' preseason win totals.

Early in a season the ratings rest on a few games. This blends the model's predicted
margin with a margin implied by the two teams' preseason win totals, trusting the win
totals less each week:   margin' = w*model + (1-w)*(K*(total_home - total_away) + HOME)
with w = games played / (games played + P). Tuned on 2015-2024, judged on 2025-2026.
Win totals: history/win_totals.csv (Pro-Football-Reference preseason odds).
    python3 nfl_prior_lab.py
"""
import csv, itertools
import calibration as C
from nfl_weather_lab import rows

WT = {(int(r["season"]), r["team"]): float(r["win_total"]) for r in csv.DictReader(open("history/win_totals.csv"))}


def score(rs, K=0.0, P=0.0, HOME=1.5, ramp=C.RAMP):
    n = right = 0; brier = miss = 0.0
    for r in rs:
        m = r["margin"]
        if P:
            gp = r["week"] - 1
            w = gp / (gp + P)
            d = WT[(r["season"], r["home"])] - WT[(r["season"], r["away"])]
            m = w * m + (1 - w) * (K * d + HOME)
        p = C.win_prob(m, r["week"], ramp=ramp)
        pick_won = (m > 0) == (r["actual"] > 0)
        n += 1; right += pick_won; brier += (p - pick_won) ** 2; miss += abs(m - r["actual"])
    return dict(n=n, acc=right / n, brier=brier / n, miss=miss / n)


if __name__ == "__main__":
    rs = rows()
    train = [r for r in rs if r["season"] < 2025]; test = [r for r in rs if r["season"] >= 2025]
    early = lambda x: [r for r in x if r["week"] <= 8]
    def show(name, kw):
        a, b, e = score(train, **kw), score(test, **kw), score(early(test), **kw)
        print(f"  {name:34} train {a['acc']:.1%} brier {a['brier']:.4f} | test {b['acc']:.1%} brier {b['brier']:.4f} "
              f"miss {b['miss']:.2f} | test wks 3-8 {e['acc']:.1%} brier {e['brier']:.4f}")
    show("live model", {})
    grid = list(itertools.product((1.5, 2.0, 2.5, 3.0), (1, 2, 4, 6, 8), (1.0, 1.5, 2.0), (C.RAMP, 6, 3)))
    best = min(grid, key=lambda g: score(train, *g[:3], ramp=g[3])["brier"])
    show(f"win totals K={best[0]} P={best[1]} HOME={best[2]} ramp={best[3]}", dict(K=best[0], P=best[1], HOME=best[2], ramp=best[3]))
