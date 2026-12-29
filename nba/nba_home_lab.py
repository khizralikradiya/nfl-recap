"""NBA test: how much is home court worth now?

Home teams won by 3.1 points a game in 2016-17 but only about 1.7 lately. Tests smaller
fixed values, and one that follows the league: the average home margin over the last N games.
Tuned on 2016-2024, judged on 2024-25 onward, with the full live pipeline.
    python3 nba/nba_home_lab.py
"""
import nba_model as M, nba_players as P, nba_srs as S

TRAIN, TEST = set(range(2016, 2025)), {2025, 2026, 2027}

if __name__ == "__main__":
    g = M.load(); box = P.load_box()
    short, prior = P.shortfalls_all(g, box)[0], P.roster_priors(g, box)
    base = S.HCA
    def ev(name, elo_hca, srs_hca):
        """home court in points for each half; a dict means one value per game"""
        S.HCA = base
        srs = S.predictions(g, **M.SRS_SETTINGS)
        fixed = not isinstance(elo_hca, dict)
        M.run(g, {"HCA": elo_hca * M.PARAMS["ELO_PER_PT"]} if fixed else None, short=short, prior=prior)
        for x in g:
            if x["neutral"]:
                continue
            srs[x["id"]] += (srs_hca if fixed else srs_hca[x["id"]]) - base
            if not fixed:
                d = elo_hca[x["id"]] - M.PARAMS["HCA"] / M.PARAMS["ELO_PER_PT"]
                x["pred_margin"] += d; x["core_margin"] += d
        M.blend_srs(g, srs)
        f = lambda r: f"{r['acc']:.2%} brier {r['brier']:.4f} miss {r['miss']:.3f}"
        a, b = M.score(g, TRAIN), M.score(g, TEST)
        print(f"{name:28} train {f(a)} | test {f(b)} ({b['n']} games)", flush=True)
    ev("live now (2.2 points)", 50 / 22.5, base)
    for h in (1.0, 1.4, 1.8, 2.6, 3.0):
        ev(f"fixed {h}", h, h)
    for n in (400, 800, 1200, 2400):
        roll, recent = {}, []
        for x in g:
            w = recent[-n:]
            roll[x["id"]] = (sum(w) + 300 * 2.2) / (len(w) + 300)
            if x["completed"] and not x["neutral"] and x["home_score"] is not None:
                recent.append(x["home_score"] - x["away_score"])
        ev(f"league average, last {n}", roll, roll)
        print("   tonight's value:", round(roll[g[-1]["id"]], 2))
