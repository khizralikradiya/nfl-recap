-- Each team's record against the spread (ATS) and on the over/under
WITH g AS (
  SELECT home_team AS team, home_score - away_score - spread_line AS cover_margin,
         home_score + away_score - total_line AS total_margin
  FROM games WHERE home_score IS NOT NULL AND spread_line IS NOT NULL AND game_type = 'REG'
  UNION ALL
  SELECT away_team, spread_line - (home_score - away_score),
         home_score + away_score - total_line
  FROM games WHERE home_score IS NOT NULL AND spread_line IS NOT NULL AND game_type = 'REG'
)
SELECT team AS "Team",
       CAST(COUNT(*) FILTER (WHERE cover_margin > 0) AS VARCHAR) || '-' ||
       CAST(COUNT(*) FILTER (WHERE cover_margin < 0) AS VARCHAR) || '-' ||
       CAST(COUNT(*) FILTER (WHERE cover_margin = 0) AS VARCHAR) AS "ATS Record",
       ROUND(100.0 * COUNT(*) FILTER (WHERE cover_margin > 0)
             / NULLIF(COUNT(*) FILTER (WHERE cover_margin <> 0), 0), 1) AS "Cover %",
       ROUND(AVG(cover_margin), 1) AS "Avg Cover Margin",
       CAST(COUNT(*) FILTER (WHERE total_margin > 0) AS VARCHAR) || '-' ||
       CAST(COUNT(*) FILTER (WHERE total_margin < 0) AS VARCHAR) AS "Over-Under"
FROM g
GROUP BY team
ORDER BY "Cover %" DESC, "Avg Cover Margin" DESC;
