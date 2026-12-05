import nflreadpy as nfl

SEASON = 2026

# Game schedule + final scores
games = nfl.load_schedules([SEASON])
games.write_csv("games.csv")

# Player stats, one row per player per week
stats = nfl.load_player_stats([SEASON])
stats.write_csv("player_stats.csv")

print("Games:", games.shape, "| Player stats:", stats.shape)

teams = nfl.load_teams()
teams.write_csv("teams.csv")
print("Teams:", teams.shape)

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
