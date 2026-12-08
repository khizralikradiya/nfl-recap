"""Model test bench v2: tunes every factor on TRAIN seasons, judges on TEST seasons.

Factors: recent-game weighting, blowout cap, head start from last season,
backup-QB adjustment, rest days, and non-QB injuries (players listed Out).
Every prediction for week N uses only information available before week N.

    python3 model_lab2.py
"""
import csv, os, itertools, statistics as st
from collections import Counter

TRAIN = list(range(2015, 2025))
TEST = [2025, 2026]
EVAL_FROM = 3
GROUPS = {"OL": {"T", "G", "C", "OT", "OG", "OL"}, "WR": {"WR", "TE"}, "RB": {"RB", "FB"},
          "FRONT": {"DE", "DT", "NT", "LB", "OLB", "ILB", "MLB", "EDGE", "DL"}, "DB": {"CB", "S", "DB", "FS", "SS"}}

def num(x):
    return None if x in ("", "NA", None) else float(x)

def paths(s):
    if s == 2026:
        return "games.csv", "team_epa.csv", "injuries.csv"
    return f"history/games-{s}.csv", f"history/epa-{s}.csv", f"history/injuries-{s}.csv"

def load(s):
    gp, ep, ip = paths(s)
    if not (os.path.exists(gp) and os.path.exists(ep)):
        return None
    epa = {(int(r["week"]), r["team"]): float(r["epa"]) for r in csv.DictReader(open(ep)) if r["side"] == "off"}
    outs = {}
    if os.path.exists(ip):
        for r in csv.DictReader(open(ip)):
            if r.get("report_status") != "Out" or r.get("game_type", "REG") != "REG":
                continue
            grp = next((k for k, v in GROUPS.items() if r.get("position") in v), None)
            if grp:
                try:
                    outs.setdefault((int(r["week"]), r["team"]), Counter())[grp] += 1
                except ValueError:
                    pass
    games = []
    for r in csv.DictReader(open(gp)):
        if r["game_type"] != "REG":
            continue
        w, h, a = int(r["week"]), r["home_team"], r["away_team"]
        games.append({"week": w, "home": h, "away": a, "hs": num(r["home_score"]), "as": num(r["away_score"]),
                      "spread": num(r["spread_line"]), "neutral": r["location"] == "Neutral",
                      "hqb": r.get("home_qb_id") or "", "aqb": r.get("away_qb_id") or "",
                      "hrest": num(r.get("home_rest")), "arest": num(r.get("away_rest")),
                      "epa_m": (epa[(w, h)] - epa[(w, a)]) if (w, h) in epa and (w, a) in epa else None,
                      "hout": outs.get((w, h), Counter()), "aout": outs.get((w, a), Counter())})
    return games

def srs(played, margin, weight, cap):
    ms = []
    for g in played:
        m = margin(g)
        if m is None:
            continue
        if cap:
            m = max(-cap, min(cap, m))
        ms.append((g, m, weight(g)))
    if not ms:
        return {}, 0.0, {}
    hw = [(m, w) for g, m, w in ms if not g["neutral"]]
    hfa = sum(m * w for m, w in hw) / sum(w for m, w in hw) if hw else 0.0
    hfa = max(0.0, min(hfa, 4.0))
    by = {}
    for g, m, w in ms:
        m -= 0 if g["neutral"] else hfa
        by.setdefault(g["home"], []).append((m, g["away"], w))
        by.setdefault(g["away"], []).append((-m, g["home"], w))
    r = {t: 0.0 for t in by}
    for _ in range(120):
        new = {t: sum(w * (m + r[o]) for m, o, w in gs) / sum(w for _, _, w in gs) for t, gs in by.items()}
        mean = sum(new.values()) / len(new)
        new = {t: v - mean for t, v in new.items()}
        done = max(abs(new[t] - r[t]) for t in r) < 1e-5
        r = {t: 0.5 * r[t] + 0.5 * new[t] for t in r}
        if done:
            break
    wsum = {t: sum(w for _, _, w in gs) for t, gs in by.items()}
    return r, hfa, wsum

