"""Today's NBA injury report from ESPN (free, no key).

    python3 nba/get_injuries.py

Writes nba/data/injuries.csv: player_id, player, team, status, detail.
Statuses are ESPN's ("Out", "Doubtful", "Questionable", "Day-To-Day", ...).
"""
import csv, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from get_nba import get, OUT

URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
NICK = {"Hawks": "ATL", "Celtics": "BOS", "Nets": "BKN", "Hornets": "CHA", "Bulls": "CHI",
        "Cavaliers": "CLE", "Pistons": "DET", "Pacers": "IND", "Heat": "MIA", "Bucks": "MIL",
        "Knicks": "NY", "Magic": "ORL", "76ers": "PHI", "Raptors": "TOR", "Wizards": "WSH",
        "Mavericks": "DAL", "Nuggets": "DEN", "Warriors": "GS", "Rockets": "HOU", "Clippers": "LAC",
        "Lakers": "LAL", "Grizzlies": "MEM", "Timberwolves": "MIN", "Pelicans": "NO", "Thunder": "OKC",
        "Suns": "PHX", "Trail Blazers": "POR", "Spurs": "SA", "Kings": "SAC", "Jazz": "UTAH"}
FIELDS = ["player_id", "player", "team", "status", "detail"]


def team_abbr(entry):
    for k in ("abbreviation",):
        if entry.get(k):
            return entry[k]
    name = entry.get("displayName") or entry.get("name") or ""
    for nick, ab in NICK.items():
        if name.endswith(nick):
            return ab
    return ""


def player_id(ath):
    if ath.get("id"):
        return str(ath["id"])
    for link in ath.get("links", []):
        m = re.search(r"/id/(\d+)", link.get("href", ""))
        if m:
            return m.group(1)
    return ""


def fetch():
    data = get(URL)
    rows = []
    for t in data.get("injuries", []):
        team = team_abbr(t)
        for inj in t.get("injuries", []):
            ath = inj.get("athlete", {})
            team_here = team or team_abbr(ath.get("team", {}) or {})
            status = inj.get("status") or (inj.get("type") or {}).get("description", "")
            rows.append({"player_id": player_id(ath), "player": ath.get("displayName", ""),
                         "team": team_here, "status": status,
                         "detail": (inj.get("shortComment") or "").replace("\n", " ")[:200]})
    return rows


if __name__ == "__main__":
    rows = fetch()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "injuries.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    by = {}
    for r in rows:
        by[r["status"]] = by.get(r["status"], 0) + 1
    print(f"NBA injuries: {len(rows)} players {by}; {sum(1 for r in rows if not r['player_id'])} without an id, "
          f"{sum(1 for r in rows if not r['team'])} without a team")
