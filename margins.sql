WITH latest AS (SELECT MAX(week) AS wk FROM games WHERE home_score IS NOT NULL)
SELECT away_team, away_score, home_team, home_score,
       ABS(home_score - away_score) AS margin
FROM games, latest
WHERE week = latest.wk
ORDER BY margin DESC;
