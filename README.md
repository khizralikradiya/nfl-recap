# AI NFL Recap

**Live site:** https://khizralikradiya.github.io/nfl-recap/

An automated NFL analytics site that turns raw game data into weekly recaps. SQL produces the stats, an AI model writes the summary, and every AI-written number is checked against the source data.

## What it does
- Pulls 2026 NFL game and player data from **nflverse**
- Runs **13 SQL queries** in DuckDB: scores, blowouts, upsets vs. the betting line, top passers, rushers and receivers, fantasy leaders, breakout players, standings and season leaders
- Sends only the query results to the **Gemini API** to write a fan-friendly recap
- Builds a webpage with a **week-by-week dropdown** and a **full-season view**, hosted on GitHub Pages

## How it works
nflverse data → DuckDB (SQL) → query results → Gemini API → HTML page → GitHub Pages

## Tools
Python · SQL (DuckDB) · Gemini API · HTML/CSS · Git & GitHub Pages

## SQL techniques used
CTEs · window functions (LAG with PARTITION BY) · CASE WHEN · UNION ALL · GROUP BY aggregations · ARG_MAX · subqueries

## Keeping the AI accurate
- The model only gets my query results and is told to use **only** those stats
- I verified every recap against the SQL output: scores, yards, fantasy points and spreads
- AI was also used as a coding assistant. I reviewed, ran and tested every query and script.

## Data issues I found and fixed
- **Standings didn't add up for NYG:** traced it to a tie the query wasn't counting, then added ties and NFL win percentage (a tie counts as half a win)
- **Defensive players appearing as "breakout" players:** grouped by player ID instead of name, and filtered to offensive positions
- **Unclear betting lines:** converted the raw spread_line (positive = home favored) into readable lines like "DAL -8.5"
- **Traded players showing the wrong team:** used ARG_MAX(team, week) to show each player's most recent team

## Engineering notes
- Added retries for busy-server (503) errors
- Hit the free tier's daily request limit during the backfill, diagnosed it from the API error, and designed regular updates to use only 1–2 requests per week
- The API key is stored in an environment variable, never in the code

## Run it locally

    python3 -m pip install nflreadpy duckdb polars google-genai markdown
    export GEMINI_API_KEY="your-key"
    python3 get_data.py
    python3 make_recap.py 12
    python3 build_page.py

Built by Khizrali Kradiya
