SELECT MAX(player_display_name) AS player, MAX(team) AS team,
       SUM(rushing_yards) AS yards, SUM(rushing_tds) AS tds
FROM stats WHERE season_type = 'REG'
GROUP BY player_id ORDER BY yards DESC LIMIT 10;
