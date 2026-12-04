WITH latest AS (SELECT MAX(week) AS wk FROM games WHERE home_score IS NOT NULL)
SELECT away_team || ' @ ' || home_team AS "Matchup",
       CAST(away_score AS VARCHAR) || ' - ' || CAST(home_score AS VARCHAR) AS "Final",
       CASE WHEN home_score > away_score THEN home_team
            WHEN away_score > home_score THEN away_team ELSE 'Tie' END AS "Winner"
FROM games, latest
WHERE week = latest.wk AND home_score IS NOT NULL
ORDER BY gameday, gametime;
