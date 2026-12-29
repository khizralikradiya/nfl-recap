"""Calibration: does a "70% chance" pick actually win about 70% of the time?

Turns each predicted margin into a win chance with a normal curve,
P(win) = Phi(trusted margin / SIGMA). Early in the season the ratings rest on
few games, so only part of the margin is trusted: (week - 1) / RAMP of it,
reaching full trust by Week RAMP + 1. SIGMA and RAMP were fit on 2015-2024
only (fit_params), then checked on 2025-2026. Past seasons are saved once to
history/calibration.csv; the current season is added live at build time.
"""
import csv, json, math, os
import predict as P

SIGMA = 13.0          # how far real margins land from the prediction (fit on 2015-2024)
RAMP = 12             # weeks of games before the margin is fully trusted (fit on 2015-2024)
TRAIN = range(2015, 2025)
HIST = "history/calibration.csv"
BINS = [(50, 55), (55, 60), (60, 65), (65, 70), (70, 75), (75, 80), (80, 101)]

def win_prob(margin, week, sigma=SIGMA, ramp=RAMP):
    """Chance the model's pick wins, given its predicted margin and the week."""
    n = max(week - 1, 0)
    m = abs(margin) * min(n, ramp) / ramp
    return 0.5 * (1 + math.erf(m / (sigma * math.sqrt(2))))

def season_rows(season, games_path, epa_path, inj_path, start_week=3, types=P.REG_ONLY):
    games = P.load_games(games_path, epa_path, types)
    old = P.load_injuries
    P.load_injuries = lambda path="injuries.csv": old(inj_path)
    try:
        out = []
        last = max((g["week"] for g in games if g["hs"] is not None), default=0)
        for wk in range(start_week, last + 1):
            for p in P.predict(games, wk):
                if p["hs"] is None or p["hs"] == p["as"] or abs(p["model"]) < 1e-9:
                    continue
                actual = p["hs"] - p["as"]
                out.append({"season": season, "week": wk, "margin": round(p["model"], 3),
                            "right": int((p["model"] > 0) == (actual > 0))})
        return out
    finally:
        P.load_injuries = old

def fit_params(rows):
    """SIGMA and RAMP that make the win chances fit the results best (max likelihood)."""
    def ll(sr):
        t = 0
        for r in rows:
            p = min(max(win_prob(r["margin"], r["week"], *sr), 1e-6), 1 - 1e-6)
            t += math.log(p if r["right"] else 1 - p)
        return t
    return max(((s / 2, n) for s in range(16, 61) for n in range(2, 18)), key=ll)

def build_history():
    rows = []
    for s in range(2015, 2026):
        rows += season_rows(s, f"history/games-{s}.csv", f"history/epa15-{s}.csv", f"history/injuries-{s}.csv")
        print(s, len(rows))
    with open(HIST, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["season", "week", "margin", "right"])
        w.writeheader(); w.writerows(rows)

def load_history():
    if not os.path.exists(HIST):
        return []
    return [{"season": int(r["season"]), "week": int(r["week"]), "margin": float(r["margin"]),
             "right": int(r["right"])} for r in csv.DictReader(open(HIST))]

def bins(rows):
    out = []
    for lo, hi in BINS:
        sel = [r for r in rows if lo <= 100 * win_prob(r["margin"], r["week"]) < hi]
        if sel:
            exp = 100 * sum(win_prob(r["margin"], r["week"]) for r in sel) / len(sel)
            act = 100 * sum(r["right"] for r in sel) / len(sel)
            out.append({"label": f"{lo}-{hi - 1 if hi <= 100 else 100}%" if hi <= 100 else f"{lo}%+",
                        "expected": round(exp, 1), "actual": round(act, 1),
                        "games": len(sel), "wins": sum(r["right"] for r in sel)})
    return out

def brier(rows):
    return sum((win_prob(r["margin"], r["week"]) - r["right"]) ** 2 for r in rows) / len(rows)

def current_rows():
    return season_rows(2026, "games.csv", "team_epa.csv", "injuries.csv", types=P.ALL_GAMES)

if __name__ == "__main__":
    import sys
    if "--build" in sys.argv or not os.path.exists(HIST):
        build_history()
    hist = load_history()
    cur = current_rows()
    train = [r for r in hist if r["season"] in TRAIN]
    print("fit on 2015-2024 (sigma, ramp):", fit_params(train), " in use:", (SIGMA, RAMP))
    for name, rows in [("train 2015-24", train), ("test 2025-26", [r for r in hist if r["season"] == 2025] + cur),
                       ("2026 only", cur), ("all", hist + cur)]:
        print(f"\n{name}: {len(rows)} games, brier {brier(rows):.4f} (coin flip 0.2500)")
        for b in bins(rows):
            print(f"  {b['label']:8} predicted {b['expected']:5.1f}%  actual {b['actual']:5.1f}%  ({b['wins']}/{b['games']})")

def card_html():
    """Model-tab card: predicted win chance vs how often those picks actually won."""
    hist, cur = load_history(), current_rows()
    views = {"test": ("2025-26 (never seen)", [r for r in hist if r["season"] == 2025] + cur),
             "all": ("All seasons, 2015-26", hist + cur),
             "now": ("This season", cur)}
    data = {}
    for k, (label, rows) in views.items():
        data[k] = {"label": label, "bins": bins(rows), "games": len(rows),
                   "brier": round(brier(rows), 3)}
    opts = "".join(f'<option value="{k}">{v["label"]}</option>' for k, v in data.items())
    return (f'<div class="card"><h2 class="sec">Is the model\'s confidence honest?</h2>'
            f'<p class="sub">Each pick gets a win chance from its predicted margin. Bars show how often picks in each '
            f'range actually won; the line is where they should land. Bars near the line mean a "70%" pick really '
            f'wins about 70% of the time. The settings were fit on 2015-2024 only.</p>'
            f'<select id="calpick" onchange="drawCal(this.value)">{opts}</select>'
            f'<div class="chart"><canvas id="calib"></canvas></div>'
            f'<p class="sub" id="calnote"></p></div>'
            f'<script>const CAL_DATA = {json.dumps(data)};</script>')
