"""NFL test: does mixing my line with the Vegas closing line beat either one alone?

    blend = (1 - V) x my margin + V x Vegas line
The blend is a separate "best estimate" and never changes my own pick. Win chances use one
spread (SIGMA) for each line, both fit on 2015-2024. Judged on 2025-2026.
    python3 nfl_vegas_lab.py
"""
import csv, math
import nfl_size_lab as L

SIGMAS = [s / 2 for s in range(20, 33)]


def rows():
    out = L.build()
    lines = {}
    for s in L.SEASONS:
        for r in csv.DictReader(open(L.path("games", s))):
            if r["game_type"] == "REG" and r["spread_line"] not in ("", "NA"):
                lines[(s, int(r["week"]), r["home_team"])] = float(r["spread_line"])
    for r in out:
        r["mine"] = .5 * r["srs"] + .5 * r["elo"] + 2 * r["qb"] + .75 * r["off"] + .5 * r["deff"]
        r["vegas"] = lines.get((r["season"], r["week"], r["home"]))
    return [r for r in out if r["vegas"] is not None]


def score(rs, v, sigma):
    n = right = 0; brier = miss = 0.0
    for r in rs:
        m = (1 - v) * r["mine"] + v * r["vegas"]
        p = 0.5 * (1 + math.erf(m / (sigma * math.sqrt(2)))); won = r["actual"] > 0
        n += 1; right += .5 if m == 0 else (m > 0) == won
        brier += (p - won) ** 2; miss += abs(m - r["actual"])
    return right / n, brier / n, miss / n, n


def fit(rs, v):
    return min(SIGMAS, key=lambda s: score(rs, v, s)[1])


if __name__ == "__main__":
    rs = rows()
    train = [r for r in rs if r["season"] < 2025]; test = [r for r in rs if r["season"] >= 2025]
    for v in (0, .25, .5, .6, .7, .8, .9, 1):
        s = fit(train, v); a, b = score(train, v, s), score(test, v, s)
        print(f"Vegas weight {v:4.0%} sigma {s:4.1f} | train {a[0]:.1%} brier {a[1]:.4f} miss {a[2]:.3f} | test {b[0]:.1%} brier {b[1]:.4f} miss {b[2]:.3f} ({b[3]} games)")
    v = min((x / 20 for x in range(21)), key=lambda x: score(train, x, fit(train, x))[1])
    print(f"best on train: {v:.0%} Vegas")
