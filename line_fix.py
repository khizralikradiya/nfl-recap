"""Keeps the Vegas lines on the site matching the sportsbooks at kickoff.

Where each game's line comes from (first match wins):
1. line_corrections.csv  - manual fixes for older games (e.g. a flipped favorite)
2. sportsbook_lines.csv  - DraftKings lines (FanDuel if DraftKings is missing),
                           pulled from The Odds API. Each game keeps updating
                           until kickoff, then freezes, so the saved line is the
                           closing line.
3. nflverse              - the free schedule data, used for games from before
                           sportsbook pulls started.

When lines are pulled:
- at night, when the coming week's games don't have lines saved yet, and
- 10-25 minutes before each kickoff window (lines.yml checks every 10 minutes
  and only spends credits when a game is about to start).
Cost: 2 credits per pull (spreads + moneylines). Nightly pulls only happen when a
new week's lines are missing, so the total is roughly 60 credits a month.
"""
import csv, os, sys, datetime
import odds as OD
import predict as P

CORR = "line_corrections.csv"
SB = "sportsbook_lines.csv"
CHECKS = "line_checks.csv"
LINE_COLS = ["spread_line", "away_moneyline", "home_moneyline", "away_spread_odds", "home_spread_odds"]
SB_FIELDS = ["game_id", "week"] + LINE_COLS + ["book", "pulled_at"]
WINDOW = datetime.timedelta(minutes=25)     # "about to start" = kicks off within 25 minutes
PRIORITY = ["draftkings", "fanduel"]

def num(x):
    return None if x in ("", "NA", None) else float(x)

def read(path, key="game_id"):
    if not os.path.exists(path):
        return {}
    return {r[key]: r for r in csv.DictReader(open(path))}

def write(path, rows, fields):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

def schedule(path="games.csv"):
    return [r for r in csv.DictReader(open(path)) if r["game_type"] in P.ALL_GAMES]

def kick(r):
    return P.kickoff({"gameday": r["gameday"], "gametime": r["gametime"]})

def fmt(x):
    return "" if x is None else (f"{x:g}" if isinstance(x, float) else str(x))

def book_line(ev):
    """Pick one sportsbook's spread and moneyline for an Odds API event."""
    by_book = {b["key"]: b for b in ev.get("bookmakers", [])}
    for key in PRIORITY:
        b = by_book.get(key)
        if not b:
            continue
        m = {mk["key"]: {o["name"]: o for o in mk["outcomes"]} for mk in b.get("markets", [])}
        sp, ml = m.get("spreads", {}), m.get("h2h", {})
        h, a = ev["home_team"], ev["away_team"]
        if h not in sp and h not in ml:
            continue
        return {
            # nflverse convention: positive spread = home team favored
            "spread_line": -sp[h]["point"] if h in sp else None,
            "home_spread_odds": sp[h]["price"] if h in sp else None,
            "away_spread_odds": sp[a]["price"] if a in sp else None,
            "home_moneyline": ml[h]["price"] if h in ml else None,
            "away_moneyline": ml[a]["price"] if a in ml else None,
            "book": key,
        }
    return None

def missing(path="games.csv", days=8):
    """True if a game in the next `days` days has no sportsbook line saved yet."""
    now, saved = datetime.datetime.now(P.ET), read(SB)
    for g in schedule(path):
        k = kick(g)
        if k and now < k <= now + datetime.timedelta(days=days) and g["game_id"] not in saved:
            return True
    return False

