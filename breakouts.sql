WITH weekly AS (
  SELECT player_display_name, team, position, week,
         COALESCE(rushing_yards,0) + COALESCE(receiving_yards,0) AS scrimmage_yards
  FROM stats
),
with_prev AS (
  SELECT *, LAG(scrimmage_yards) OVER (PARTITION BY player_display_name ORDER BY week) AS prev_yards
  FROM weekly
)
SELECT player_display_name, team, position, prev_yards, scrimmage_yards,
       scrimmage_yards - prev_yards AS jump
FROM with_prev
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
  AND prev_yards IS NOT NULL
ORDER BY jump DESC
LIMIT 5;
