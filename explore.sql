SELECT column_name
FROM (DESCRIBE stats)
WHERE column_name LIKE '%team%'
   OR column_name LIKE '%yards%'
   OR column_name LIKE '%tds%';