def pull(path="games.csv", key=None, only_missing=False):
    """Save current sportsbook lines for every game that hasn't kicked off. Returns games updated."""
    if only_missing and not missing(path):
        print("line_fix: this week's lines already saved; pregame pulls will update them")
        return 0
    key = key or os.environ.get("ODDS_API_KEY")
    if not key:
        print("line_fix: no ODDS_API_KEY set, skipping sportsbook lines")
        return 0
    try:
        data, left = OD.get(f"{OD.API}/odds", {"apiKey": key, "regions": "us", "markets": "spreads,h2h",
                            "bookmakers": ",".join(PRIORITY), "oddsFormat": "american"})
    except Exception as e:
        print("::warning::sportsbook line pull failed:", e)
        return 0
    abbr = OD.team_abbrs()
    now = datetime.datetime.now(P.ET)
    games = schedule(path)
    saved = read(SB)
    flagged, n = [], 0
    for ev in data:
        a, h = abbr.get(ev["away_team"]), abbr.get(ev["home_team"])
        start = datetime.datetime.fromisoformat(ev["commence_time"].replace("Z", "+00:00")).astimezone(P.ET)
        match = [g for g in games if g["away_team"] == a and g["home_team"] == h
                 and g["gameday"] == start.strftime("%Y-%m-%d")]
        if not match:
            continue
        g = match[0]
        k = kick(g)
        if k is None or now >= k:              # kicked off: closing line is frozen
            continue
        line = book_line(ev)
        if not line:
            continue
        first_seen = g["game_id"] not in saved
        saved[g["game_id"]] = {"game_id": g["game_id"], "week": g["week"],
                               **{c: fmt(line[c]) for c in LINE_COLS},
                               "book": line["book"], "pulled_at": now.strftime("%Y-%m-%d %H:%M ET")}
        n += 1
        ours, book = num(g["spread_line"]), line["spread_line"]
        # compare with nflverse only the first time we see a game; after that
        # games.csv already holds our earlier sportsbook line
        if first_seen and ours is not None and book is not None:
            flip = abs(ours) >= 1 and abs(book) >= 1 and (ours > 0) != (book > 0)
            if flip or abs(ours - book) >= 3:
                flagged.append([now.strftime("%Y-%m-%d"), g["game_id"], ours, book,
                                "favorite flipped in nflverse" if flip else "3+ point gap vs nflverse"])
    rows = sorted(saved.values(), key=lambda r: (int(r["week"]), r["game_id"]))
    write(SB, rows, SB_FIELDS)
    if flagged:
        new = not os.path.exists(CHECKS)
        with open(CHECKS, "a", newline="") as fh:
            w = csv.writer(fh)
            if new: w.writerow(["checked", "game_id", "nflverse_line", "sportsbook_line", "result"])
            w.writerows(flagged)
        for f in flagged:
            print(f"::notice::{f[1]}: nflverse {f[2]} vs sportsbook {f[3]} ({f[4]}), using sportsbook")
    print(f"line_fix: saved lines for {n} upcoming games, credits left {left}")
    return n

def due(path="games.csv"):
    """True if a game kicks off soon and its line wasn't pulled inside that window yet."""
    now = datetime.datetime.now(P.ET)
    saved = read(SB)
    for g in schedule(path):
        k = kick(g)
        if k is None or not (now < k <= now + WINDOW):
            continue
        s = saved.get(g["game_id"])
        if not s:
            return True
        pulled = datetime.datetime.strptime(s["pulled_at"].replace(" ET", ""), "%Y-%m-%d %H:%M").replace(tzinfo=P.ET)
        if pulled < k - WINDOW:
            return True
    return False

def apply(path="games.csv"):
    """Write the best available line for every game into games.csv."""
    fixes, sb = read(CORR), read(SB)
    rows = list(csv.DictReader(open(path)))
    cols = list(rows[0].keys())
    used = {"manual": 0, "sportsbook": 0}
    for r in rows:
        src, label = (fixes.get(r["game_id"]), "manual") if r["game_id"] in fixes else (sb.get(r["game_id"]), "sportsbook")
        if not src:
            continue
        for c in LINE_COLS:
            if src.get(c) not in ("", None):
                r[c] = src[c]
        used[label] += 1
    write(path, rows, cols)
    print(f"line_fix: {used['sportsbook']} sportsbook lines, {used['manual']} manual corrections applied")

if __name__ == "__main__":
    # `python line_fix.py pregame` -> pull only if a kickoff is near; pulled=true rebuilds the page
    if len(sys.argv) > 1 and sys.argv[1] == "pregame":
        n = pull() if due() else 0
        if n:
            apply()
        # Also rebuild the page when NFL picks are due to lock (75 minutes before kickoff)
        import nfl_pregame
        picks = len(nfl_pregame.waiting(P.load_games(types=P.ALL_GAMES)))
        out = os.environ.get("GITHUB_OUTPUT")
        if out:
            open(out, "a").write(f"pulled={'true' if n or picks else 'false'}\n")
        print(f"{n} lines pulled, {picks} pick(s) ready to lock")
