WITH latest AS (SELECT MAX(week) AS wk FROM games WHERE home_score IS NOT NULL)
SELECT player_display_name, position, team,
       ROUND(fantasy_points_ppr, 1) AS ppr_points
FROM stats, latest
WHERE week = latest.wk
ORDER BY fantasy_points_ppr DESC
LIMIT 10;
