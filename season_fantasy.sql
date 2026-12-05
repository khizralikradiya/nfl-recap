SELECT MAX(player_display_name) AS "Player", MAX(position) AS "Pos",
       ARG_MAX(team, week) AS "Team", ROUND(SUM(fantasy_points_ppr), 1) AS "PPR Pts"
FROM stats WHERE season_type = 'REG'
GROUP BY player_id ORDER BY "PPR Pts" DESC, "Player" LIMIT 10;
