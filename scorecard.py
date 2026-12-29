"""Locked picks against Vegas, on exactly the same games.

Each row: home margin the model predicted, home margin Vegas predicted, the real margin, and
the home win chance from each. Games Vegas called even are left out, so both sides
always have a pick.
"""
import math
import versions as VER

NFL_SPREAD = 11.0      # how far NFL results land from the Vegas line (fit on 2015-2024, nfl_vegas_lab.py)


def nfl_rows(games):
    import calibration as CAL, predict as P
    out = []
    for wk in sorted({g["week"] for g in games if g["hs"] is not None}):
        locks = P.load_locks(wk, full=True)
        for g in games:
            pick = locks.get((g["away"], g["home"]))
            if g["week"] != wk or not pick or g["hs"] is None or g["hs"] == g["as"] or not g["spread"]:
                continue
            m = float(pick["model_margin"]); p = CAL.win_prob(m, wk)
            out.append(dict(model=m, vegas=g["spread"], actual=g["hs"] - g["as"], p_model=p if m > 0 else 1 - p,
                            p_vegas=0.5 * (1 + math.erf(g["spread"] / (NFL_SPREAD * math.sqrt(2)))),
                            model_home=m > 0, version=VER.of("NFL", pick)))
    return out


def nba_rows(graded):
    """graded: nba_view.graded() rows. Lines there are from the home side (-3.5 = home favored)."""
    import nba_model as M
    out = []
    for r in graded:
        if r["vegas_line"] in ("", None) or float(r["vegas_line"]) == 0:
            continue
        home = r["pick"] == r["home"]; v = -float(r["vegas_line"])
        out.append(dict(model=-float(r["model_line"]), vegas=v, actual=r["margin"], model_home=home,
                        p_model=float(r["prob"]) if home else 1 - float(r["prob"]),
                        p_vegas=M.win_prob(v * M.PARAMS["ELO_PER_PT"]), version=VER.of("NBA", r)))
    return out


def summary(rows):
    n = len(rows)
    won = lambda r: r["actual"] > 0
    m = [r["model_home"] == won(r) for r in rows]; v = [(r["vegas"] > 0) == won(r) for r in rows]
    return dict(n=n, model=sum(m), vegas=sum(v),
                only_model=sum(a and not b for a, b in zip(m, v)), only_vegas=sum(b and not a for a, b in zip(m, v)),
                model_miss=sum(abs(r["model"] - r["actual"]) for r in rows) / n,
                vegas_miss=sum(abs(r["vegas"] - r["actual"]) for r in rows) / n,
                model_brier=sum((r["p_model"] - won(r)) ** 2 for r in rows) / n,
                vegas_brier=sum((r["p_vegas"] - won(r)) ** 2 for r in rows) / n)


def luck(a, b):
    """Chance of a split at least this lopsided if both were equally good (exact sign test)."""
    n = a + b
    if not n:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(max(a, b), n + 1)) / 2 ** n)


def card(rows, V, uid, when):
    """Page card: same-games table, plus a tab with the record of each model version."""
    if not rows:
        return ""
    import html
    s = summary(rows); n = s["n"]
    rec = lambda w: f"{w}-{n - w} ({100 * w / n:.1f}%)"
    table = [["Winners picked", rec(s["model"]), rec(s["vegas"])],
             ["Average miss (points)", f"{s['model_miss']:.1f}", f"{s['vegas_miss']:.1f}"],
             ["Win-chance error (lower is better)", f"{s['model_brier']:.3f}", f"{s['vegas_brier']:.3f}"]]
    d = s["only_model"] + s["only_vegas"]
    note = f"The {n} finished games with a locked pick and a Vegas favorite. {when} "
    if d:
        p = luck(s["only_model"], s["only_vegas"])
        note += f"They picked different winners {d} times: the model was right in {s['only_model']}, Vegas in {s['only_vegas']}. "
        if s["only_model"] == s["only_vegas"]:
            note += "Dead even so far."
        else:
            note += (f"If both were equally good, a split that uneven would still happen about {100 * p:.0f}% of the time, so "
                     + ("it's too early to call." if p > 0.05 else "it's probably not just luck."))
    sport = "NFL" if uid.startswith("nfl") else "NBA"
    vt = []
    for ver, since, what in reversed(VER.LOG[sport]):
        rs = [r for r in rows if r["version"] == ver]
        x = summary(rs) if rs else None
        vt.append([ver, since[:10], what, f"{x['model']}-{x['n'] - x['model']}" if x else "—",
                   f"{x['vegas']}-{x['n'] - x['vegas']}" if x else "—"])
    cell = lambda c, v: html.escape(str(v))
    return V.tabs_card("Locked picks vs Vegas, same games",
                       [("Scorecard", ["", "Model", "Vegas"], table),
                        ("By model version", ["Version", "Live from", "What changed", "Model", "Vegas"], vt)], uid, cell, note=note)
