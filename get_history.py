"""Downloads past seasons for testing the model (run once, takes a few minutes).

Saves into history/:
  games-YYYY.csv  schedule, scores and closing Vegas lines
  epa-YYYY.csv    team EPA per week (offense and defense), from play-by-play
"""
import os, sys
import nflreadpy as nfl
import get_epa

SEASONS = [int(s) for s in sys.argv[1:]] or [2023, 2024, 2025]
os.makedirs("history", exist_ok=True)
for season in SEASONS:
    nfl.load_schedules([season]).write_csv(f"history/games-{season}.csv")
    print(season, "games saved")
    print(season, "EPA:", get_epa.build(season, f"history/epa-{season}.csv"))
print("Done. Files are in the history folder.")
