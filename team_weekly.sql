-- Points scored and allowed by every team in every game (for the charts)
SELECT home_team AS team, week, home_score AS pts_for, away_score AS pts_against
FROM games WHERE home_score IS NOT NULL AND game_type = 'REG'
UNION ALL
SELECT away_team, week, away_score, home_score
FROM games WHERE home_score IS NOT NULL AND game_type = 'REG'
ORDER BY team, week;
