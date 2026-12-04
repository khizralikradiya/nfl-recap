-- Strength of schedule: how good were the opponents a team has played,
-- and how good are the opponents it still has left?
-- "Good" = opponent's win % and point differential per game so far.
WITH g AS (
  SELECT home_team AS team, away_team AS opp, week, home_score AS pf, away_score AS pa
  FROM games WHERE game_type = 'REG'
  UNION ALL
  SELECT away_team, home_team, week, away_score, home_score
  FROM games WHERE game_type = 'REG'
),
strength AS (
  SELECT team,
         AVG(CASE WHEN pf > pa THEN 1.0 WHEN pf = pa THEN 0.5 ELSE 0 END) AS winp,
         AVG(pf - pa) AS pd
  FROM g WHERE pf IS NOT NULL
  GROUP BY team
)
SELECT g.team AS "Team",
       ROUND(100 * AVG(CASE WHEN g.pf IS NOT NULL THEN s.winp END), 1) AS "Past Opp Win %",
       ROUND(AVG(CASE WHEN g.pf IS NOT NULL THEN s.pd END), 1) AS "Past Opp Pt Diff",
       COUNT(*) FILTER (WHERE g.pf IS NULL) AS "Games Left",
       ROUND(100 * AVG(CASE WHEN g.pf IS NULL THEN s.winp END), 1) AS "Left Opp Win %",
       ROUND(AVG(CASE WHEN g.pf IS NULL THEN s.pd END), 1) AS "Left Opp Pt Diff"
FROM g JOIN strength s ON s.team = g.opp
GROUP BY g.team
ORDER BY "Left Opp Pt Diff" DESC;
