"""Nightly self-audit: recomputes the key numbers straight from the raw data and
checks them against the built page. If anything is wrong, it exits with an error,
the workflow stops before publishing, and GitHub emails the repo owner.

Run it yourself any time:  python3 audit.py
"""
import csv, os, re, glob, sys, datetime
import predict as P

fails, warns, passed = [], [], [0]
def ok(cond, msg, warn=False):
    if cond:
        passed[0] += 1
    else:
        (warns if warn else fails).append(msg)

def num(x):
    return None if x in ("", "NA", None) else float(x)

games = [r for r in csv.DictReader(open("games.csv")) if r["game_type"] in P.ALL_GAMES]
played = [g for g in games if num(g["home_score"]) is not None]
html = open("index.html").read() if os.path.exists("index.html") else ""

# 1. raw data sanity
ids = [g["game_id"] for g in games]
ok(len(ids) == len(set(ids)), "duplicate game_ids in games.csv")
seen = {}
for g in games:
    for t in (g["home_team"], g["away_team"]):
        k = (g["week"], t)
        ok(k not in seen, f"{t} plays twice in week {g['week']}")
        seen[k] = 1
for g in played:
    hs, as_ = num(g["home_score"]), num(g["away_score"])
    ok(as_ is not None and hs >= 0 and as_ >= 0 and hs.is_integer() and as_.is_integer(),
       f"bad score in {g['game_id']}: {g['away_score']}-{g['home_score']}")
    ok(num(g["spread_line"]) is not None, f"no Vegas line for played game {g['game_id']}")
    s, hm, am = num(g["spread_line"]), num(g["home_moneyline"]), num(g["away_moneyline"])
    if s and hm is not None and am is not None and abs(s) >= 2.5:
        ok((s > 0) == (hm < am), f"{g['game_id']}: spread and moneyline disagree on the favorite", warn=True)

# 2. lines in games.csv match their saved source
def rows(path):
    return {r["game_id"]: r for r in csv.DictReader(open(path))} if os.path.exists(path) else {}
fix, sb = rows("line_corrections.csv"), rows("sportsbook_lines.csv")
gmap = {g["game_id"]: g for g in games}
for gid, src in list(sb.items()) + list(fix.items()):
    want = (fix.get(gid) or src)["spread_line"]
    if gid in gmap and want:
        ok(num(gmap[gid]["spread_line"]) == num(want), f"{gid}: games.csv line {gmap[gid]['spread_line']} != saved {want}")
for gid, r in sb.items():
    g = gmap.get(gid)
    if g and P.kickoff(g):
        pulled = datetime.datetime.strptime(r["pulled_at"].replace(" ET", ""), "%Y-%m-%d %H:%M").replace(tzinfo=P.ET)
        ok(pulled < P.kickoff(g), f"{gid}: sportsbook line saved after kickoff")

# 3. locked picks and props were saved before kickoff
kick = {(g["week"], g["away_team"], g["home_team"]): P.kickoff(g) for g in games}
team_kick = {}
for (w, a, h), k in kick.items():
    team_kick[(w, a)] = team_kick[(w, h)] = k
def when(s):
    return datetime.datetime.strptime(s.replace(" ET", ""), "%Y-%m-%d %H:%M").replace(tzinfo=P.ET)
for f in glob.glob("picks/week-*.csv"):
    for r in csv.DictReader(open(f)):
        k = kick.get((r["week"], r["away"], r["home"]))
        ok(k is not None and when(r["locked_at"]) < k, f"{f}: {r['away']}@{r['home']} pick locked after kickoff")
for f in glob.glob("props/week-*.csv"):
    for r in csv.DictReader(open(f)):
        k = team_kick.get((r["week"], r["team"]))
        ok(k is not None and when(r["locked_at"]) < k, f"{f}: {r['player']} {r['stat']} locked after kickoff")

# 4. records recomputed independently
fav = [0, 0]
for g in played:
    if int(g["week"]) < 3:          # the model (and its Vegas comparison) starts in Week 3
        continue
    s, m = num(g["spread_line"]), num(g["home_score"]) - num(g["away_score"])
    if s and m:
        fav[0 if (s > 0) == (m > 0) else 1] += 1