def team_ratings(played, now, half, cap):
    weight = (lambda g: 0.5 ** ((now - g["week"]) / half)) if half else (lambda g: 1.0)
    rp, hp, wp = srs(played, lambda g: g["hs"] - g["as"], weight, cap)
    re_, he, _ = srs(played, lambda g: g["epa_m"], weight, cap)
    teams = set(rp) | set(re_)
    r = {t: 0.5 * rp.get(t, 0) + 0.4 * re_.get(t, 0) for t in teams}
    return r, 0.5 * hp + 0.4 * he, wp

def base_preds(games, half, cap, k, prior):
    """[(game, rating margin)] for each played week >= 1, using only earlier games."""
    out, last = [], max((g["week"] for g in games if g["hs"] is not None), default=0)
    for wk in range(1, last + 1):
        played = [g for g in games if g["week"] < wk and g["hs"] is not None]
        r, hfa, wsum = team_ratings(played, wk, half, cap) if played else ({}, 2.0, {})
        if k and prior:
            teams = set(r) | set(prior)
            r = {t: (wsum.get(t, 0) * r.get(t, 0) + k * prior.get(t, 0)) / (wsum.get(t, 0) + k) for t in teams}
            if not played:
                hfa = 2.0
        for g in games:
            if g["week"] == wk and g["hs"] is not None:
                out.append((g, r.get(g["home"], 0) - r.get(g["away"], 0) + (0 if g["neutral"] else hfa)))
    return out

def final_ratings(games, half, cap, rho=0.6):
    played = [g for g in games if g["hs"] is not None]
    last = max(g["week"] for g in played)
    r, _, _ = team_ratings(played, last + 1, half, cap)
    return {t: rho * v for t, v in r.items()}

def usual_qb(games, team, wk):
    gs = sorted((g for g in games if g["week"] < wk and g["hs"] is not None and team in (g["home"], g["away"])),
                key=lambda g: g["week"])[-4:]
    c, last = Counter(), {}
    for g in gs:
        q = g["hqb"] if g["home"] == team else g["aqb"]
        if q:
            c[q] += 1; last[q] = g["week"]
    if not c:
        return None, 0, c
    q = max(c, key=lambda x: (c[x], last[x]))
    return q, c[q], c

def features(games):
    """Per game: backup-QB flags, rest difference, Out counts by group (home minus away)."""
    f = {}
    for g in games:
        if g["hs"] is None:
            continue
        flags = []
        for side, qk in (("home", "hqb"), ("away", "aqb")):
            main, n, c = usual_qb(games, g[side], g["week"])
            q = g[qk]
            flags.append(bool(main and n >= 3 and q and q != main and c.get(q, 0) < n))
        rest = 0.0
        if g["hrest"] is not None and g["arest"] is not None:
            rest = max(-7.0, min(7.0, g["hrest"] - g["arest"]))
        inj = {k: g["hout"].get(k, 0) - g["aout"].get(k, 0) for k in GROUPS}
        f[id(g)] = (flags[0], flags[1], rest, inj)
    return f

def apply(base, feats, qb, rest_c, inj_w):
    out = []
    for g, m in base:
        hb, ab, rest, inj = feats[id(g)]
        m += (-qb if hb else 0) + (qb if ab else 0) + rest_c * rest - sum(inj_w.get(k, 0) * v for k, v in inj.items())
        out.append((g, m))
    return out

def score(preds):
    w = l = v = vl = 0; err = []
    for g, p in preds:
        if g["week"] < EVAL_FROM:
            continue
        m = g["hs"] - g["as"]
        if m == 0:
            continue
        err.append(abs(p - m))
        if p:
            w += (p > 0) == (m > 0); l += (p > 0) != (m > 0)
        if g["spread"]:
            v += (g["spread"] > 0) == (m > 0); vl += (g["spread"] > 0) != (m > 0)
    return {"w": w, "l": l, "v": v, "vl": vl, "mae": st.mean(err) if err else 0, "n": len(err)}

