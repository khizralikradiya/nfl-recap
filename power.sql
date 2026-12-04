-- Power rankings: my own formula, not just win-loss record
--   50% point differential per game, 30% win %, 20% recent form (last 4 games)
-- Each part is converted to a z-score (how far above/below league average)
-- so they can be added together fairly. Also shows movement since last week.
WITH g AS (
  SELECT home_team AS team, week, home_score AS pf, away_score AS pa
  FROM games WHERE home_score IS NOT NULL AND game_type = 'REG'
  UNION ALL
  SELECT away_team, week, away_score, home_score
  FROM games WHERE home_score IS NOT NULL AND game_type = 'REG'
),
played AS (SELECT MAX(week) AS m FROM g),
complete AS (
  SELECT MAX(week) AS w FROM (
    SELECT week FROM games WHERE game_type = 'REG'
    GROUP BY week HAVING COUNT(*) = COUNT(home_score)) x
),
cut AS (
  SELECT 'now' AS k, m AS c FROM played
  UNION ALL
  SELECT 'prev', CASE WHEN complete.w = played.m THEN played.m - 1 ELSE complete.w END
  FROM played, complete
),
base AS (
  SELECT cut.k, g.team, g.week, g.pf, g.pa,
         ROW_NUMBER() OVER (PARTITION BY cut.k, g.team ORDER BY g.week DESC) AS recent
  FROM g JOIN cut ON g.week <= cut.c
),
t AS (
  SELECT k, team,
         SUM(CASE WHEN pf > pa THEN 1 ELSE 0 END) AS w,
         SUM(CASE WHEN pf < pa THEN 1 ELSE 0 END) AS l,
         SUM(CASE WHEN pf = pa THEN 1 ELSE 0 END) AS ties,
         (SUM(CASE WHEN pf > pa THEN 1.0 WHEN pf = pa THEN 0.5 ELSE 0 END)) / COUNT(*) AS winp,
         AVG(pf - pa) AS pd,
         AVG(CASE WHEN recent <= 4 THEN pf - pa END) AS form
  FROM base GROUP BY k, team
),
z AS (
  SELECT *,
    (pd - AVG(pd) OVER (PARTITION BY k))
      / SQRT(AVG(pd * pd) OVER (PARTITION BY k) - AVG(pd) OVER (PARTITION BY k) * AVG(pd) OVER (PARTITION BY k)) AS z_pd,
    (winp - AVG(winp) OVER (PARTITION BY k))
      / SQRT(AVG(winp * winp) OVER (PARTITION BY k) - AVG(winp) OVER (PARTITION BY k) * AVG(winp) OVER (PARTITION BY k)) AS z_win,
    (form - AVG(form) OVER (PARTITION BY k))
      / SQRT(AVG(form * form) OVER (PARTITION BY k) - AVG(form) OVER (PARTITION BY k) * AVG(form) OVER (PARTITION BY k)) AS z_form
  FROM t
),
ranked AS (
  SELECT *, 0.5 * z_pd + 0.3 * z_win + 0.2 * z_form AS score,
         RANK() OVER (PARTITION BY k ORDER BY 0.5 * z_pd + 0.3 * z_win + 0.2 * z_form DESC) AS rnk
  FROM z
)
SELECT n.rnk AS "Rank", n.team AS "Team",
       CAST(n.w AS VARCHAR) || '-' || CAST(n.l AS VARCHAR) ||
         CASE WHEN n.ties > 0 THEN '-' || CAST(n.ties AS VARCHAR) ELSE '' END AS "Record",
       ROUND(n.pd, 1) AS "Pt Diff / G",
       ROUND(n.form, 1) AS "Last 4 Diff / G",
       ROUND(n.score, 2) AS "Score",
       CASE WHEN p.rnk IS NULL OR p.rnk = n.rnk THEN '—'
            WHEN p.rnk > n.rnk THEN '▲ ' || CAST(p.rnk - n.rnk AS VARCHAR)
            ELSE '▼ ' || CAST(n.rnk - p.rnk AS VARCHAR) END AS "Change"
FROM ranked n LEFT JOIN ranked p ON p.k = 'prev' AND p.team = n.team
WHERE n.k = 'now'
ORDER BY n.rnk;
