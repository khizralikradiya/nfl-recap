"""Tune NBA rating settings on past seasons, then judge on seasons it never saw.

    python3 nba/nba_lab.py

Train: 2016-2024 (2015 is only a warm-up so ratings aren't all 1500).
Test:  2025 onward.
"""
import itertools
import nba_model as M

TRAIN = set(range(2016, 2025))

GRID = dict(K=[10, 12.5, 15], HCA=[30, 40, 50], CARRY=[0.65, 0.7, 0.75],
            B2B=[40, 55, 70], ELO_PER_PT=[20, 22.5, 25])


def main():
    games = M.load()
    seasons = sorted({g["season"] for g in games})
    test = {s for s in seasons if s >= 2025}
    train = TRAIN & set(seasons)

    M.run(games)
    live = M.score(games, train), M.score(games, test)

    best = None
    keys = list(GRID)
    for vals in itertools.product(*GRID.values()):
        p = dict(zip(keys, vals))
        M.run(games, p)
        r = M.score(games, train)
        # Brier rewards honest win chances; margin miss keeps the point spread sane
        obj = r["brier"] + r["miss"] / 1000
        if best is None or obj < best[0]:
            best = (obj, p)
    p = best[1]
    M.run(games, p)
    tuned = M.score(games, train), M.score(games, test)

    def line(name, r):
        a = r["ats"]
        ats = f"ATS {a[0]}-{a[1]}-{a[2]} ({a[0]/max(a[0]+a[1],1):.1%})" if sum(a) else "ATS n/a"
        print(f"  {name:6} {r['n']:5} games  winners {r['acc']:.1%}  brier {r['brier']:.4f}  avg miss {r['miss']:.2f}  {ats}")

    print("CURRENT", M.PARAMS)
    line("train", live[0]); line("test", live[1])
    print("BEST ON TRAIN", p)
    line("train", tuned[0]); line("test", tuned[1])


if __name__ == "__main__":
    main()
