WITH latest AS (SELECT MAX(week) AS wk FROM games WHERE home_score IS NOT NULL)
SELECT away_team, away_score, home_team, home_score, spread_line,
       CASE WHEN home_score > away_score THEN home_team ELSE away_team END AS winner
FROM games, latest
WHERE week = latest.wk
  AND ((spread_line > 0 AND home_score < away_score)
    OR (spread_line < 0 AND home_score > away_score))
ORDER BY ABS(spread_line) DESC;
