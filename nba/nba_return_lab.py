"""NBA test: should a player coming back from missed games add points to his team's line?

The live model takes points off when a player sits, but leaves a returning player at his
recent average (played 5 of the last 10 = counts half). This adds back some or all of the
rest, for players worth at least MINPTS points who played at most MAXPLAYED of the last 10.
Uses who actually played, so it's the best case for the idea.
Tuned on 2016-2024, judged on 2024-25 onward.     python3 nba/nba_return_lab.py
"""
import nba_model as M, nba_players as P, nba_srs as S

PTS = M.PARAMS["INJ"] / M.PARAMS["ELO_PER_PT"]


def build(games, box):
    """{game: (home shortfall, away shortfall)} ignoring returns, plus each side's returning players"""
    tr, base, back = P.Tracker(), {}, {}
    for x in games:
        if not x["completed"] or x["id"] not in box:
            continue
        b = box[x["id"]]; sides, rets = [], []
        for s in ("home", "away"):
            t = x[s]; played = {p for p, _, _ in b.get(t, [])}
            use = {p: tr.usual_chance(t, p) for p in tr.rotation(t)}
            sides.append(tr.shortfall(t, {p: (u if p in played else 0.0) for p, u in use.items()}))
            rets.append([(tr.value(p) * PTS, u) for p, u in use.items() if p in played])
        base[x["id"]], back[x["id"]] = tuple(sides), rets
        for s in ("home", "away"):
            tr.add(x["season"], x[s], b.get(x[s], []))
    return base, back


if __name__ == "__main__":
    g = M.load(); box = P.load_box()
    prior, srs = P.roster_priors(g, box), S.predictions(g, **M.SRS_SETTINGS)
    base, back = build(g, box)
    for minpts, maxplayed in ((1, .7), (2, .7), (3, .7), (3, .5)):
        hit = {i for i, r in back.items() if any(v >= minpts and u <= maxplayed for side in r for v, u in side)}
        print(f"\nworth {minpts}+ points, played {maxplayed * 10:.0f} or fewer of last 10")
        for credit in (0, .25, .5, 1):
            short = {i: tuple(b + credit * sum(v / PTS * (1 - u) for v, u in side if v >= minpts and u <= maxplayed)
                              for b, side in zip(base[i], back[i])) for i in base}
            M.run(g, short=short, prior=prior); M.blend_srs(g, srs)
            out = []
            for ss in (set(range(2016, 2025)), {2025, 2026, 2027}):
                r = M.score([x for x in g if x["id"] in hit], ss)
                out.append(f"{r['n']} games {r['acc']:.1%} brier {r['brier']:.4f} miss {r['miss']:.2f}")
            print(f"  credit {credit:4.0%}  train {out[0]} | unseen {out[1]}")
