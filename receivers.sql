SELECT player_display_name AS "Player", team AS "Team",
       receptions AS "Rec", targets AS "Tgt", receiving_yards AS "Yds", receiving_tds AS "TD"
FROM stats
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
ORDER BY receiving_yards DESC, "Player" LIMIT 5;
