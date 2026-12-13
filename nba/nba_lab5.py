"""NBA test bench 5: plus-minus in player values; playoff mode.  python3 nba/nba_lab5.py [pm|playoffs]"""
import sys
import nba_model as M, nba_players as P


def show(name, a, b):
    print(f"  {name:34} train {a['acc']:.2%} brier {a['brier']:.4f} miss {a['miss']:.2f} | test {b['acc']:.2%} brier {b['brier']:.4f} miss {b['miss']:.2f}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "pm"
    games = M.load(); seasons = {g["season"] for g in games}
    train = set(range(2016, 2025)) & seasons; test = {s for s in seasons if s >= 2025}
    if what == "pm":
        res = []
        for pmw in (0.0, 0.25, 0.5, 1.0):
            box = P.load_box(pmw=pmw)
            short = P.shortfalls_all(games, box)[0]; prior = P.roster_priors(games, box)
            for inj in (4.5, 6.0, 8.0):
                M.run(games, {"INJ": inj}, short, prior)
                a, b = M.score(games, train), M.score(games, test)
                res.append((a["brier"] + a["miss"] / 1000, pmw, inj, a, b))
                if pmw == 0 and inj == 6.0:
                    show("live (no plus-minus)", a, b)
        _, pmw, inj, a, b = min(res, key=lambda x: x[0])
        show(f"best on train PMW={pmw} INJ={inj}", a, b)


def player_ratings(games, box):
    """{game_id: (home strength, away strength)}: total value of the rotation players
    who actually played (the live version uses the injury report)."""
    tr = P.Tracker(); out = {}
    for g in games:
        if not g["completed"] or g["id"] not in box:
            continue
        b = box[g["id"]]
        st = []
        for s in ("home", "away"):
            played = {pid for pid, _, _ in b.get(g[s], [])}
            st.append(sum(max(tr.value(p), 0) for p in played if p in tr.player))
        out[g["id"]] = tuple(st)
        for s in ("home", "away"):
            tr.add(g["season"], g[s], b.get(g[s], []))
    return out


def score_blend(games, seasons, ps, K, B, hca=2.2):
    n = right = 0; brier = miss = 0.0
    epp = M.PARAMS["ELO_PER_PT"]
    for g in games:
        if g["season"] not in seasons or not g["completed"] or g["home_score"] is None or g["home_score"] == g["away_score"] or g["id"] not in ps:
            continue
        sh, sa = ps[g["id"]]
        pm = K * (sh - sa) + (0 if g["neutral"] else hca)
        m = g["pred_margin"] + B * (pm - g["core_margin"])
        p = M.win_prob(m * epp); actual = g["home_score"] - g["away_score"]
        n += 1; right += (p > 0.5) == (actual > 0); brier += (p - (actual > 0)) ** 2; miss += abs(m - actual)
    return dict(acc=right / n, brier=brier / n, miss=miss / n)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "players":
    box = P.load_box()
    M.run(games, short=P.shortfalls_all(games, box)[0], prior=P.roster_priors(games, box))
    ps = player_ratings(games, box)
    show("live", score_blend(games, train, ps, 0, 0), score_blend(games, test, ps, 0, 0))
    best = min(((K, B) for K in (0.1, 0.15, 0.2, 0.3) for B in (0.15, 0.3, 0.5, 1.0)),
               key=lambda kb: (lambda r: r["brier"] + r["miss"] / 1000)(score_blend(games, train, ps, *kb)))
    show(f"blend K={best[0]} B={best[1]}", score_blend(games, train, ps, *best), score_blend(games, test, ps, *best))
    show(f"player rating alone K={best[0]}", score_blend(games, train, ps, best[0], 1.0), score_blend(games, test, ps, best[0], 1.0))


def score_po(games, seasons, spread=1.0, inj=1.0, hca=0.0):
    """Playoff games only. spread stretches the rating gap (better teams win more often
    when stars play heavy minutes), inj scales the injury effect, hca adds home edge."""
    n = right = 0; brier = miss = 0.0
    epp = M.PARAMS["ELO_PER_PT"]
    for g in games:
        if g["season"] not in seasons or g["stype"] != 3 or not g["completed"] or g["home_score"] is None:
            continue
        injm = g.get("inj", 0) / epp
        m = (g["core_margin"] + hca) * spread + (g["pred_margin"] - g["core_margin"] - injm) + inj * injm
        p = M.win_prob(m * epp); actual = g["home_score"] - g["away_score"]
        n += 1; right += (p > 0.5) == (actual > 0); brier += (p - (actual > 0)) ** 2; miss += abs(m - actual)
    return dict(n=n, acc=right / n, brier=brier / n, miss=miss / n)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "playoffs":
    box = P.load_box()
    M.run(games, short=P.shortfalls_all(games, box)[0], prior=P.roster_priors(games, box))
    tr_po = score_po(games, train); te_po = score_po(games, test)
    print(f"playoff games: train {tr_po['n']}, test {te_po['n']}")
    show("live in playoffs", tr_po, te_po)
    grid = [(s, i, h) for s in (1.0, 1.15, 1.3, 1.5) for i in (1.0, 1.5, 2.0) for h in (0.0, 1.0, 2.0)]
    best = min(grid, key=lambda x: (lambda r: r["brier"] + r["miss"] / 1000)(score_po(games, train, *x)))
    show(f"playoff mode spread={best[0]} inj={best[1]} hca+{best[2]}", score_po(games, train, *best), score_po(games, test, *best))
