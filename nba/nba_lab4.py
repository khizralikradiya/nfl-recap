"""NBA test bench 4: blend Elo with a margin-based rating (nba_srs.py).
    python3 nba/nba_lab4.py"""
import os, pickle, itertools
import nba_model as M, nba_players as P, nba_srs as S


def setup():
    games = M.load(); box = P.load_box()
    short = P.shortfalls_all(games, box)[0]; prior = P.roster_priors(games, box)
    M.run(games, short=short, prior=prior)
    return games


def score(games, seasons, srs=None, B=0.0):
    n = right = 0; brier = miss = 0.0
    epp = M.PARAMS["ELO_PER_PT"]
    for g in games:
        if g["season"] not in seasons or not g["completed"] or g["home_score"] is None or g["home_score"] == g["away_score"]:
            continue
        m = g["pred_margin"]
        if srs and B:
            m = m + B * (srs[g["id"]] - g["core_margin"])
        p = M.win_prob(m * epp)
        actual = g["home_score"] - g["away_score"]
        n += 1; right += (p > 0.5) == (actual > 0); brier += (p - (actual > 0)) ** 2; miss += abs(m - actual)
    return dict(acc=right / n, brier=brier / n, miss=miss / n)


if __name__ == "__main__":
    games = setup()
    seasons = {g["season"] for g in games}
    train = set(range(2016, 2025)) & seasons; test = {s for s in seasons if s >= 2025}
    show = lambda name, a, b: print(f"  {name:36} train {a['acc']:.2%} brier {a['brier']:.4f} miss {a['miss']:.2f} | test {b['acc']:.2%} brier {b['brier']:.4f} miss {b['miss']:.2f}")
    show("live (Elo only)", score(games, train), score(games, test))
    cache = "/tmp/nba_srs.pkl"
    preds = pickle.load(open(cache, "rb")) if os.path.exists(cache) else {}
    for half, carry in itertools.product((10, 25, 60, 150), (0.3, 0.6, 0.85)):
        if (half, carry) not in preds:
            preds[(half, carry)] = S.predictions(games, half=half, carry=carry, iters=10)
            pickle.dump(preds, open(cache, "wb"))
    best = min(((k, B) for k in preds for B in (0.25, 0.5, 0.75, 1.0)),
               key=lambda kb: (lambda r: r["brier"] + r["miss"] / 1000)(score(games, train, preds[kb[0]], kb[1])))
    (half, carry), B = best
    show(f"blend half={half} carry={carry} B={B}", score(games, train, preds[(half, carry)], B), score(games, test, preds[(half, carry)], B))
    show("margin rating alone", score(games, train, preds[(half, carry)], 1.0), score(games, test, preds[(half, carry)], 1.0))
