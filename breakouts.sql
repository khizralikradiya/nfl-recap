WITH weekly AS (
  SELECT player_id, player_display_name, team, position, week,
         COALESCE(rushing_yards,0) + COALESCE(receiving_yards,0) AS yds
  FROM stats WHERE position IN ('RB','WR','TE','QB')
),
with_prev AS (
  SELECT *, LAG(yds) OVER (PARTITION BY player_id ORDER BY week) AS prev
  FROM weekly
)
SELECT player_display_name AS "Player", team AS "Team", position AS "Pos",
       prev AS "Prev Game", yds AS "This Week", '+' || CAST(yds - prev AS VARCHAR) AS "Jump"
FROM with_prev
WHERE week = (SELECT MAX(week) FROM games WHERE home_score IS NOT NULL)
  AND prev IS NOT NULL AND yds > prev
ORDER BY yds - prev DESC, "Player" LIMIT 5;
