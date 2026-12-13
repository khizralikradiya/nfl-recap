"""Download player box scores for every finished NBA game (ESPN, free, no key).

    python3 nba/get_box.py            # this season + last season (fast, used nightly)
    python3 nba/get_box.py --history  # every season since 2015 (first run, ~15-20 min)

Safe to stop and restart: games already saved are skipped.
Writes nba/data/box-YYYY.csv: one row per player per game, including players
who sat out (dnp=1) and ESPN's reason ("INJURY/ILLNESS - ...", "COACH'S DECISION").
"""
import csv, os, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from get_nba import get, current_season, FIRST, OUT
import nba_model as M

SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event="
FIELDS = ["game_id", "season", "date", "team", "player_id", "player", "starter", "dnp", "reason",
          "MIN", "PTS", "REB", "AST", "STL", "BLK", "TO", "FG", "3PT", "FT", "PM"]


def parse(game):
    try:
        data = get(SUMMARY + game["id"])
    except Exception as e:
        print(f"  skipped game {game['id']} ({e})")
        return []
    rows = []
    for side in data.get("boxscore", {}).get("players", []):
        team = side["team"]["abbreviation"]
        for block in side.get("statistics", [])[:1]:
            labels = block.get("labels") or block.get("names") or []
            for a in block.get("athletes", []):
                st = dict(zip(labels, a.get("stats") or []))
                dnp = int(bool(a.get("didNotPlay")) or not a.get("stats"))
                rows.append({"game_id": game["id"], "season": game["season"], "date": game["date"],
                             "team": team, "player_id": a["athlete"].get("id", ""),
                             "player": a["athlete"].get("displayName", ""),
                             "starter": int(bool(a.get("starter"))), "dnp": dnp,
                             "reason": (a.get("reason") or "").replace(",", " "),
                             **{k: st.get(k, "") for k in ["MIN", "PTS", "REB", "AST", "STL", "BLK", "TO", "FG", "3PT", "FT"]},
                             "PM": st.get("+/-", "")})
    return rows


def season(s):
    path = os.path.join(OUT, f"box-{s}.csv")
    have = set()
    if os.path.exists(path):
        have = {r["game_id"] for r in csv.DictReader(open(path))}
    todo = [g for g in M.load({s}) if g["completed"] and g["id"] not in have]
    if not todo:
        print(f"{s}: up to date ({len(have)} games)")
        return
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        with ThreadPoolExecutor(max_workers=8) as pool:
            for i, rows in enumerate(pool.map(parse, todo), 1):
                w.writerows(rows)
                if i % 200 == 0:
                    f.flush()
                    print(f"  {s}: {i}/{len(todo)} games")
    print(f"{s}: added {len(todo)} games -> {path}")


if __name__ == "__main__":
    cur = current_season()
    seasons = range(FIRST, cur + 1) if "--history" in sys.argv else [cur - 1, cur]
    for s in seasons:
        season(s)
