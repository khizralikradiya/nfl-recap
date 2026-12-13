"""Download NBA game results (and ESPN's betting line when it has one) from
ESPN's public JSON API. No key needed. Standard library only.

    python3 nba/get_nba.py            # current season only (fast, used nightly)
    python3 nba/get_nba.py --history  # also seasons 2015-current (first run, ~2 min)

Writes nba/data/games-YYYY.csv, where YYYY is the year the season ENDS
(the 2026-27 season is 2027), matching ESPN's numbering.
"""
import csv, json, os, ssl, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

BASE = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
FIRST = 2015
try:                       # Mac Python can't find root certificates on its own
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()
FIELDS = ["id", "season", "stype", "date", "home", "away", "home_score",
          "away_score", "completed", "neutral", "fav", "spread", "total", "note", "tip"]


def current_season(today=None):
    t = today or date.today()
    return t.year + 1 if t.month >= 8 else t.year


class Rejected(Exception):
    pass


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500:
                raise Rejected(f"{e.code} for {url}")   # don't retry a bad request
            if i == tries - 1:
                raise
        except Exception:
            if i == tries - 1:
                raise
        time.sleep(2 * (i + 1))


def fetch_range(start, end):
    """Events between two dates. If ESPN rejects the range, split it in half,
    down to single days."""
    rng = start.strftime("%Y%m%d") if start == end else f"{start:%Y%m%d}-{end:%Y%m%d}"
    for limit in (1000, 300):
        try:
            return get(f"{BASE}?dates={rng}&limit={limit}").get("events", [])
        except Rejected:
            continue
    if start == end:
        print(f"  skipped {rng} (ESPN rejected it)")
        return []
    mid = date.fromordinal((start.toordinal() + end.toordinal()) // 2)
    return fetch_range(start, mid) + fetch_range(date.fromordinal(mid.toordinal() + 1), end)


def months(season):
    # September of the year before through July, one (start, end) pair per month
    out = []
    for y, m in [(season - 1, m) for m in range(9, 13)] + [(season, m) for m in range(1, 8)]:
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        out.append((date(y, m, 1), date.fromordinal(nxt.toordinal() - 1)))
    return out


def us_date(iso):
    """ESPN times are UTC, so a 9 PM Eastern tip shows as the next day.
    Shifting back 5 hours gives the US date for any game that starts after 5 AM ET."""
    t = datetime.strptime(iso[:16], "%Y-%m-%dT%H:%M")
    return (t - timedelta(hours=5)).date().isoformat()


def parse_line(comp):
    """ESPN odds 'details' looks like 'BOS -5.5' or 'EVEN'. Returns (fav, spread>=0, total)."""
    odds = (comp.get("odds") or [{}])[0]
    det = (odds.get("details") or "").strip()
    total = odds.get("overUnder", "")
    if not det:
        return "", "", total
    if det.upper().startswith("EVEN") or det.upper() == "PK":
        return "EVEN", 0.0, total
    parts = det.split()
    try:
        return parts[0], abs(float(parts[-1])), total
    except (ValueError, IndexError):
        return "", "", total


def days(season):
    for start, end in months(season):
        for o in range(start.toordinal(), end.toordinal() + 1):
            yield date.fromordinal(o)


def season_games(season):
    rows = {}
    # ESPN's NBA scoreboard takes one day per request, so ask for 8 days at a time
    with ThreadPoolExecutor(max_workers=8) as pool:
        nights = pool.map(lambda d: fetch_range(d, d), days(season))
        events = [ev for night in nights for ev in night]
    if True:
        for ev in events:
            stype = ev.get("season", {}).get("type")
            if ev.get("season", {}).get("year") != season or stype not in (2, 3, 5):
                continue          # 2 = regular season, 3 = playoffs, 5 = play-in
            comp = ev["competitions"][0]
            teams = {c["homeAway"]: c for c in comp["competitors"]}
            if "home" not in teams or "away" not in teams:
                continue
            done = ev["status"]["type"].get("completed", False)
            fav, spread, total = parse_line(comp)
            rows[ev["id"]] = {
                "id": ev["id"], "season": season, "stype": stype,
                "date": us_date(ev["date"]),
                "tip": ev["date"],           # tip-off time, UTC
                "home": teams["home"]["team"]["abbreviation"],
                "away": teams["away"]["team"]["abbreviation"],
                "home_score": teams["home"].get("score", "") if done else "",
                "away_score": teams["away"].get("score", "") if done else "",
                "completed": int(done), "neutral": int(comp.get("neutralSite", False)),
                "fav": fav, "spread": spread, "total": total,
                "note": ((comp.get("notes") or [{}])[0].get("headline") or "").replace(",", " "),
            }
    return sorted(rows.values(), key=lambda r: (r["date"], r["id"]))


def save(season, rows):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"games-{season}.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    done = sum(r["completed"] for r in rows)
    lines = sum(1 for r in rows if r["fav"])
    print(f"{season}: {len(rows)} games ({done} played, {lines} with a line) -> {path}")


if __name__ == "__main__":
    cur = current_season()
    seasons = range(FIRST, cur + 1) if "--history" in sys.argv else [cur]
    for s in seasons:
        if s != cur and os.path.exists(os.path.join(OUT, f"games-{s}.csv")) and "--redo" not in sys.argv:
            print(f"{s}: already saved, skipping (add --redo to download again)")
            continue
        save(s, season_games(s))
