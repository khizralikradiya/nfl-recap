SELECT MAX(player_display_name) AS player, MAX(position) AS pos, MAX(team) AS team,
       ROUND(SUM(fantasy_points_ppr), 1) AS ppr_points
FROM stats WHERE season_type = 'REG'
GROUP BY player_id ORDER BY ppr_points DESC LIMIT 10;
