"""Downloads past seasons for testing the model (run once; a few minutes per season).

Saves into history/:
  games-YYYY.csv     schedule, scores, closing Vegas lines, starting QBs, rest, weather
  epa-YYYY.csv       team EPA per week (offense and defense), from play-by-play
  injuries-YYYY.csv  weekly injury reports (Out / Doubtful / Questionable)

Skips files that already exist, so it's safe to re-run if it stops partway.
"""
import os, sys
import nflreadpy as nfl
import get_epa

SEASONS = [int(s) for s in sys.argv[1:]] or list(range(2015, 2026))
os.makedirs("history", exist_ok=True)
for season in SEASONS:
    g, e, i = (f"history/{k}-{season}.csv" for k in ("games", "epa", "injuries"))
    if not os.path.exists(g):
        nfl.load_schedules([season]).write_csv(g)
    if not os.path.exists(e):
        get_epa.build(season, e)
    if not os.path.exists(i):
        try:
            nfl.load_injuries([season]).write_csv(i)
        except Exception as ex:
            print(season, "injuries skipped:", ex)
    print(season, "done")
print("Done. Files are in the history folder.")
