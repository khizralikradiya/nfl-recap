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
