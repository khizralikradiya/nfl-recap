WITH results AS (
  SELECT home_team AS team,
         CASE WHEN home_score > away_score THEN 1 ELSE 0 END AS w,
         CASE WHEN home_score < away_score THEN 1 ELSE 0 END AS l,
         CASE WHEN home_score = away_score THEN 1 ELSE 0 END AS t
  FROM games WHERE home_score IS NOT NULL AND game_type = 'REG'
  UNION ALL
  SELECT away_team,
         CASE WHEN away_score > home_score THEN 1 ELSE 0 END,
         CASE WHEN away_score < home_score THEN 1 ELSE 0 END,
         CASE WHEN away_score = home_score THEN 1 ELSE 0 END
  FROM games WHERE home_score IS NOT NULL AND game_type = 'REG'
)
SELECT team AS "Team",
       CAST(SUM(w) AS VARCHAR) || '-' || CAST(SUM(l) AS VARCHAR) || '-' || CAST(SUM(t) AS VARCHAR) AS "Record",
       ROUND((SUM(w) + 0.5 * SUM(t)) / COUNT(*), 3) AS "Win %"
FROM results
GROUP BY team
ORDER BY "Win %" DESC;
