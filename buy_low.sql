-- Buy low: players getting lots of chances (targets + carries) but scoring
-- fewer fantasy points than those chances usually produce. Likely to bounce back.
-- "Expected" points come from a simple linear regression, fit separately
-- for each position: PPR points per game vs opportunities per game.
WITH p AS (
  SELECT player_id, MAX(player_display_name) AS name, MAX(position) AS pos,
         ARG_MAX(team, week) AS team, COUNT(*) AS gp,
         1.0 * SUM(COALESCE(targets,0) + COALESCE(carries,0)) / COUNT(*) AS opp_g,
         SUM(fantasy_points_ppr) / COUNT(*) AS ppr_g
  FROM stats
  WHERE season_type = 'REG' AND position IN ('WR', 'TE', 'RB')
  GROUP BY player_id
  HAVING COUNT(*) >= 6
),
fit AS (
  SELECT pos,
         (AVG(opp_g * ppr_g) - AVG(opp_g) * AVG(ppr_g))
           / (AVG(opp_g * opp_g) - AVG(opp_g) * AVG(opp_g)) AS slope,
         AVG(opp_g) AS mx, AVG(ppr_g) AS my
  FROM p WHERE opp_g >= 3
  GROUP BY pos
),
scored AS (
  SELECT p.*, f.my + f.slope * (p.opp_g - f.mx) AS exp_g
  FROM p JOIN fit f ON f.pos = p.pos
  WHERE p.opp_g >= 8
)
SELECT name AS "Player", pos AS "Pos", team AS "Team",
       ROUND(opp_g, 1) AS "Opps / G",
       ROUND(ppr_g, 1) AS "PPR / G",
       ROUND(exp_g, 1) AS "Expected / G",
       ROUND(ppr_g - exp_g, 1) AS "Diff"
FROM scored
ORDER BY ppr_g - exp_g ASC
LIMIT 10;
