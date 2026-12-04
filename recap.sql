SELECT week, home_team, home_score, away_team, away_score
FROM games
WHERE week = (
    SELECT MAX(week)
    FROM games
    WHERE home_score IS NOT NULL
);
