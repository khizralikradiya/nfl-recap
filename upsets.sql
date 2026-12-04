WITH latest AS (SELECT MAX(week) AS wk FROM games WHERE home_score IS NOT NULL)
SELECT away_team || ' @ ' || home_team AS "Matchup",
       CAST(away_score AS VARCHAR) || ' - ' || CAST(home_score AS VARCHAR) AS "Final",
       CASE WHEN spread_line > 0 THEN home_team ELSE away_team END
         || ' -' || CAST(ABS(spread_line) AS VARCHAR) AS "Pregame Line",
       CASE WHEN home_score > away_score THEN home_team ELSE away_team END AS "Underdog Winner"
FROM games, latest
WHERE week = latest.wk
  AND home_score IS NOT NULL AND spread_line IS NOT NULL
  AND home_score <> away_score
  AND ((spread_line > 0 AND home_score < away_score)
    OR (spread_line < 0 AND home_score > away_score))
ORDER BY ABS(spread_line) DESC;
