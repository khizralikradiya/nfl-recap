-- Team efficiency: EPA (Expected Points Added) per play, offense and defense
-- Offense: higher is better. Defense: EPA allowed, so lower is better.
-- Net = offense minus defense, the best single number for how good a team is.
WITH s AS (
  SELECT team, side, SUM(plays) AS plays, SUM(epa) AS epa, SUM(success) AS success,
         SUM(pass_plays) AS pp, SUM(pass_epa) AS pe, SUM(rush_plays) AS rp, SUM(rush_epa) AS re
  FROM epa
  GROUP BY team, side
)
SELECT o.team AS "Team",
       ROUND(o.epa / o.plays - d.epa / d.plays, 3) AS "Net EPA/Play",
       ROUND(o.epa / o.plays, 3) AS "Off EPA/Play",
       ROUND(d.epa / d.plays, 3) AS "Def EPA/Play",
       ROUND(100.0 * o.success / o.plays, 1) AS "Off Success %",
       ROUND(100.0 * d.success / d.plays, 1) AS "Def Success %",
       ROUND(o.pe / o.pp, 3) AS "Pass EPA/Play",
       ROUND(o.re / o.rp, 3) AS "Rush EPA/Play"
FROM s o JOIN s d ON o.team = d.team AND o.side = 'off' AND d.side = 'def'
ORDER BY "Net EPA/Play" DESC;
