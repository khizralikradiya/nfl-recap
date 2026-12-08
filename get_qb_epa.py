"""Quarterback EPA per game, for rating each QB individually.

For every QB dropback (passes, sacks, scrambles), adds up nflverse's qb_epa.
Saves history/qb-YYYY.csv: season, week, team, qb_id, qb_name, dropbacks, qb_epa.

    python3 get_qb_epa.py            # 2014-2026, skips past seasons already saved
"""
import os, sys
import nflreadpy as nfl
import polars as pl

SEASONS = [int(s) for s in sys.argv[1:]] or list(range(2014, 2027))

def build(season, path):
    pbp = nfl.load_pbp([season])
    db = pbp.filter((pl.col("qb_dropback") == 1) & (pl.col("season_type") == "REG")
                    & pl.col("id").is_not_null() & pl.col("qb_epa").is_not_null())
    name = "name" if "name" in db.columns else "passer_player_name"
    out = (db.group_by(["week", "posteam", "id"])
             .agg(pl.col(name).drop_nulls().first().alias("qb_name"),
                  pl.len().alias("dropbacks"), pl.col("qb_epa").sum().alias("qb_epa"))
             .rename({"posteam": "team", "id": "qb_id"})
             .with_columns(pl.lit(season).alias("season"))
             .select(["season", "week", "team", "qb_id", "qb_name", "dropbacks", "qb_epa"])
             .sort(["week", "team", "dropbacks"], descending=[False, False, True]))
    out.write_csv(path)

os.makedirs("history", exist_ok=True)
for s in SEASONS:
    p = f"history/qb-{s}.csv"
    if s == 2026 or not os.path.exists(p):
        try:
            build(s, p)
        except Exception as e:
            print(s, "failed:", e); continue
    print(s, "done")
print("Done. Now run: python3 model_lab4.py")
