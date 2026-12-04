WITH results AS (
  SELECT home_team AS team,
         CASE WHEN home_score > away_score THEN 1 ELSE 0 END AS win,
         CASE WHEN home_score < away_score THEN 1 ELSE 0 END AS loss,
         CASE WHEN home_score = away_score THEN 1 ELSE 0 END AS tie
  FROM games WHERE home_score IS NOT NULL AND game_type = 'REG'
  UNION ALL
  SELECT away_team,
         CASE WHEN away_score > home_score THEN 1 ELSE 0 END,
         CASE WHEN away_score < home_score THEN 1 ELSE 0 END,
         CASE WHEN away_score = home_score THEN 1 ELSE 0 END
  FROM games WHERE home_score IS NOT NULL AND game_type = 'REG'
)
SELECT team, SUM(win) AS wins, SUM(loss) AS losses, SUM(tie) AS ties
FROM results
GROUP BY team
ORDER BY wins DESC, losses ASC;
