# AI NFL Recap

**Live site:** https://khizralikradiya.github.io/nfl-recap/
**Case study:** [How I built and tested the model](CASE_STUDY.md)

An automated NFL site that recaps every week, picks every game before kickoff, and checks its own numbers. It rebuilds itself every night for free.

## What it does
- **Weekly recaps:** scores, upsets, top players and an AI-written summary, fact-checked against the data
- **Game picks:** a rating model (point margins + EPA, adjusted for schedule, home field and backup QBs) with a win chance for every pick. Picks are locked before kickoff and never edited.
- **Vegas lines:** DraftKings' line captured 10 to 25 minutes before kickoff, frozen once the game starts
- **Model tab:** record vs. Vegas, calibration chart, playoff and Super Bowl odds (10,000 simulations), award races and player prop projections
- **Self-audit:** about 2,250 checks rebuild every record, standing, line and lock time from the raw data. If one fails, the site doesn't update.

## Results
Tuned on 2015-2024 and tested on 2025-2026 (seasons it never saw): **65.2%** of winners picked, about the same as the Vegas favorites (65.4%). Against the spread it's about 49%, below break-even, and the site says so. Details in the [case study](CASE_STUDY.md).

## How it works
nflverse data → DuckDB (SQL) → rating model + simulations → Gemini API recap → fact-check + audit → GitHub Pages

Runs on GitHub Actions every night, plus pregame line pulls triggered by a free external scheduler.

## Tools
Python · SQL (DuckDB) · Gemini API · GitHub Actions · GitHub Pages · Chart.js · The Odds API (free tier)

## Key files
| File | What it does |
|---|---|
| `get_data.py`, `get_epa.py` | Download games, player stats, injuries, rosters and team EPA |
| `predict.py` | Team ratings, picks, locking picks before kickoff |
| `calibration.py` | Win chances and the calibration chart |
| `playoffs.py`, `awards.py` | Playoff and Super Bowl simulations, award races |
| `line_fix.py`, `odds.py` | Sportsbook lines captured before kickoff |
| `fact_check.py`, `audit.py` | Recap fact-check and the nightly audit |
| `model_lab*.py` | The tests behind every model setting |
| `build_page.py` | Builds the site |

## How I used AI
AI wrote much of the code and the recaps. I directed the work, chose what to test, ran every test, and built the checks that verify the output.

## Run it locally

    python3 -m pip install -r requirements.txt
    export GEMINI_API_KEY="your-key"     # never put keys in the code
    python3 get_data.py
    python3 build_page.py

Built by Khizrali Kradiya
