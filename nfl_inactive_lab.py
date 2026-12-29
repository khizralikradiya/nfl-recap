"""NFL test: is it worth waiting for the inactives list (90 minutes before kickoff)?

The day before a game, "Questionable" players are a coin flip and count as playing.
At 90 minutes they're either in or out. Past snap counts show which Questionable players
actually sat, so this compares: ignore them (locking a day early) vs count the ones who
sat as Out (locking after inactives).     python3 nfl_inactive_lab.py
"""
import csv
import nfl_injuries as NI, nfl_size_lab as L


def sat(s):
    """{(week, team): [offense share, defense share]} for Questionable players with no snaps that week"""
    played, team_weeks = set(), set()
    for r in csv.DictReader(open(L.path("snaps", s))):
        wk = int(float(r["week"])); team_weeks.add((wk, r["team"]))
        if sum(float(r[k] or 0) for k in ("offense_snaps", "defense_snaps", "st_snaps")) > 0:
            played.add((wk, r["team"], NI.norm(r["player"])))
    keep = [r for r in csv.DictReader(open(L.path("injuries", s))) if r.get("report_status") == "Questionable"
            and (int(float(r["week"])), r["team"]) in team_weeks
            and (int(float(r["week"])), r["team"], NI.norm(r["full_name"])) not in played]
    tmp = f"/tmp/inactive-{s}.csv"
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(csv.DictReader(open(L.path("injuries", s))).fieldnames))
        w.writeheader(); w.writerows(keep)
    NI.STATUS, NI._cache = {"Questionable": 1.0}, {}
    return NI.missing(tmp, L.path("snaps", s)), len(keep)


if __name__ == "__main__":
    rows = L.build(); n = 0
    data = {}
    for s in L.SEASONS:
        data[s], k = sat(s); n += k
    print(n, "Questionable players sat")
    # rows don't carry team names, so rebuild with the sat-out shares in the Questionable slots
    real = L.missing
    L.missing = lambda s, status: data[s] if "Questionable" in status else real(s, status)
    rows = L.build()
    for name, rs in (("2015-2024", [r for r in rows if r["season"] < 2025]), ("2025-2026", [r for r in rows if r["season"] >= 2025]), ("all", rows),
                     ("games where one sat", [r for r in rows if r["qoff"] or r["qdef"]])):
        a, b = L.score(rs, 2, .75, .5, 0), L.score(rs, 2, .75, .5, 1)
        f = lambda x: f"{x[0]}/{x[1]} {x[0]/x[1]:.1%} brier {x[2]:.4f} miss {x[3]:.3f}"
        print(f"{name:20} a day early: {f(a)} | after inactives: {f(b)}")

    # Late quarterback news: usual starter Questionable on the last report, backup actually started
    import predict as P
    old = {"right": 0, "miss": 0.0}; new = {"right": 0, "miss": 0.0}; cases = 0; it = iter(rows)
    for s in L.SEASONS:
        games = P.load_games(L.path("games", s), L.path("epa15", s))
        inj = P.load_injuries(L.path("injuries", s))
        for wk in range(3, 19):
            for g in games:
                if g["week"] != wk or g["hs"] is None or g["hs"] == g["as"]:
                    continue
                r = next(it)
                late = 0
                for side, sign in (("away", 1), ("home", -1)):
                    main, n, _ = P.usual_qb(games, g[side], wk)
                    if P.backup_qb(games, g, side, {}) and inj.get((wk, main), "") == "Questionable":
                        late += sign
                if not late:
                    continue
                cases += 1
                m = .5 * r["srs"] + .5 * r["elo"] + .75 * r["off"] + .5 * r["deff"] + 2 * r["qb"]
                for d, x in ((new, m), (old, m - 2 * late)):
                    d["right"] += (x > 0) == (r["actual"] > 0); d["miss"] += abs(x - r["actual"])
    print(f"late QB scratches: {cases} games | a day early {old['right']} right, miss {old['miss'] / cases:.2f}"
          f" | after inactives {new['right']} right, miss {new['miss'] / cases:.2f}")
