SELECT player_display_name AS "Player", team AS "Team",
       carries AS "Car", rushing_yards AS "Yds", rushing_tds AS "TD"
FROM stats
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
ORDER BY rushing_yards DESC, "Player" LIMIT 5;
