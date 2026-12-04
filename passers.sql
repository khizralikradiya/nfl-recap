SELECT player_display_name, team, passing_yards, passing_tds
FROM stats
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
ORDER BY passing_yards DESC
LIMIT 5;
