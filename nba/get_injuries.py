"""Today's NBA injury report from ESPN (free, no key).

    python3 nba/get_injuries.py

Writes nba/data/injuries.csv: player_id, player, team, status, detail, espn_status.
ESPN's label can lag its own note (a player marked "Out" whose note says he's probable
tonight), so when the note is about today's game, status comes from the note.
espn_status keeps ESPN's original label.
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
FIELDS = ["player_id", "player", "team", "status", "detail", "espn_status"]
DAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
# Checked in order; the first match wins
NOTE_RULES = [
    ("Out", r"\b(won't|will not|not expected to|isn't expected to) (play|suit up|be available|return)|\bunavailable\b|\bnot available\b"
            r"|\b(ruled|listed as|is|be|remains?|downgraded to) out\b|\bwill (miss|sit)\b|\bwill be (sidelined|held out)\b"),
    ("Available", r"\b(is|be) available\b|\bwill (play|start|suit up)\b|\bcleared to play\b"),
    ("Doubtful", r"\bdoubtful\b"),
    ("Questionable", r"\bquestionable\b"),
    ("Probable", r"\bprobable\b|\bexpected to play\b"),
]


def note_status(note, today):
    """Status from ESPN's note if it's about today's game ('Tuesday' or 'tonight'), else None."""
    n = (note or "").lower().replace("\u2019", "'")
    days = set(re.findall(rf"\b({DAYS})\b", n))
    if today.lower() not in days and "tonight" not in n:
        return None
    if len(days - {today.lower()}) or re.search(r"questionable to return|surgery|procedure|weeks|months", n):
        return None                       # more than one day mentioned: can't tell which it means
    n = re.sub(r"\bfrom (out|doubtful|questionable|probable)\b", "", n)          # "downgraded from probable to out"
    n = re.sub(r"\bafter being (listed as )?(doubtful|questionable|probable)\b", "", n)
    n = re.sub(r"\b(not|n't)( yet)? been ruled out\b", "", n)
    n = re.sub(r"\s+", " ", n)
    for status, rule in NOTE_RULES:
        if re.search(rule, n):
            return status
    return None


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
    from datetime import datetime
    from zoneinfo import ZoneInfo
    today = datetime.now(ZoneInfo("America/New_York")).strftime("%A")
    data = get(URL)
    rows = []
    for t in data.get("injuries", []):
        team = team_abbr(t)
        for inj in t.get("injuries", []):
            ath = inj.get("athlete", {})
            team_here = team or team_abbr(ath.get("team", {}) or {})
            status = inj.get("status") or (inj.get("type") or {}).get("description", "")
            rows.append({"player_id": player_id(ath), "player": ath.get("displayName", ""),
                         "team": team_here, "status": note_status(inj.get("shortComment"), today) or status, "espn_status": status,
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
          f"{sum(1 for r in rows if not r['team'])} without a team, "
          f"{sum(1 for r in rows if r['status'] != r['espn_status'])} statuses taken from the note")
