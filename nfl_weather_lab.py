"""NFL test: does weather change who wins (or how sure we should be)?

Uses the live model's predicted margins for 2015-2026 and nflverse's game-day
temperature, wind and roof. Ideas, each tuned on 2015-2024 and judged on 2025-2026:
  WIND: shrink the predicted margin in strong wind (more randomness)
  COLD: extra edge for the home team in cold outdoor games
Score: winners picked, Brier score of the win chances, average miss.
    python3 nfl_weather_lab.py
"""
import csv, os, pickle
import predict as P, calibration as C

CACHE = "/tmp/nfl_rows_v2.pkl"


def rows():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    out = []
    for s in range(2015, 2027):
        gpath = f"history/games-{s}.csv" if s < 2026 else "games.csv"
        epath = f"history/epa15-{s}.csv"
        ipath = f"history/injuries-{s}.csv" if os.path.exists(f"history/injuries-{s}.csv") else "injuries.csv"
        wx = {(int(r["week"]), r["home_team"]): r for r in csv.DictReader(open(gpath)) if r["game_type"] == "REG"}
        games = P.load_games(gpath, epath)
        old = P.load_injuries
        P.load_injuries = lambda path="injuries.csv", ip=ipath: old(ip)
        try:
            last = max((g["week"] for g in games if g["hs"] is not None), default=0)
            for wk in range(3, last + 1):
                for p in P.predict(games, wk):
                    if p["hs"] is None or p["hs"] == p["as"]:
                        continue
                    w = wx.get((wk, p["home"]), {})
                    num = lambda x: float(x) if x not in ("", "NA", None) else None
                    out.append({"season": s, "week": wk, "home": p["home"], "away": p["away"], "margin": p["model"],
                                "actual": p["hs"] - p["as"], "wind": num(w.get("wind")),
                                "temp": num(w.get("temp")), "roof": w.get("roof", "")})
        finally:
            P.load_injuries = old
        print(s, "done", flush=True)
    pickle.dump(out, open(CACHE, "wb"))
    return out


def score(rs, wind_k=0.0, cold=0.0):
    n = right = 0; brier = miss = 0.0
    for r in rs:
        m = r["margin"]
        outdoor = r["roof"] in ("outdoors", "open")
        if outdoor and r["wind"] is not None and wind_k:
            m *= max(1 - wind_k * max(r["wind"] - 10, 0), 0.3)
        if outdoor and r["temp"] is not None and r["temp"] < 40 and cold:
            m += cold
        p = C.win_prob(m, r["week"])            # chance the model's pick wins
        pick_won = (m > 0) == (r["actual"] > 0)
        n += 1; right += pick_won
        brier += (p - pick_won) ** 2; miss += abs(m - r["actual"])
    return dict(n=n, acc=right / n, brier=brier / n, miss=miss / n)


if __name__ == "__main__":
    rs = rows()
    train = [r for r in rs if r["season"] < 2025]; test = [r for r in rs if r["season"] >= 2025]
    windy = [r for r in rs if r["wind"] is not None and r["wind"] >= 15 and r["roof"] in ("outdoors", "open")]
    cold = [r for r in rs if r["temp"] is not None and r["temp"] < 40 and r["roof"] in ("outdoors", "open")]
    print(f"{len(rs)} games; {len(windy)} with wind 15+ mph; {len(cold)} below 40F outdoors")
    def show(name, a, b):
        print(f"  {name:28} train {a['acc']:.1%} brier {a['brier']:.4f} miss {a['miss']:.2f} | "
              f"test {b['acc']:.1%} brier {b['brier']:.4f} miss {b['miss']:.2f}")
    show("live model", score(train), score(test))
    best = min(((k, c) for k in (0, 0.01, 0.02, 0.03, 0.05) for c in (0, 0.5, 1, 1.5, 2, 3)),
               key=lambda kc: score(train, *kc)["brier"])
    show(f"best on train wind={best[0]} cold={best[1]}", score(train, *best), score(test, *best))
