"""Tests a backup-QB adjustment and weather on top of the rating model (4 seasons)."""
import csv
import model_lab as L

def load(season):
    path = f"history/games-{season}.csv" if season != 2026 else "games.csv"
    g = L.load(season)
    extra = {}
    for r in csv.DictReader(open(path)):
        if r["game_type"] == "REG":
            extra[(int(r["week"]), r["home_team"])] = r
    for x in g:
        r = extra[(x["week"], x["home"])]
        x["hqb"], x["aqb"] = r["home_qb_id"], r["away_qb_id"]
        x["temp"], x["wind"] = L.num(r["temp"]), L.num(r["wind"])
        x["roof"] = r["roof"]
    return g

def starters(games, team, before):
    c = {}
    for g in games:
        if g["week"] >= before or g["hs"] is None: continue
        q = g["hqb"] if g["home"] == team else g["aqb"] if g["away"] == team else None
        if q: c[q] = c.get(q, 0) + 1
    return c

def preds(games, w_epa, penalty):
    out = []
    base = {(g["week"], g["home"]): p for g, p in L.predictions(games, w_epa, 1.0 if w_epa == 0 else 0.8)}
    for g in games:
        k = (g["week"], g["home"])
        if k not in base: continue
        p = base[k]
        for team, qb, sign in ((g["home"], g["hqb"], -1), (g["away"], g["aqb"], 1)):
            c = starters(games, team, g["week"])
            if c and qb:
                main, n = max(c.items(), key=lambda kv: kv[1])
                if n >= 3 and qb != main and c.get(qb, 0) < n:
                    p += sign * penalty          # home backup lowers home margin; away backup raises it
        out.append((g, p))
    return out

def main():
    data = {s: load(s) for s in (2023, 2024, 2025, 2026)}
    # how often does a team start a backup QB?
    tot = bk = 0
    for s, gs in data.items():
        for g in gs:
            if g["week"] < 3 or g["hs"] is None: continue
            for team, qb in ((g["home"], g["hqb"]), (g["away"], g["aqb"])):
                c = starters(gs, team, g["week"]); tot += 1
                if c and qb:
                    main, n = max(c.items(), key=lambda kv: kv[1])
                    if n >= 3 and qb != main and c.get(qb, 0) < n: bk += 1
    print(f"team-games with a backup QB starting: {bk} of {tot} ({100*bk/tot:.1f}%)")

    for w in (0, 0.5):
        print(f"\n== base model: {'points only' if w == 0 else '50/50 EPA blend'}")
        for pen in (0, 2, 3, 4, 5, 6):
            tr = L.combine([L.score(preds(data[s], w, pen)) for s in (2023, 2024)])
            te = L.combine([L.score(preds(data[s], w, pen)) for s in (2025, 2026)])
            print(f"  backup-QB penalty {pen} pts | train: {L.fmt(tr)[:60]}  | test: {L.fmt(te)[:60]}")
            print(f"        train miss {tr['err']/tr['n']:.2f}  test miss {te['err']/te['n']:.2f}")

    # weather: does bad weather change how wrong the model is, or scoring?
    print("\n== weather (all 4 seasons, outdoor games with data)")
    rows = []
    for s, gs in data.items():
        for g, p in L.predictions(gs, 0.5, 0.8):
            if g["temp"] is None or g["wind"] is None: continue
            m = g["hs"] - g["as"]
            rows.append((g["temp"], g["wind"], abs(p - m), g["hs"] + g["as"], p - m))
    import statistics as st
    for label, f in (("wind >= 15 mph", lambda r: r[1] >= 15), ("wind < 15", lambda r: r[1] < 15),
                     ("temp <= 32F", lambda r: r[0] <= 32), ("temp > 32F", lambda r: r[0] > 32)):
        sub = [r for r in rows if f(r)]
        print(f"  {label:15} games {len(sub):3}  avg total pts {st.mean(r[3] for r in sub):5.1f}  model miss {st.mean(r[2] for r in sub):5.2f}  home bias {st.mean(r[4] for r in sub):+5.2f}")

if __name__ == "__main__":
    main()
