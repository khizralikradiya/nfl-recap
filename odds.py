"""Player prop lines from The Odds API (free plan: 500 credits/month).

Pulls DraftKings and FanDuel lines once per game, only for games that haven't
kicked off, and saves them next to the locked projections (props/lines-week-XX.csv).
Cost: 4 credits per game (4 stat markets x 1 region), so a 16-game week is ~64.

Your key is read from the ODDS_API_KEY environment variable. Never put it in code.
"""
import csv, os, json, re, datetime, urllib.request, urllib.parse
import predict as P

API = "https://api.the-odds-api.com/v4/sports/americanfootball_nfl"
MARKETS = {"player_pass_yds": "Pass Yds", "player_rush_yds": "Rush Yds",
           "player_reception_yds": "Rec Yds", "player_receptions": "Receptions"}
BOOKS = "draftkings,fanduel"
LINES_DIR = "props"

def ssl_context():
    import ssl
    try:
        import certifi                      # Macs often need this for HTTPS from Python
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()

def get(url, params):
    q = urllib.parse.urlencode(params)
    with urllib.request.urlopen(f"{url}?{q}", timeout=30, context=ssl_context()) as r:
        left = r.headers.get("x-requests-remaining")
        return json.loads(r.read().decode()), left

def norm(name):
    name = re.sub(r"[.'’\-]", "", name.lower())
    name = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", name)
    return " ".join(name.split())

def team_abbrs(path="teams.csv"):
    return {r["team_name"]: r["team_abbr"] for r in csv.DictReader(open(path))}

def lines_path(week):
    return os.path.join(LINES_DIR, f"lines-week-{week:02d}.csv")

def load_lines(week):
    """{(normalized player name, game "AWAY@HOME", stat): line} averaged across books."""
    path = lines_path(week)
    if not os.path.exists(path):
        return {}
    return {(r["player_norm"], r["game"], r["stat"]): float(r["line"]) for r in csv.DictReader(open(path))}

def fetch_lines(games, week, key=None):
    key = key or os.environ.get("ODDS_API_KEY")
    if not key:
        print("odds: no ODDS_API_KEY set, skipping prop lines")
        return
    path = lines_path(week)
    have = set()
    if os.path.exists(path):
        have = {r["game"] for r in csv.DictReader(open(path))}
    now = datetime.datetime.now(P.ET)
    todo = {}
    for g in games:
        k = P.kickoff(g)
        if g["week"] == week and g["hs"] is None and k and k > now and f"{g['away']}@{g['home']}" not in have:
            todo[(g["away"], g["home"])] = g
    if not todo:
        return
    abbr = team_abbrs()
    events, left = get(f"{API}/events", {"apiKey": key})          # listing events is free
    rows = []
    for e in events:
        a, h = abbr.get(e["away_team"]), abbr.get(e["home_team"])
        if (a, h) not in todo:
            continue
        data, left = get(f"{API}/events/{e['id']}/odds",
                         {"apiKey": key, "markets": ",".join(MARKETS), "bookmakers": BOOKS,
                          "oddsFormat": "american"})
        found = {}
        for b in data.get("bookmakers", []):
            for m in b.get("markets", []):
                stat = MARKETS.get(m["key"])
                for o in m.get("outcomes", []):
                    if stat and o.get("name") == "Over" and o.get("point") is not None:
                        found.setdefault((o["description"], stat), []).append(o["point"])
        for (player, stat), pts in found.items():
            rows.append([week, f"{a}@{h}", player, norm(player), stat, round(sum(pts) / len(pts), 1), len(pts),
                         now.strftime("%Y-%m-%d %H:%M ET")])
    if rows:
        os.makedirs(LINES_DIR, exist_ok=True)
        first = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.writer(f)
            if first:
                w.writerow(["week", "game", "player", "player_norm", "stat", "line", "books", "pulled_at"])
            w.writerows(rows)
    print(f"odds: saved {len(rows)} prop lines for week {week}; credits left this month: {left}")
