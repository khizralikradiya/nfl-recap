"""NFL test: do non-QB injuries (valued by snap share) improve picks?

For each game, players listed Out (or Doubtful, counted 75%) on that week's injury
report are valued by their average share of snaps in the team's earlier games this
season. Missing value is summed by group (offense / defense) and moves the margin:
    margin' = margin + OFF*(away missing offense - home missing offense)
                     + DEF*(away missing defense - home missing defense)
QBs are left out (the live model already handles backup QBs).
Tuned on 2015-2024, judged on 2025-2026.     python3 nfl_injury_lab.py
"""
import csv, itertools, re
from collections import defaultdict
import calibration as C
from nfl_weather_lab import rows

OFF = {"T", "G", "C", "OL", "OT", "OG", "WR", "TE", "RB", "FB", "HB"}
DEF = {"DE", "DT", "NT", "DL", "LB", "ILB", "OLB", "MLB", "CB", "S", "FS", "SS", "DB", "EDGE"}
STATUS = {"Out": 1.0, "Doubtful": 0.75}


def norm(n):
    n = re.sub(r"[^a-z ]", "", n.lower().replace("-", " "))
    return re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n).strip()


def missing(season):
    """{(week, team): (offense value missing, defense value missing)}"""
    share = defaultdict(list)            # (team, name) -> [(week, pct, side)]
    for r in csv.DictReader(open(f"history/snaps-{season}.csv")):
        if r["game_type"] != "REG":
            continue
        o, d = float(r["offense_pct"] or 0), float(r["defense_pct"] or 0)
        if max(o, d) <= 0:
            continue
        side = "off" if o >= d else "def"
        share[(r["team"], norm(r["player"]))].append((int(float(r["week"])), max(o, d), side))
    out = defaultdict(lambda: [0.0, 0.0])
    path = f"history/injuries-{season}.csv" if season < 2026 else "injuries.csv"
    matched = listed = 0
    for r in csv.DictReader(open(path)):
        st = STATUS.get(r.get("report_status", ""))
        if not st or r.get("game_type", "REG") != "REG" or r["position"] == "QB":
            continue
        if r["position"] not in OFF | DEF:
            continue
        wk = int(float(r["week"])); listed += 1
        hist = [x for x in share.get((r["team"], norm(r["full_name"])), []) if x[0] < wk]
        if len(hist) < 2:
            continue
        matched += 1
        pct = sum(x[1] for x in hist) / len(hist)
        side = 0 if r["position"] in OFF else 1
        out[(wk, r["team"])][side] += st * pct
    return out, matched, listed


def score(rs, miss, off=0.0, deff=0.0):
    n = right = 0; brier = mis = 0.0
    for r in rs:
        h = miss.get((r["season"], r["week"], r["home"]), (0, 0))
        a = miss.get((r["season"], r["week"], r["away"]), (0, 0))
        m = r["margin"] + off * (a[0] - h[0]) + deff * (a[1] - h[1])
        p = C.win_prob(m, r["week"]); won = (m > 0) == (r["actual"] > 0)
        n += 1; right += won; brier += (p - won) ** 2; mis += abs(m - r["actual"])
    return dict(acc=right / n, brier=brier / n, miss=mis / n)


if __name__ == "__main__":
    rs = rows()
    miss = {}
    for s in range(2015, 2027):
        m, matched, listed = missing(s)
        miss.update({(s, wk, t): v for (wk, t), v in m.items()})
        print(s, f"{matched}/{listed} Out/Doubtful non-QBs matched to snap counts")
    train = [r for r in rs if r["season"] < 2025]; test = [r for r in rs if r["season"] >= 2025]
    def show(name, kw):
        a, b = score(train, miss, **kw), score(test, miss, **kw)
        print(f"  {name:28} train {a['acc']:.1%} brier {a['brier']:.4f} miss {a['miss']:.2f} | "
              f"test {b['acc']:.1%} brier {b['brier']:.4f} miss {b['miss']:.2f}")
    show("live model", {})
    grid = list(itertools.product((0, 0.5, 1, 1.5, 2, 3), (0, 0.5, 1, 1.5, 2, 3)))
    best = min(grid, key=lambda g: score(train, miss, *g)["brier"])
    show(f"best on train OFF={best[0]} DEF={best[1]}", dict(off=best[0], deff=best[1]))
    for s in range(2015, 2027):
        x = [r for r in rs if r["season"] == s]
        a, b = score(x, miss), score(x, miss, *best)
        print(f"    {s}: {a['acc']:.1%} -> {b['acc']:.1%}  brier {a['brier']:.4f} -> {b['brier']:.4f}")
