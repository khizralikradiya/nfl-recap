"""Does adjusting for missing players improve NBA picks?

Backtest uses who ACTUALLY played each game (from box scores), which is close to
what the live injury report tells us right before tip-off.
Train 2016-2024, test 2025 onward.     python3 nba/nba_lab2.py
"""
import itertools
import nba_model as M, nba_players as P


def shortfalls(games, box, repl):
    tr = P.Tracker(repl)
    out = {}
    for g in games:
        if g["id"] not in box:
            continue
        b = box[g["id"]]
        av = {s: {pid: 1.0 for pid, _, _ in b.get(g[s], [])} for s in ("home", "away")}
        out[g["id"]] = (tr.shortfall(g["home"], av["home"]), tr.shortfall(g["away"], av["away"]))
        for s in ("home", "away"):
            tr.add(g["season"], g[s], b.get(g[s], []))
    return out


def main():
    games = M.load()
    box = P.load_box()
    seasons = {g["season"] for g in games}
    train = set(range(2016, 2025)) & seasons
    test = {s for s in seasons if s >= 2025}

    def show(name, r):
        print(f"  {name:6} winners {r['acc']:.2%}  brier {r['brier']:.4f}  avg miss {r['miss']:.2f}")

    M.run(games)
    print("NO INJURY ADJUSTMENT"); show("train", M.score(games, train)); show("test", M.score(games, test))
    best = None
    for repl in (0.35, 0.45, 0.55):
        sh = shortfalls(games, box, repl)
        for c, upd in itertools.product((6, 8, 10, 12), (0, 1)):
            M.run(games, {"INJ": c, "INJ_UPDATE": upd}, sh)
            r = M.score(games, train)
            obj = r["brier"] + r["miss"] / 1000
            if best is None or obj < best[0]:
                best = (obj, repl, c, upd, sh)
    _, repl, c, upd, sh = best
    M.run(games, {"INJ": c, "INJ_UPDATE": upd}, sh)
    print(f"BEST ON TRAIN: replacement {repl}/min, {c} Elo per unit, update with adjustment={upd}")
    show("train", M.score(games, train)); show("test", M.score(games, test))


if __name__ == "__main__":
    main()
