-- QB efficiency: EPA per dropback and completion % over expected (CPOE)
SELECT MAX(player_display_name) AS "Player", ARG_MAX(team, week) AS "Team",
       SUM(attempts) AS "Att",
       ROUND(SUM(passing_epa) / SUM(attempts + sacks_suffered), 3) AS "EPA / Dropback",
       ROUND(SUM(passing_cpoe * attempts) / SUM(CASE WHEN passing_cpoe IS NOT NULL THEN attempts END), 1) AS "CPOE",
       ROUND(1.0 * SUM(passing_yards) / SUM(attempts), 1) AS "Yds / Att",
       SUM(passing_tds) AS "TD", SUM(passing_interceptions) AS "INT"
FROM stats
WHERE season_type = 'REG' AND position = 'QB'
GROUP BY player_id
HAVING SUM(attempts) >= 150
ORDER BY "EPA / Dropback" DESC
LIMIT 15;
