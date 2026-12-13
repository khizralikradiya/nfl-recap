import nflreadpy as nfl

SEASON = 2026

# Game schedule + final scores
games = nfl.load_schedules([SEASON])
games.write_csv("games.csv")

# Player stats, one row per player per week
stats = nfl.load_player_stats([SEASON])
stats.write_csv("player_stats.csv")

print("Games:", games.shape, "| Player stats:", stats.shape)

# Last season's schedule (for the Coach of the Year race) and rosters (to find rookies)
nfl.load_schedules([SEASON - 1]).write_csv("games_last.csv")
try:
    nfl.load_rosters([SEASON]).write_csv("rosters.csv")
except Exception as e:
    print("::warning::Rosters skipped:", e)

teams = nfl.load_teams()
teams.write_csv("teams.csv")
print("Teams:", teams.shape)

# Weekly injury reports (used to tell when a team's usual QB is Out or Doubtful)
try:
    inj = nfl.load_injuries([SEASON])
    inj.write_csv("injuries.csv")
    print("Injury reports:", inj.shape)
except Exception as e:
    print("::warning::Injury reports skipped:", e)

# Snap counts (who's a regular, for valuing non-QB injuries)
try:
    nfl.load_snap_counts([SEASON]).write_csv("snaps.csv")
    print("Snap counts saved")
except Exception as e:
    print("::warning::Snap counts skipped:", e)

# Vegas lines: save sportsbook lines for upcoming games, then use the best line for every game
import line_fix
line_fix.pull(only_missing=True)
line_fix.apply()

# Team efficiency (EPA) from play-by-play data
try:
    import get_epa
    print("Team EPA:", get_epa.build(SEASON))
except Exception as e:
    print("Team EPA skipped:", e)
