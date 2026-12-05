SELECT MAX(player_display_name) AS "Player", ARG_MAX(team, week) AS "Team",
       SUM(receiving_yards) AS "Yds", SUM(receiving_tds) AS "TD"
FROM stats WHERE season_type = 'REG'
GROUP BY player_id ORDER BY "Yds" DESC, "Player" LIMIT 10;