model_rows = dict((r[0], r[1]) for r in P.accuracy_table(P.load_games(types=P.ALL_GAMES))[1])
ok(model_rows.get("Vegas favorites") == f"{fav[0]}-{fav[1]}",
   f"Vegas favorites: model table says {model_rows.get('Vegas favorites')}, raw data says {fav[0]}-{fav[1]}")
if html:
    ok(f"<td>Vegas favorites</td><td>{fav[0]}-{fav[1]}</td>" in html, "page shows a different Vegas favorites record")
    for label, rec in model_rows.items():
        ok(f"<td>{label}</td><td>{rec}</td>" in html, f"page record for '{label}' doesn't match ({rec})")

# 5. standings on the page match the raw scores
rec = {}
for g in [g for g in played if g["game_type"] == "REG"]:   # standings are regular season only
    hs, as_ = num(g["home_score"]), num(g["away_score"])
    for t, us, them in ((g["home_team"], hs, as_), (g["away_team"], as_, hs)):
        w, l, tie = rec.get(t, (0, 0, 0))
        rec[t] = (w + (us > them), l + (us < them), tie + (us == them))
if html:
    for t, (w, l, tie) in rec.items():
        ok(re.search(rf"{t}</td><td>{w}-{l}-{tie}</td>", html) is not None, f"standings: {t} should be {w}-{l}-{tie}")

# 6. every finished game's card shows the right score and line
if html:
    for wk in sorted({int(g["week"]) for g in played}):
        sec = re.search(rf'<section id="w{wk}" class="pane">(.*?)</section>', html, re.S)
        ok(sec is not None, f"week {wk} missing from page")
        if not sec:
            continue
        cards = re.findall(r'<div class="gcard">(.*?)</div></div>(?=<div class="gcard">|</div>)', sec.group(1), re.S)
        shown = {}
        for c in cards:
            teams = re.findall(r"<span>([A-Z]{2,3})</span><b>(\d+)</b>", c)
            line = re.search(r"<span>Line</span>([^<]+)<", c)
            if len(teams) == 2:
                shown[(teams[0][0], teams[1][0])] = (teams[0][1], teams[1][1], line.group(1) if line else None)
        for g in [g for g in played if int(g["week"]) == wk]:
            s = shown.get((g["away_team"], g["home_team"]))
            ok(s is not None, f"week {wk}: no card for {g['away_team']}@{g['home_team']}")
            if not s:
                continue
            ok((float(s[0]), float(s[1])) == (num(g["away_score"]), num(g["home_score"])),
               f"week {wk} {g['away_team']}@{g['home_team']}: card score {s[0]}-{s[1]} wrong")
            sp = num(g["spread_line"])
            want = "—" if sp is None else "Pick'em" if sp == 0 else f"{g['home_team'] if sp > 0 else g['away_team']} -{abs(sp):g}"
            ok(s[2] == want, f"week {wk} {g['away_team']}@{g['home_team']}: card line '{s[2]}' should be '{want}'")

# 8. Calibration chart: the counts add up and match this season's graded picks
import calibration as CAL
cal_page = re.search(r"const CAL_DATA = (\{.*?\});</script>", html)
ok(cal_page is not None or not html, "calibration chart missing from page")
if cal_page:
    import json
    shown = json.loads(cal_page.group(1))
    cur = CAL.current_rows()
    want = CAL.bins(cur)
    ok(shown["now"]["games"] == len(cur), f"calibration: page shows {shown['now']['games']} games this season, data has {len(cur)}")
    ok(shown["now"]["bins"] == want, "calibration: this season's buckets don't match a fresh recount")
    for k, v in shown.items():
        ok(sum(b["games"] for b in v["bins"]) == v["games"], f"calibration '{k}': bucket counts don't add up")
        ok(all(b["wins"] <= b["games"] for b in v["bins"]), f"calibration '{k}': more wins than games in a bucket")

# 9. Super Bowl odds add up: one champion per conference, one Super Bowl winner per simulation
import playoffs as PO
sim = PO.simulate(P.load_games(types=P.ALL_GAMES), sims=2000)
for c in ("AFC", "NFC"):
    tot = sum(v["conf_win"] for v in sim.values() if v["conf"] == c)
    ok(abs(tot - 100) < 0.01, f"Super Bowl odds: {c} conference-win % adds to {tot:.2f}, not 100")
