"""Decides which AI write-ups the nightly run needs, then makes them.

- When a week is finished (every game has a score) and it has no recap yet,
  write that week's recap, then refresh the season summary.
- If there's no season summary at all, write one.
An AI failure (busy server, daily limit) never stops the rest of the update.
"""
import csv, os, subprocess, sys

games = [r for r in csv.DictReader(open("games.csv")) if r["game_type"] == "REG"]
weeks = {}
for g in games:
    w = int(g["week"])
    done = g["home_score"] not in ("", "NA")
    weeks.setdefault(w, []).append(done)
complete = [w for w, d in weeks.items() if all(d)]
latest = max(complete) if complete else None

def run(*args):
    print("running:", " ".join(args))
    return subprocess.run([sys.executable, *args]).returncode == 0

new_recap = False
if latest and not os.path.exists(f"recaps/week-{latest:02d}.md"):
    new_recap = run("make_recap.py", str(latest))
    if not new_recap:
        print(f"::warning::AI recap for week {latest} failed - check the GEMINI_API_KEY secret")
force = os.environ.get("REFRESH_SEASON") == "true"
if new_recap or force or not os.path.exists("recaps/season.md"):
    if not run("make_season.py"):
        print("::warning::AI season summary failed - check the GEMINI_API_KEY secret")
print("latest complete week:", latest)
