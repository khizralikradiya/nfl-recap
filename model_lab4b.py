"""Opponent-adjusted version (history/qbadj-*.csv). Model test bench v4: rate each QB individually instead of a flat backup penalty.

Live model: a team starting a backup QB loses a flat 4 points.
New idea:   the adjustment is (backup's rating - usual starter's rating) x C points,
            where a QB's rating is his EPA per dropback before that week, blended
            with part of last season (W_LAST) and pulled toward a replacement-level
            value M0 by K dropbacks (so a QB with few snaps counts as replacement).

Tuned on 2015-2024, judged on 2025-2026, using the live EPA (garbage time removed).
Needs history/qb-YYYY.csv from get_qb_epa.py.

    python3 model_lab4.py
"""
import csv, os, itertools
from collections import defaultdict
import model_lab2 as L
import model_lab3 as M          # patches team ratings to use the W weights

DB = 35                          # dropbacks in a typical game

def load_qb(s):
    p = f"history/qbadj-{s}.csv"
    if not os.path.exists(p):
        return None
    d = defaultdict(lambda: [0.0, 0.0])
    for r in csv.DictReader(open(p)):
        k = (int(r["week"]), r["qb_id"])
        d[k][0] += float(r["dropbacks"]); d[k][1] += float(r["qb_epa"])
    return d

def totals_before(qb, wk):
    t = defaultdict(lambda: [0.0, 0.0])
    for (w, q), (n, e) in qb.items():
        if w < wk:
            t[q][0] += n; t[q][1] += e
    return t

def qb_cases(games, qb_now, qb_last):
    """For each played game with a backup starting: (game, side sign, starter totals, usual totals)."""
    last = totals_before(qb_last, 99) if qb_last else {}
    cache, out = {}, {}
    for g in games:
        if g["hs"] is None:
            continue
        wk = g["week"]
        if wk not in cache:
            cache[wk] = totals_before(qb_now, wk)
        now = cache[wk]
        cases = []
        for side, qk, sign in (("home", "hqb", 1), ("away", "aqb", -1)):
            main, n, c = L.usual_qb(games, g[side], wk)
            q = g[qk]
            if main and n >= 3 and q and q != main and c.get(q, 0) < n:
                cases.append((sign, now.get(q, [0, 0]), last.get(q, [0, 0]), now.get(main, [0, 0]), last.get(main, [0, 0])))
        out[id(g)] = cases
    return out

def rating(now, last, w_last, k, m0):
    n = now[0] + w_last * last[0]; e = now[1] + w_last * last[1]
    return (e + k * m0) / (n + k)

def apply_qb(base, cases, c, w_last, k, m0, flat=None):
    out = []
    for g, m in base:
        for sign, sn, sl, un, ul in cases.get(id(g), []):
            if flat is not None:
                m -= sign * flat
            else:
                m += sign * c * DB * (rating(sn, sl, w_last, k, m0) - rating(un, ul, w_last, k, m0))
        out.append((g, m))
    return out

def summarize(preds_by_season, seasons):
    t = L.total([L.score(preds_by_season[s]) for s in seasons])
    a = [0, 0, 0]
    for s in seasons:
        for i, v in enumerate(M.ats(preds_by_season[s])):
            a[i] += v
    return t, a

if __name__ == "__main__":
    raw = {s: L.load(s) for s in L.TRAIN + L.TEST}
    data = {s: M.with_source(g, s, "clean15") for s, g in raw.items() if g}
    qb = {s: load_qb(s) for s in range(2014, 2027)}
    missing = [s for s in data if not qb.get(s)]
    if missing:
        raise SystemExit(f"missing history/qb files for {missing}: run python3 get_qb_epa.py first")
    train = [s for s in L.TRAIN if s in data]; test = [s for s in L.TEST if s in data]
    M.W["e"] = 0.4
    base = {s: L.base_preds(data[s], 0, 0, 0, None) for s in data}
    cases = {s: qb_cases(data[s], qb[s], qb.get(s - 1)) for s in data}
    n_cases = {s: sum(len(v) for v in cases[s].values()) for s in data}
    print("backup-QB starts per season:", n_cases)

    flat = {s: apply_qb(base[s], cases[s], 0, 0, 0, 0, flat=4.0) for s in data}
    tr, atr = summarize(flat, train); te, ate = summarize(flat, test)
    print(f"\nLIVE (flat 4 pts)   train {L.fmt(tr)}\n                    test  {L.fmt(te)} | {M.ats_txt(ate)}")

    best, bkey = None, None
    for c, w_last, k, m0 in itertools.product([0.5, 0.75, 1.0, 1.25, 1.5, 2.0], [0, 0.5, 1.0],
                                              [50, 100, 200, 400, 800], [-0.25, -0.15, -0.10, -0.05, 0.0]):
        pr = {s: apply_qb(base[s], cases[s], c, w_last, k, m0) for s in train}
        t, _ = summarize(pr, train)
        key = (t["l"] - t["w"]) + t["mae"] / 100
        if bkey is None or key < bkey:
            best, bkey = (c, w_last, k, m0), key
    c, w_last, k, m0 = best
    print(f"\nbest on train: C={c} W_LAST={w_last} K={k} M0={m0}")
    new = {s: apply_qb(base[s], cases[s], c, w_last, k, m0) for s in data}
    tr, atr = summarize(new, train); te, ate = summarize(new, test)
    print(f"PER-QB RATINGS      train {L.fmt(tr)}\n                    test  {L.fmt(te)} | {M.ats_txt(ate)}")
    # Only the games with a backup starting, where the two versions differ
    for name, pr in (("flat", flat), ("per-QB", new)):
        w = l = 0; err = []
        for s in test:
            for (g, m) in pr[s]:
                if cases[s].get(id(g)) and g["week"] >= L.EVAL_FROM and g["hs"] != g["as"]:
                    a = g["hs"] - g["as"]; w += (m > 0) == (a > 0); l += (m > 0) != (a > 0); err.append(abs(m - a))
        print(f"  test games with a backup QB, {name:6}: {w}-{l}, avg miss {sum(err)/max(1,len(err)):.2f}")