def total(scores):
    t = {"w": 0, "l": 0, "v": 0, "vl": 0, "n": 0, "e": 0.0}
    for s in scores:
        for k in ("w", "l", "v", "vl", "n"):
            t[k] += s[k]
        t["e"] += s["mae"] * s["n"]
    t["mae"] = t["e"] / t["n"] if t["n"] else 0
    return t

def fmt(t):
    return (f"winners {t['w']}-{t['l']} ({100*t['w']/(t['w']+t['l']):.1f}%) | vegas favs {100*t['v']/(t['v']+t['vl']):.1f}% | "
            f"avg miss {t['mae']:.2f}")

if __name__ == "__main__":
    data = {s: load(s) for s in TRAIN + TEST}
    have = {s: g for s, g in data.items() if g}
    train = [s for s in TRAIN if s in have]; test = [s for s in TEST if s in have]
    print("seasons loaded:", sorted(have), "| injuries:", [s for s in have if any(g["hout"] for g in have[s])])
    feats = {s: features(have[s]) for s in have}
    cache = {}
    def base(s, half, cap, k):
        key = (s, half, cap, k)
        if key not in cache:
            prior = final_ratings(have[s - 1], half, cap) if k and (s - 1) in have else None
            cache[key] = base_preds(have[s], half, cap, k, prior)
        return cache[key]
    def run(seasons, half, cap, k, qb, rest_c, inj_w):
        return total([score(apply(base(s, half, cap, k), feats[s], qb, rest_c, inj_w)) for s in seasons])

    current = dict(half=0, cap=0, k=0, qb=4.0, rest_c=0.0, inj={})
    print("\nCURRENT LIVE MODEL")
    print("  train:", fmt(run(train, current["half"], current["cap"], current["k"], current["qb"], 0, {})))
    print("  test: ", fmt(run(test, current["half"], current["cap"], current["k"], current["qb"], 0, {})))

    best = dict(current)
    import sys
    GOAL = sys.argv[1] if len(sys.argv) > 1 else "winners"
    def obj(cfg):
        t = run(train, cfg["half"], cfg["cap"], cfg["k"], cfg["qb"], cfg["rest_c"], cfg["inj"])
        # lower is better: winners -> fewer wrong picks (miss as a tiebreak); miss -> average miss
        return (t["l"] - t["w"]) + t["mae"] / 100 if GOAL == "winners" else t["mae"]
    grids = {"half": [0, 4, 6, 8, 12], "cap": [0, 21, 28], "k": [0, 2, 4, 6], "qb": [2, 3, 4, 5, 6],
             "rest_c": [0, 0.1, 0.2, 0.3]}
    for rnd in range(2):
        for name, vals in grids.items():
            scores = {v: obj(dict(best, **{name: v})) for v in vals}
            best[name] = min(scores, key=scores.get)
            print(f"  tuned {name:6} -> {best[name]}   (score {scores[best[name]]:.3f})")
        for grp in GROUPS:
            scores = {v: obj(dict(best, inj=dict(best["inj"], **{grp: v}))) for v in (0, 0.25, 0.5, 0.75, 1.0)}
            best["inj"] = dict(best["inj"], **{grp: min(scores, key=scores.get)})
            print(f"  tuned inj {grp:5} -> {best['inj'][grp]}   (score {scores[best['inj'][grp]]:.3f})")
    print("\nBEST ON TRAIN:", best)
    print("  train:", fmt(run(train, best["half"], best["cap"], best["k"], best["qb"], best["rest_c"], best["inj"])))
    print("  test: ", fmt(run(test, best["half"], best["cap"], best["k"], best["qb"], best["rest_c"], best["inj"])))
    for s in test:
        print(f"   {s} current:", fmt(run([s], 0, 0, 0, 4.0, 0, {})))
        print(f"   {s} best:   ", fmt(run([s], best["half"], best["cap"], best["k"], best["qb"], best["rest_c"], best["inj"])))