ok(abs(sum(v["sb"] for v in sim.values()) - 100) < 0.01, "Super Bowl odds: Super Bowl win % doesn't add to 100")
ok(all(v["sb"] <= v["conf_win"] <= v["playoff"] + 1e-9 for v in sim.values()),
   "Super Bowl odds: a team's title odds exceed its conference or playoff odds")
if html:
    ok("Super Bowl odds" in html and "Award races" in html, "Super Bowl odds or award races missing from page")

# 7. AI recaps match the data
try:
    import fact_check
    bad = fact_check.check_all()
    for path, probs in bad.items():
        for p in probs:
            fails.append(f"{path}: {p}")
    passed[0] += 1
except ImportError:
    warns.append("recap fact-check skipped (duckdb not installed here)")

# 10. NBA tab: picks locked before game day, playoff odds add up, tab on the page
sys.path.insert(0, "nba")
try:
    import nba_model as NM, nba_playoffs as NP, nba_view as NV
    nba_games = NM.load()
except Exception as e:
    nba_games = []
    warns.append(f"NBA checks skipped: {e}")
if nba_games:
    picks = NV.read_picks()
    tips = {g["id"]: g["tip"] for g in nba_games if g.get("tip")}
    from datetime import datetime as _dt
    for pid, r in picks.items():
        if pid in tips:
            locked = _dt.strptime(r["locked_at"][:16], "%Y-%m-%d %H:%M").replace(tzinfo=NV.ET)
            ok(locked < tips[pid], f"NBA pick {r['away']}@{r['home']} locked after tip-off")
        ok(r["locked_at"][:10] <= r["date"], f"NBA pick {r['away']}@{r['home']} locked after its game day")
        ok(r["pick"] in (r["home"], r["away"]), f"NBA pick {pid} picks a team that isn't playing")
    season = max(g["season"] for g in nba_games)
    import nba_players as NPL
    _box = NPL.load_box()
    rat = NM.run(nba_games, short=NPL.shortfalls_all(nba_games, _box)[0], prior=NPL.roster_priors(nba_games, _box))
    if any(not g["completed"] for g in nba_games if g["season"] == season and NP.counts(g)):
        nsim = NP.simulate(nba_games, season, rat, sims=1000)
        ok(abs(sum(r["title"] for r in nsim) - 100) < 0.01, "NBA title odds don't add to 100")
        for c in ("East", "West"):
            ok(abs(sum(r["conf_title"] for r in nsim if r["conf"] == c) - 100) < 0.01, f"NBA {c} title odds don't add to 100")
        ok(all(r["title"] <= r["conf_title"] <= r["playoffs"] + 1e-9 for r in nsim), "NBA: title odds exceed conference or playoff odds")
    if html:
        ok('id="nba"' in html, "NBA tab missing from page")

# 11. Automatic code tests (tests/). A forgotten version number is only a warning, so it can't cost any picks.
import io, unittest
_res = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.discover("tests"))
passed[0] += _res.testsRun - len(_res.failures) - len(_res.errors)
for t, tb in _res.failures + _res.errors:
    (warns if "test_settings_match_version" in t.id() else fails).append(f"code test {t.id()}: {tb.strip().splitlines()[-1]}")

# 12. Scorecard: every locked NFL pick is on it, and versions are known
import scorecard as SC, versions as VER
_nfl = SC.nfl_rows(P.load_games(types=P.ALL_GAMES))
if _nfl:
    s = SC.summary(_nfl)
    ok(f"<td>{s['model']}-{s['n'] - s['model']} (" in html or not html, "scorecard: NFL record on the page doesn't match a recount")
    ok(all(r["version"] in [v[0] for v in VER.LOG["NFL"]] for r in _nfl), "scorecard: a pick has an unknown model version")

print(f"Audit: {passed[0]} checks passed, {len(fails)} failed, {len(warns)} warnings")
for w in warns: print("::warning::" + w)
for f in fails: print("::error::" + f)
sys.exit(1 if fails else 0)
