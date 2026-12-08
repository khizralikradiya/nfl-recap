"""Team EPA (Expected Points Added) from nflverse play-by-play data.

EPA measures how much each play changed a team's expected points, so it
captures how well a team actually played, not just the final score
(fumbles, missed kicks and garbage time make points noisy).

Garbage time is left out: plays where the offense's win chance was under 15%
or over 85% (the game was basically decided). Tested on 2015-2026
(model_lab3.py): same winners picked on unseen seasons, smaller misses.

Saves team_epa.csv: one row per team, per week, per side (offense/defense),
with play counts, total EPA, successful plays, and pass/rush splits.
"""
import nflreadpy as nfl
import polars as pl

GARBAGE = 0.15   # drop plays where the offense's win chance is below this or above 1 - this

def build(season, path="team_epa.csv"):
    pbp = nfl.load_pbp([season])
    plays = pbp.filter(
        pl.col("play_type").is_in(["pass", "run"])          # real offensive plays only
        & pl.col("epa").is_not_null()
        & (pl.col("season_type") == "REG")
        & pl.col("posteam").is_not_null()
        & pl.col("wp").is_between(GARBAGE, 1 - GARBAGE)
    )
    is_pass = pl.col("play_type") == "pass"

    def side(team_col, name):
        return (plays.group_by([team_col, "week"])
                .agg(pl.len().alias("plays"),
                     pl.col("epa").sum().alias("epa"),
                     pl.col("success").sum().alias("success"),
                     is_pass.sum().alias("pass_plays"),
                     pl.col("epa").filter(is_pass).sum().alias("pass_epa"),
                     (~is_pass).sum().alias("rush_plays"),
                     pl.col("epa").filter(~is_pass).sum().alias("rush_epa"))
                .rename({team_col: "team"})
                .with_columns(pl.lit(name).alias("side")))

    out = pl.concat([side("posteam", "off"), side("defteam", "def")]).sort(["team", "week", "side"])
    out.write_csv(path)
    return out.shape

if __name__ == "__main__":
    print("Team EPA:", build(2026))
