SELECT player_display_name, team, rushing_yards, rushing_tds
FROM stats
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
ORDER BY rushing_yards DESC
LIMIT 5;
