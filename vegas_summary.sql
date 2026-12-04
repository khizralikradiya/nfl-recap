-- League-wide: how often the favorite wins, covers, and how often games go over
WITH g AS (
  SELECT *, home_score - away_score AS margin
  FROM games
  WHERE home_score IS NOT NULL AND spread_line IS NOT NULL AND spread_line <> 0
    AND game_type = 'REG'
)
SELECT 'Favorites win outright' AS "Stat",
       CAST(COUNT(*) FILTER (WHERE SIGN(margin) = SIGN(spread_line)) AS VARCHAR) || ' of ' ||
       CAST(COUNT(*) FILTER (WHERE margin <> 0) AS VARCHAR) AS "Count",
       ROUND(100.0 * COUNT(*) FILTER (WHERE SIGN(margin) = SIGN(spread_line))
             / COUNT(*) FILTER (WHERE margin <> 0), 1) AS "%"
FROM g
UNION ALL
SELECT 'Favorites cover the spread',
       CAST(COUNT(*) FILTER (WHERE (spread_line > 0 AND margin > spread_line) OR (spread_line < 0 AND margin < spread_line)) AS VARCHAR)
         || ' of ' || CAST(COUNT(*) FILTER (WHERE margin <> spread_line) AS VARCHAR),
       ROUND(100.0 * COUNT(*) FILTER (WHERE (spread_line > 0 AND margin > spread_line) OR (spread_line < 0 AND margin < spread_line))
             / COUNT(*) FILTER (WHERE margin <> spread_line), 1)
FROM g
UNION ALL
SELECT 'Games going over the total',
       CAST(COUNT(*) FILTER (WHERE home_score + away_score > total_line) AS VARCHAR) || ' of ' ||
       CAST(COUNT(*) FILTER (WHERE home_score + away_score <> total_line) AS VARCHAR),
       ROUND(100.0 * COUNT(*) FILTER (WHERE home_score + away_score > total_line)
             / COUNT(*) FILTER (WHERE home_score + away_score <> total_line), 1)
FROM g;
