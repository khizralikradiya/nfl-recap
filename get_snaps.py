"""Downloads NFL snap counts (how much each player was on the field) for testing
non-QB injury adjustments. Run once; skips seasons already saved.

    python3 get_snaps.py            # 2015-2026
Saves history/snaps-YYYY.csv (2026 is refreshed every run).
"""
import os, sys
import nflreadpy as nfl

SEASONS = [int(s) for s in sys.argv[1:]] or list(range(2015, 2027))
os.makedirs("history", exist_ok=True)
for season in SEASONS:
    path = f"history/snaps-{season}.csv"
    if os.path.exists(path) and season < 2026:
        print(season, "already saved"); continue
    try:
        nfl.load_snap_counts([season]).write_csv(path)
        print(season, "done")
    except Exception as ex:
        print(season, "skipped:", ex)
print("Done.")
