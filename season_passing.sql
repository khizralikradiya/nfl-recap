SELECT MAX(player_display_name) AS player, MAX(team) AS team,
       SUM(passing_yards) AS yards, SUM(passing_tds) AS tds
FROM stats WHERE season_type = 'REG'
GROUP BY player_id ORDER BY yards DESC LIMIT 10;
