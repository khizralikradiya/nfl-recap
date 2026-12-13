"""NBA test bench 3: roster-based starting ratings, schedule fatigue, star-weighted injuries.
Train 2016-2024, test 2025 onward.      python3 nba/nba_lab3.py [roster|fatigue|stars]"""
import itertools, sys
import nba_model as M, nba_players as P


def evaluate(games, train, test, short, prior, grid, base):
    best = None
    for vals in itertools.product(*grid.values()):
        p = {**base, **dict(zip(grid, vals))}
        M.run(games, p, short, prior)
        r = M.score(games, train)
        obj = r["brier"] + r["miss"] / 1000
        if best is None or obj < best[0]:
            best = (obj, p)
    M.run(games, best[1], short, prior)
    return best[1], M.score(games, train), M.score(games, test)


def show(name, r):
    print(f"  {name:6} winners {r['acc']:.2%}  brier {r['brier']:.4f}  avg miss {r['miss']:.2f}")


def early(games, seasons, n=20):
    """Score only each team's first n games of the season (where starting ratings matter)."""
    cnt, keep = {}, []
    for g in games:
        k = (g["season"], g["home"]); k2 = (g["season"], g["away"])
        cnt[k] = cnt.get(k, 0) + 1; cnt[k2] = cnt.get(k2, 0) + 1
        if g["season"] in seasons and min(cnt[k], cnt[k2]) <= n:
            keep.append(g)
    return keep


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "roster"
    games = M.load(); box = P.load_box()
    seasons = {g["season"] for g in games}
    train = set(range(2016, 2025)) & seasons
    test = {s for s in seasons if s >= 2025}
    short = P.shortfalls_all(games, box)[0]
    prior = P.roster_priors(games, box)
    base = dict(M.PARAMS)
    M.run(games, base, short, prior)
    print("LIVE MODEL"); show("train", M.score(games, train)); show("test", M.score(games, test))
    eg = early(games, test)
    M.run(games, base, short, prior); print(f"  first 20 games of each test season ({len(eg)} games):"); show("early", M.score(eg, test))
    if what == "fatigue":
        for name, grid in (("3 in 4 nights", dict(F34=[0, 10, 20, 30])), ("altitude", dict(ALT=[0, 15, 30, 45])),
                           ("road trips", dict(TRIP=[0, 4, 8, 12]))):
            p, tr, te = evaluate(games, train, test, short, prior, grid, base)
            print(name.upper(), "best on train:", {k: p[k] for k in grid}); show("train", tr); show("test", te)
    if what == "stars":
        best = None
        for star in (0.0, 0.5, 1.0, 2.0):
            sh = P.shortfalls_all(games, box, star=star)[0]
            for inj in (3, 4.5, 6):
                p = {**base, "INJ": inj}
                M.run(games, p, sh, prior); r = M.score(games, train)
                obj = r["brier"] + r["miss"] / 1000
                if best is None or obj < best[0]:
                    best = (obj, star, inj, sh)
        _, star, inj, sh = best
        M.run(games, {**base, "INJ": inj}, sh, prior)
        print(f"STAR WEIGHT best on train: star={star}, INJ={inj}"); show("train", M.score(games, train)); show("test", M.score(games, test))
    if what == "roster":
        grid = dict(ROSTER_W=[0.15, 0.2, 0.3], ROSTER_S=[24, 32, 48])
        p, tr, te = evaluate(games, train, test, short, prior, grid, base)
        print("ROSTER PRIOR best on train:", {k: p[k] for k in grid}); show("train", tr); show("test", te)
        M.run(games, p, short, prior); show("early", M.score(eg, test))
