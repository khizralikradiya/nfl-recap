"""Non-QB injuries for the NFL model.

Players listed Out (or Doubtful, counted 75%) on a week's injury report are valued by
their average share of snaps in the team's earlier games that season. The missing
share is summed for offense and defense, and each full-time starter out moves the
line by OFF or DEF points. QBs are handled separately (backup-QB rule in predict.py).
Tested in nfl_injury_lab.py: tuned on 2015-2024; on 2025-2026 it picked the same
winners with more accurate win chances, so it's on.
"""
import csv, os, re
from collections import defaultdict

OFF_PTS = 1.5        # points per full-time offensive starter (non-QB) out
DEF_PTS = 1.0        # points per full-time defensive starter out
OFF = {"T", "G", "C", "OL", "OT", "OG", "WR", "TE", "RB", "FB", "HB"}
DEF = {"DE", "DT", "NT", "DL", "LB", "ILB", "OLB", "MLB", "CB", "S", "FS", "SS", "DB", "EDGE"}
STATUS = {"Out": 1.0, "Doubtful": 0.75}
_cache = {}


def norm(n):
    n = re.sub(r"[^a-z ]", "", n.lower().replace("-", " "))
    return re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n).strip()


def snaps_path_for(inj_path):
    """injuries.csv -> snaps.csv; history/injuries-2020.csv -> history/snaps-2020.csv"""
    return inj_path.replace("injuries", "snaps")


def missing(inj_path="injuries.csv", snaps_path=None):
    """{(week, team): (offense share missing, defense share missing)}; {} if files are missing."""
    snaps_path = snaps_path or snaps_path_for(inj_path)
    key = (inj_path, snaps_path)
    if key in _cache:
        return _cache[key]
    out = defaultdict(lambda: [0.0, 0.0])
    if not (os.path.exists(inj_path) and os.path.exists(snaps_path)):
        _cache[key] = {}
        return {}
    share = defaultdict(list)
    for r in csv.DictReader(open(snaps_path)):
        if r.get("game_type") != "REG":
            continue
        o, d = float(r["offense_pct"] or 0), float(r["defense_pct"] or 0)
        if max(o, d) > 0:
            share[(r["team"], norm(r["player"]))].append((int(float(r["week"])), max(o, d)))
    for r in csv.DictReader(open(inj_path)):
        st = STATUS.get(r.get("report_status", ""))
        pos = r.get("position", "")
        if not st or r.get("game_type", "REG") != "REG" or pos == "QB" or pos not in OFF | DEF:
            continue
        wk = int(float(r["week"]))
        hist = [p for w, p in share.get((r["team"], norm(r["full_name"])), []) if w < wk]
        if len(hist) < 2:
            continue
        out[(wk, r["team"])][0 if pos in OFF else 1] += st * sum(hist) / len(hist)
    _cache[key] = dict(out)
    return _cache[key]


def adjustment(week, home, away, inj_path="injuries.csv"):
    """Points to add to the home team's predicted margin."""
    m = missing(inj_path)
    h, a = m.get((week, home), (0, 0)), m.get((week, away), (0, 0))
    return OFF_PTS * (a[0] - h[0]) + DEF_PTS * (a[1] - h[1])
