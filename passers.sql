SELECT player_display_name AS "Player", team AS "Team",
       CAST(completions AS VARCHAR) || '/' || CAST(attempts AS VARCHAR) AS "Cmp/Att",
       passing_yards AS "Yds", passing_tds AS "TD"
FROM stats
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
ORDER BY passing_yards DESC, "Player" LIMIT 5;
