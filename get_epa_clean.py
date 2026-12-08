"""Team offense EPA per week with garbage time removed, for model testing.

Garbage time = plays where the offense's win chance (nflverse "wp") was below
X or above 1 - X, i.e. the game was basically decided. Saves one column per
cutoff (5%, 10%, 15%, 20%) into history/epa_clean-YYYY.csv.

    python3 get_epa_clean.py            # 2015-2026, skips files that exist
"""
import os, sys
import nflreadpy as nfl
import polars as pl

CUTS = {"05": 0.05, "10": 0.10, "15": 0.15, "20": 0.20}
SEASONS = [int(s) for s in sys.argv[1:]] or list(range(2015, 2027))

def build(season, path):
    pbp = nfl.load_pbp([season])
    plays = pbp.filter(pl.col("play_type").is_in(["pass", "run"]) & pl.col("epa").is_not_null()
                       & (pl.col("season_type") == "REG") & pl.col("posteam").is_not_null()
                       & pl.col("wp").is_not_null())
    aggs = [pl.len().alias("plays"), pl.col("epa").sum().alias("epa_all")]
    for k, c in CUTS.items():
        keep = (pl.col("wp") >= c) & (pl.col("wp") <= 1 - c)
        aggs += [pl.col("epa").filter(keep).sum().alias(f"epa_{k}"), keep.sum().alias(f"plays_{k}")]
    out = plays.group_by(["posteam", "week"]).agg(aggs).rename({"posteam": "team"}).sort(["team", "week"])
    out.write_csv(path)

os.makedirs("history", exist_ok=True)
for s in SEASONS:
    p = f"history/epa_clean-{s}.csv"
    if s == 2026 or not os.path.exists(p):      # 2026 is refreshed every run
        try:
            build(s, p)
        except Exception as e:
            print(s, "failed:", e); continue
    print(s, "done")
print("Done. Now run: python3 model_lab3.py")
