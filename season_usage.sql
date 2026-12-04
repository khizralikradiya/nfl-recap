-- Season usage: each player's share of his team's targets and air yards
-- (counted only in games he played for that team, so traded players are fair)
WITH team_week AS (
  SELECT team, week, SUM(targets) AS team_tgt, SUM(receiving_air_yards) AS team_air
  FROM stats WHERE season_type = 'REG'
  GROUP BY team, week
),
p AS (
  SELECT s.player_id, s.player_display_name, s.position, s.team, s.week,
         s.targets, s.receiving_air_yards, s.receiving_yards, t.team_tgt, t.team_air
  FROM stats s JOIN team_week t ON s.team = t.team AND s.week = t.week
  WHERE s.season_type = 'REG' AND s.position IN ('WR', 'TE', 'RB')
)
SELECT MAX(player_display_name) AS "Player", MAX(position) AS "Pos",
       ARG_MAX(team, week) AS "Team",
       SUM(targets) AS "Tgt",
       ROUND(100.0 * SUM(targets) / SUM(team_tgt), 1) AS "Tgt Share %",
       ROUND(100.0 * SUM(receiving_air_yards) / SUM(team_air), 1) AS "Air Yds Share %",
       ROUND(1.5 * SUM(targets) / SUM(team_tgt)
           + 0.7 * SUM(receiving_air_yards) / SUM(team_air), 2) AS "WOPR",
       SUM(receiving_yards) AS "Yds"
FROM p
GROUP BY player_id
HAVING SUM(targets) >= 30
ORDER BY "WOPR" DESC
LIMIT 15;
