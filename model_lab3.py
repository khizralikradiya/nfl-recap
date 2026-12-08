"""Model test bench v3: (1) cleaner EPA, (2) against-the-spread record.

1. EPA sources for the "how well they played" half of the ratings:
     epa       all plays (what the live model uses)
     success   success rate instead of EPA
     clean10.. EPA without garbage time (plays where one team's win chance was
               under 10% / 5% / 15% / 20%), from history/epa_clean-YYYY.csv
   For each, the EPA weight is tuned on 2015-2024 (winners first, miss as tiebreak).
2. ATS: for the current model and the margin-tuned model from model_lab2,
   how often the model's side beats the closing spread.

    python3 model_lab3.py
"""
import csv, os
import model_lab2 as L

CLEAN = ["clean05", "clean10", "clean15", "clean20"]
MARGIN_TUNED = dict(half=0, cap=21, k=6, qb=4.0, rest_c=0.1,
                    inj={"OL": 0.25, "WR": 0.75, "RB": 0, "FRONT": 0.75, "DB": 0.5})
CURRENT = dict(half=0, cap=0, k=0, qb=4.0, rest_c=0.0, inj={})

def epa_table(s, source):
    """{(week, team): offense value} for one season and EPA source, or None if missing."""
    if source == "epa":
        return None                                   # games already carry it
    if source == "success":
        p = L.paths(s)[1]
        return {(int(r["week"]), r["team"]): float(r["success"]) / float(r["plays"])
                for r in csv.DictReader(open(p)) if r["side"] == "off" and float(r["plays"]) > 0}
    p = f"history/epa_clean-{s}.csv"
    if not os.path.exists(p):
        return False
    col = "epa_" + source[-2:]
    return {(int(r["week"]), r["team"]): float(r[col]) for r in csv.DictReader(open(p))}

def with_source(games, s, source):
    t = epa_table(s, source)
    if t is None:
        return games
    if t is False:
        return None
    out = []
    for g in games:
        k1, k2 = (g["week"], g["home"]), (g["week"], g["away"])
        out.append(dict(g, epa_m=(t[k1] - t[k2]) if k1 in t and k2 in t else None))
    return out

W = {"p": 0.5, "e": 0.4}
def team_ratings(played, now, half, cap):
    weight = (lambda g: 0.5 ** ((now - g["week"]) / half)) if half else (lambda g: 1.0)
    rp, hp, wp = L.srs(played, lambda g: g["hs"] - g["as"], weight, cap)
    re_, he, _ = L.srs(played, lambda g: g["epa_m"], weight, cap)
    teams = set(rp) | set(re_)
    return {t: W["p"] * rp.get(t, 0) + W["e"] * re_.get(t, 0) for t in teams}, W["p"] * hp + W["e"] * he, wp
L.team_ratings = team_ratings

def ats(preds):
    w = l = p = 0
    for g, m in preds:
        if g["week"] < L.EVAL_FROM or g["spread"] is None or abs(m - g["spread"]) < 0.5:
            continue
        a = g["hs"] - g["as"]
        if a == g["spread"]:
            p += 1
        elif (m > g["spread"]) == (a > g["spread"]):
            w += 1
        else:
            l += 1
    return w, l, p

def preds_for(games, prev, cfg, feats):
    prior = L.final_ratings(prev, cfg["half"], cfg["cap"]) if cfg["k"] and prev else None
    base = L.base_preds(games, cfg["half"], cfg["cap"], cfg["k"], prior)
    return L.apply(base, feats, cfg["qb"], cfg["rest_c"], cfg["inj"])

def evaluate(data, seasons, cfg, feats):
    sc, a = [], [0, 0, 0]
    for s in seasons:
        pr = preds_for(data[s], data.get(s - 1), cfg, feats[s])
        sc.append(L.score(pr))
        for i, v in enumerate(ats(pr)):
            a[i] += v
    return L.total(sc), a

def ats_txt(a):
    return f"ATS {a[0]}-{a[1]}-{a[2]} ({100*a[0]/max(1,a[0]+a[1]):.1f}%)"

if __name__ == "__main__":
    raw = {s: L.load(s) for s in L.TRAIN + L.TEST}
    raw = {s: g for s, g in raw.items() if g}
    feats_raw = {s: L.features(raw[s]) for s in raw}
    train = [s for s in L.TRAIN if s in raw]; test = [s for s in L.TEST if s in raw]

    print("=== 1. EPA source (current model otherwise) ===")
    import sys
    only = sys.argv[1:]
    for source in (only or ["epa", "success"] + CLEAN):
        data = {s: with_source(raw[s], s, source) for s in raw}
        if any(v is None for v in data.values()):
            print(f"{source:8} skipped (run get_epa_clean.py first)")
            continue
        feats = {s: L.features(data[s]) for s in data}
        best, bscore = None, None
        grid = [x / 20 for x in range(0, 21)] if source != "success" else [x * 2.5 for x in range(0, 41)]
        for e in grid:
            W["e"] = e
            t, _ = evaluate(data, train, CURRENT, feats)
            sc = (t["l"] - t["w"]) + t["mae"] / 100
            if bscore is None or sc < bscore:
                best, bscore = e, sc
        W["e"] = best
        tr, atr = evaluate(data, train, CURRENT, feats)
        te, ate = evaluate(data, test, CURRENT, feats)
        print(f"{source:8} weight {best:<5} train {L.fmt(tr)}\n{'':23}test  {L.fmt(te)} | {ats_txt(ate)}")
        W["e"] = 0.4

    if only:
        raise SystemExit
    print("\n=== 2. Against the spread (all-plays EPA) ===")
    for name, cfg in [("current", CURRENT), ("margin-tuned", MARGIN_TUNED)]:
        tr, atr = evaluate(raw, train, cfg, feats_raw)
        te, ate = evaluate(raw, test, cfg, feats_raw)
        print(f"{name:13} train {ats_txt(atr)} | test {ats_txt(ate)} | test {L.fmt(te)}")
        for s in test:
            _, a = evaluate(raw, [s], cfg, feats_raw)
            print(f"{'':13} {s}: {ats_txt(a)}")
