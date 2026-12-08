"""Model test bench: compares rating models across several seasons.

Every prediction for week N uses only games before week N (no peeking).
Blend weights are chosen on the TRAIN seasons and then judged on the TEST
seasons, so a model can't look good just by fitting the same games it's graded on.

    python3 model_lab.py
"""
import csv, os

TRAIN, TEST = [2023, 2024], [2025, 2026]
START_WEEK = 3

def num(x):
    return None if x in ("", "NA", None) else float(x)

def load(season):
    gpath = f"history/games-{season}.csv" if season != 2026 else "games.csv"
    epath = f"history/epa-{season}.csv" if season != 2026 else "team_epa.csv"
    if not (os.path.exists(gpath) and os.path.exists(epath)):
        return None
    epa = {}
    for r in csv.DictReader(open(epath)):
        epa[(int(r["week"]), r["team"], r["side"])] = (float(r["epa"]), float(r["plays"]))
    games = []
    for r in csv.DictReader(open(gpath)):
        if r["game_type"] != "REG":
            continue
        w, h, a = int(r["week"]), r["home_team"], r["away_team"]
        ho, ao = epa.get((w, h, "off")), epa.get((w, a, "off"))
        games.append({"week": w, "home": h, "away": a, "hs": num(r["home_score"]), "as": num(r["away_score"]),
                      "spread": num(r["spread_line"]), "neutral": r["location"] == "Neutral",
                      # EPA margin: home offense EPA minus away offense EPA (both in points)
                      "epa_m": None if ho is None or ao is None else ho[0] - ao[0]})
    return games

def srs(played, key):
    """Opponent-adjusted ratings from home margins (key = 'pts' or 'epa')."""
    ms = []
    for g in played:
        m = g["hs"] - g["as"] if key == "pts" else g["epa_m"]
        if m is not None:
            ms.append((g, m))
    if not ms:
        return {}, 0.0
    home = [m for g, m in ms if not g["neutral"]]
    hfa = max(0.0, min(sum(home) / len(home), 4.0)) if home else 0.0
    by = {}
    for g, m in ms:
        m -= 0 if g["neutral"] else hfa
        by.setdefault(g["home"], []).append((m, g["away"]))
        by.setdefault(g["away"], []).append((-m, g["home"]))
    r = {t: 0.0 for t in by}
    for _ in range(200):
        new = {t: sum(m + r[o] for m, o in gs) / len(gs) for t, gs in by.items()}
        mean = sum(new.values()) / len(new)
        new = {t: v - mean for t, v in new.items()}
        done = max(abs(new[t] - r[t]) for t in r) < 1e-6
        r = {t: 0.5 * r[t] + 0.5 * new[t] for t in r}
        if done:
            break
    return r, hfa

def predictions(games, w_epa, scale=1.0):
    """[(game, predicted home margin)] for every week >= START_WEEK."""
    out = []
    last = max((g["week"] for g in games if g["hs"] is not None), default=0)
    for wk in range(START_WEEK, last + 1):
        played = [g for g in games if g["week"] < wk and g["hs"] is not None]
        rp, hp = srs(played, "pts")
        re_, he = srs(played, "epa") if w_epa else ({}, 0.0)
        for g in games:
            if g["week"] != wk or g["hs"] is None:
                continue
            pts = rp.get(g["home"], 0) - rp.get(g["away"], 0) + (0 if g["neutral"] else hp)
            epa = re_.get(g["home"], 0) - re_.get(g["away"], 0) + (0 if g["neutral"] else he)
            out.append((g, (1 - w_epa) * pts + w_epa * scale * epa))
    return out

def score(preds):
    s = {"win": [0, 0], "vegas": [0, 0], "ats": [0, 0, 0], "err": 0.0, "verr": 0.0, "n": 0, "vn": 0}
    for g, p in preds:
        m = g["hs"] - g["as"]
        if m == 0:                    # ties aren't graded (same rule as the site)
            continue
        if p:
            s["win"][0 if (p > 0) == (m > 0) else 1] += 1
        sp = g["spread"]
        if sp is not None:
            if m and sp:
                s["vegas"][0 if (sp > 0) == (m > 0) else 1] += 1
            if abs(p - sp) >= 0.5:
                s["ats"][2 if m == sp else 0 if (p > sp) == (m > sp) else 1] += 1
            s["verr"] += abs(sp - m); s["vn"] += 1
        s["err"] += abs(p - m); s["n"] += 1
    return s

def fmt(s):
    pct = lambda r: f"{100 * r[0] / (r[0] + r[1]):.1f}%" if r[0] + r[1] else "-"
    return (f"winners {s['win'][0]}-{s['win'][1]} ({pct(s['win'])})  |  vegas favs {pct(s['vegas'])}  |  "
            f"ATS {s['ats'][0]}-{s['ats'][1]}-{s['ats'][2]} ({pct(s['ats'])})  |  avg miss {s['err'] / max(s['n'], 1):.2f} pts"
            f" (vegas {s['verr'] / max(s['vn'], 1):.2f})")

def combine(scores):
    t = {"win": [0, 0], "vegas": [0, 0], "ats": [0, 0, 0], "err": 0.0, "verr": 0.0, "n": 0, "vn": 0}
    for s in scores:
        for k in ("win", "vegas", "ats"):
            t[k] = [a + b for a, b in zip(t[k], s[k])]
        for k in ("err", "verr", "n", "vn"):
            t[k] += s[k]
    return t

if __name__ == "__main__":
    data = {s: load(s) for s in TRAIN + TEST}
    missing = [s for s, g in data.items() if g is None]
    if missing:
        print("Missing seasons:", missing, "- run: python3 get_history.py")
    have = [s for s in data if data[s]]
    grid = [(w, k) for w in (0, 0.25, 0.5, 0.75, 1.0) for k in (0.8, 1.0, 1.2)]
    grid = [(0, 1.0)] + [g for g in grid if g[0] > 0]
    train = [s for s in TRAIN if s in have] or have
    # pick the blend with the smallest average miss on the training seasons
    results = {g: combine([score(predictions(data[s], *g)) for s in train]) for g in grid}
    best = min(results, key=lambda g: results[g]["err"] / results[g]["n"])
    print(f"Training seasons {train}:")
    for g in grid:
        tag = "current model (points only)" if g == (0, 1.0) else f"EPA weight {g[0]:.2f}, scale {g[1]}"
        print(f"  {tag:32} {fmt(results[g])}{'   <- best' if g == best else ''}")
    print(f"\nTest seasons (never used to pick the blend):")
    for s in [s for s in TEST if s in have]:
        print(f"  {s} current:  {fmt(score(predictions(data[s], 0)))}")
        print(f"  {s} EPA mix:  {fmt(score(predictions(data[s], *best)))}")
