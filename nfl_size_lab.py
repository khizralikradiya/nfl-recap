"""NFL test: how big should the backup-QB and injury adjustments be after the Elo blend?

Blending 50/50 with Elo (nfl_elo.py) halved them, because Elo knows nothing about who's
playing: the backup-QB penalty went from 4 points to 2. Here they're applied AFTER the
blend and re-tuned, and "Questionable" players are tried at part weight:
    margin = 50% ratings + 50% Elo + QB x (backups) + OFF/DEF x (missing starters)
Tuned on 2015-2024, judged on 2025-2026.     python3 nfl_size_lab.py
"""
import csv, itertools, os
from collections import defaultdict
import predict as P, nfl_elo as E, nfl_injuries as NI, calibration as C

SEASONS = range(2015, 2027)


def path(kind, s):
    if s == 2026:
        return {"games": "games.csv", "epa15": "team_epa.csv", "injuries": "injuries.csv", "snaps": "snaps.csv"}[kind]
    return f"history/{kind}-{s}.csv"


def missing(s, status):
    NI.STATUS, NI._cache = status, {}
    return NI.missing(path("injuries", s), path("snaps", s))


def build():
    elo, rows = defaultdict(lambda: 1500.0), []
    for s in SEASONS:
        for t in list(elo):
            elo[t] = 1500 + E.CARRY * (elo[t] - 1500)
        em = E.walk(list(csv.DictReader(open(path("games", s)))), elo)
        games = P.load_games(path("games", s), path("epa15", s))
        od, q = missing(s, {"Out": 1.0, "Doubtful": 0.75}), missing(s, {"Questionable": 1.0})
        for wk in range(3, 19):
            r, hfa = P.ratings(games, wk)
            for g in games:
                if g["week"] != wk or g["hs"] is None or g["hs"] == g["as"]:
                    continue
                h, a = g["home"], g["away"]
                diff = lambda m, i: m.get((wk, a), (0, 0))[i] - m.get((wk, h), (0, 0))[i]
                rows.append(dict(season=s, week=wk, home=h, actual=g["hs"] - g["as"],
                                 srs=r.get(h, 0) - r.get(a, 0) + (0 if g["neutral"] else hfa), elo=em[(wk, h)],
                                 qb=int(P.backup_qb(games, g, "away", {})) - int(P.backup_qb(games, g, "home", {})),
                                 off=diff(od, 0), deff=diff(od, 1), qoff=diff(q, 0), qdef=diff(q, 1)))
    return rows


def score(rows, qb, off, deff, ques=0.0):
    n = right = 0; brier = miss = 0.0
    for r in rows:
        m = .5 * r["srs"] + .5 * r["elo"] + qb * r["qb"] + off * (r["off"] + ques * r["qoff"]) + deff * (r["deff"] + ques * r["qdef"])
        won = (m > 0) == (r["actual"] > 0)
        n += 1; right += won; brier += (C.win_prob(m, r["week"]) - won) ** 2; miss += abs(m - r["actual"])
    return right, n, brier / n, miss / n


if __name__ == "__main__":
    rows = build()
    train = [r for r in rows if r["season"] < 2025]; test = [r for r in rows if r["season"] >= 2025]
    def show(name, k):
        f = lambda x: f"{x[0]}/{x[1]} {x[0] / x[1]:.1%} brier {x[2]:.4f} miss {x[3]:.3f}"
        print(f"{name:40} train {f(score(train, *k))} | test {f(score(test, *k))}")
    live = (2, .75, .5)
    show("live now (halved by the blend)", live)
    show("full size (4, 1.5, 1.0)", (4, 1.5, 1.0))
    for q in (0, 1, 2, 3, 4, 5, 6):
        show(f"  QB {q}", (q, .75, .5))
    for o, d in ((0, 0), (.75, .5), (1.5, 1), (2, 1.5)):
        show(f"  injuries {o}/{d}", (2, o, d))
    grid = itertools.product((1, 2, 3, 4, 5), (0, .5, .75, 1, 1.5, 2, 3), (0, .5, 1, 1.5, 2), (0, .15, .3))
    best = min(grid, key=lambda k: score(train, *k)[2])
    show(f"best on train {best}", best)
    for w in (.15, .3, .5):
        show(f"  Questionable counts {w:.0%}", (*best[:3], w))
    wins = [(s, score([r for r in rows if r['season'] == s], *live), score([r for r in rows if r['season'] == s], *best)) for s in SEASONS]
    for s, a, b in wins:
        print(s, a[0], "->", b[0], f"brier {a[2]:.4f} -> {b[2]:.4f}  miss {a[3]:.2f} -> {b[3]:.2f}")
