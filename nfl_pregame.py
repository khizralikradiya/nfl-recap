"""Last quarterback check before NFL picks lock (free ESPN feed, no key).

line_fix.py runs every 10 minutes and asks for a page rebuild when a game without a locked
pick kicks off within 75 minutes. build_page.py then calls check(), which saves each listed
QB's latest status to qb_status.csv, and locks the pick. By then the inactives list is out
(90 minutes before kickoff). If ESPN is down, picks still lock using the nightly report.
Only QBs are used: counting other late scratches picked fewer winners (nfl_inactive_lab.py).
"""
import csv, datetime, json, urllib.request
import predict as P

URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries"
FIELDS = ["week", "gsis_id", "player", "status", "checked_at"]


def waiting(games, now=None):
    """Games kicking off within the lock window that don't have a locked pick yet."""
    now = now or datetime.datetime.now(P.ET)
    week = P.pending_week(games)
    if week is None:
        return []
    locks = P.load_locks(week)
    return [g for g in games if g["week"] == week and g["hs"] is None and (g["away"], g["home"]) not in locks
            and P.kickoff(g) and now < P.kickoff(g) <= now + P.LOCK_WINDOW]


def fetch():
    import odds
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30, context=odds.ssl_context()) as r:
        return json.loads(r.read().decode())


def qb_rows(data, week, rosters="rosters.csv"):
    """QBs on ESPN's injury report, matched to nflverse ids by name."""
    import nfl_injuries as NI
    ids = {NI.norm(r["full_name"]): r["gsis_id"] for r in csv.DictReader(open(rosters)) if r["position"] == "QB"}
    now = datetime.datetime.now(P.ET).strftime("%Y-%m-%d %H:%M ET")
    out = []
    for team in data.get("injuries", []):
        for inj in team.get("injuries", []):
            name = (inj.get("athlete") or {}).get("displayName", "")
            pid = ids.get(NI.norm(name))
            if pid:
                out.append({"week": week, "gsis_id": pid, "player": name, "status": inj.get("status") or "", "checked_at": now})
    return out


def check(games):
    """If picks are about to lock, save the latest QB statuses first."""
    due = waiting(games)
    if not due:
        return
    try:
        rows = qb_rows(fetch(), due[0]["week"])
        with open(P.QB_STATUS, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader(); w.writerows(rows)
        print(f"NFL: {len(rows)} QBs on the injury report, {len(due)} pick(s) ready to lock")
    except Exception as e:
        print("::warning::ESPN QB check failed, locking with the nightly report:", e)
