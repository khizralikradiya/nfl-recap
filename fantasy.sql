SELECT player_display_name AS "Player", position AS "Pos", team AS "Team",
       ROUND(fantasy_points_ppr, 1) AS "PPR Pts"
FROM stats
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
ORDER BY fantasy_points_ppr DESC, "Player" LIMIT 10;
