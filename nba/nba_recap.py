"""AI recap of the latest finished NBA night.

1. Picks the most recent date where every game is final and no recap exists yet.
2. Downloads each game's box score from ESPN (free, no key).
3. Asks Gemini for a short recap using ONLY those numbers.
4. Fact-checks it: every number must appear in the data, and every player it
   names must have played that night. If the check fails, Gemini gets the list
   of errors and rewrites (up to 3 tries). It only publishes a clean recap.

    python3 nba/nba_recap.py              # latest finished night
    python3 nba/nba_recap.py 2026-12-11   # a specific night
"""
import json, os, re, sys, time
import urllib.request
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nba_model as M
from get_nba import get

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "recaps")
SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event="
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
STATS = ["MIN", "PTS", "REB", "AST", "STL", "BLK", "FG", "3PT", "FT", "TO", "+/-"]


def latest_night(games):
    by_day = defaultdict(list)
    for g in games:
        if g["stype"] in (2, 3, 5):
            by_day[g["date"]].append(g)
    done = [d for d, gs in by_day.items() if all(x["completed"] for x in gs)]
    if not done:
        return None, []
    d = max(done)
    if os.path.exists(os.path.join(OUT, f"{d}.md")):
        return None, []
    return d, by_day[d]


def box(game_id):
    data = get(SUMMARY + str(game_id))
    rows = []
    for side in data.get("boxscore", {}).get("players", []):
        team = side["team"]["abbreviation"]
        for block in side.get("statistics", []):
            labels = block.get("labels") or block.get("names") or []
            for a in block.get("athletes", []):
                if a.get("didNotPlay") or not a.get("stats"):
                    continue
                st = dict(zip(labels, a["stats"]))
                rows.append({"player": a["athlete"]["displayName"], "team": team,
                             **{k: st.get(k, "") for k in STATS}})
    return rows


def tables(night):
    lines, players = [], []
    for g in night:
        h, a = g["home"], g["away"]
        line = M.home_line(g)
        vegas = "" if line is None else f" | Vegas line: {h} {line:+g}"
        win = h if g["home_score"] > g["away_score"] else a
        by = abs(g["home_score"] - g["away_score"])
        lines.append(f"{a} {g['away_score']} at {h} {g['home_score']} ({win} won by {by}){vegas}")
        players += box(g["id"])
        time.sleep(0.3)
    players.sort(key=lambda r: -int(r["PTS"] or 0))
    head = " | ".join(["player", "team"] + STATS)
    pl = [head] + [" | ".join([r["player"], r["team"]] + [str(r[k]) for k in STATS]) for r in players]
    return "\n".join(lines), "\n".join(pl), players


def check(text, source, players):
    """Numbers must appear in the data; capitalized two-word names must be real players
    or teams. Returns a list of problems."""
    problems = []
    nums_ok = set(re.findall(r"\d+(?:\.\d+)?", source))
    for n in set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text)):
        if n not in nums_ok and len(n) > 1:
            problems.append(f"the number {n} is not in the data")
    names = {r["player"] for r in players}
    last = {n.split()[-1] for n in names}
    for full in set(re.findall(r"\b([A-Z][a-zA-Z'.-]+(?: [A-Z][a-zA-Z'.-]+)+)\b", text)):
        parts = full.split()
        if parts[-1] in last and full not in names and not any(full in n for n in names):
            problems.append(f'"{full}" did not play tonight (check the spelling against the box score)')
    return problems


def write(day, night):
    from google import genai
    scores, box_text, players = tables(night)
    prompt = f"""You are an NBA writer. Write a fun recap of the NBA games on {day} for fans.
Use ONLY the data below. Do not invent any facts, scores, stats or players.
Include a headline, every final score, the best individual performance, any upset
(an underdog by the Vegas line winning), and the closest game. Use players' full names
as written in the data. Skip any section the data can't support, and never mention
missing data. Put a blank line before every bullet list. Under 300 words.

### Final scores
{scores}

### Player box scores (sorted by points)
{box_text}"""
    source = scores + "\n" + box_text + "\n" + day
    client = genai.Client()
    ask, text, problems = prompt, "", []
    for attempt in range(3):
        for wait in range(5):
            try:
                text = client.models.generate_content(model=MODEL, contents=ask).text
                break
            except Exception as e:
                print(f"AI busy ({e}), retrying in 30s"); time.sleep(30)
        else:
            sys.exit("AI unavailable - run it again later")
        problems = check(text, source, players)
        if not problems:
            os.makedirs(OUT, exist_ok=True)
            open(os.path.join(OUT, f"{day}.md"), "w").write(text)
            print(f"Fact-check passed (attempt {attempt + 1}); saved nba/recaps/{day}.md")
            return True
        print(f"Fact-check found {len(problems)} problem(s):", *problems, sep="\n  - ")
        ask = (prompt + "\n\nYour previous draft had these errors:\n- " + "\n- ".join(problems)
               + "\n\nRewrite the whole piece using only the data above.")
    os.makedirs(os.path.join(OUT, "drafts"), exist_ok=True)
    open(os.path.join(OUT, "drafts", f"{day}.md"), "w").write(text)
    sys.exit(f"Not published: {len(problems)} fact-check problem(s) left; draft saved")


if __name__ == "__main__":
    games = M.load({max(int(f[6:10]) for f in os.listdir(M.DATA) if f.startswith("games-"))})
    if len(sys.argv) > 1:
        day = sys.argv[1]
        night = [g for g in games if g["date"] == day and g["completed"]]
    else:
        day, night = latest_night(games)
    if not night:
        print("No finished NBA night needs a recap"); sys.exit(0)
    write(day, night)
