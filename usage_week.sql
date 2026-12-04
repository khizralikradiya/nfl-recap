-- Who the offense ran through this week: share of team targets and air yards
SELECT player_display_name AS "Player", position AS "Pos", team AS "Team",
       targets AS "Tgt",
       ROUND(100 * target_share, 1) AS "Tgt Share %",
       receiving_air_yards AS "Air Yds",
       ROUND(100 * air_yards_share, 1) AS "Air Yds Share %",
       receiving_yards AS "Yds"
FROM stats
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
  AND position IN ('WR', 'TE', 'RB') AND target_share IS NOT NULL
ORDER BY target_share DESC, receiving_air_yards DESC
LIMIT 10;
