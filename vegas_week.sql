-- How each game finished against the betting line and the over/under
WITH latest AS (SELECT MAX(week) AS wk FROM games WHERE home_score IS NOT NULL)
SELECT away_team || ' @ ' || home_team AS "Matchup",
       CAST(away_score AS VARCHAR) || ' - ' || CAST(home_score AS VARCHAR) AS "Final",
       CASE WHEN spread_line = 0 THEN 'Pick''em'
            ELSE CASE WHEN spread_line > 0 THEN home_team ELSE away_team END
                 || ' -' || CAST(ABS(spread_line) AS VARCHAR) END AS "Line",
       CASE WHEN home_score - away_score > spread_line THEN home_team
            WHEN home_score - away_score < spread_line THEN away_team
            ELSE 'Push' END AS "Covered",
       CAST(total_line AS VARCHAR) AS "O/U Line",
       CASE WHEN home_score + away_score > total_line THEN 'Over ('  || CAST(home_score + away_score AS VARCHAR) || ')'
            WHEN home_score + away_score < total_line THEN 'Under (' || CAST(home_score + away_score AS VARCHAR) || ')'
            ELSE 'Push' END AS "Result"
FROM games, latest
WHERE week = latest.wk AND home_score IS NOT NULL AND spread_line IS NOT NULL
ORDER BY gameday, gametime;
