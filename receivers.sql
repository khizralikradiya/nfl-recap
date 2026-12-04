SELECT player_display_name, team, receiving_yards, receiving_tds
FROM stats
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
ORDER BY receiving_yards DESC
LIMIT 5;
