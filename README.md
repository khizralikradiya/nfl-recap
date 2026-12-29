# AI Sports Recap (NFL + NBA)

**Live site:** https://khizralikradiya.github.io/nfl-recap/
**Case study:** [How I built and tested the model](CASE_STUDY.md)

![Tests](https://github.com/khizralikradiya/nfl-recap/actions/workflows/tests.yml/badge.svg)

An automated NFL and NBA site that recaps the games, picks every game before it starts, and checks its own numbers. It rebuilds itself every night (and every 30 minutes on NBA game days) for free.

## What it does
- **Weekly recaps:** scores, upsets, top players and an AI-written summary, fact-checked against the data
- **Game picks:** a rating model (point margins + EPA blended with an Elo rating, adjusted for schedule, home field, backup QBs and injuries) with a win chance for every pick, playoffs included. Picks lock about 75 minutes before kickoff, after a last QB check, and are never edited.
- **Vegas lines:** DraftKings' line captured 10 to 25 minutes before kickoff, frozen once the game starts
- **Scorecard:** my locked picks against Vegas on exactly the same games, with average miss, win-chance error, how likely the gap is to be luck, and the record of each model version
- **Model tab:** calibration chart, playoff and Super Bowl odds (10,000 simulations), award races and player prop projections
- **Self-audit:** about 3,700 checks rebuild every record, standing, line and lock time from the raw data. If one fails, the site doesn't update.
- **Automatic tests:** run on every push and inside the audit. They check that picks never use later results, never lock too early or after a game starts, and that settings can't change without a new model version.

## NBA tab
- **Game picks:** Elo team ratings blended with a margin rating, plus home court, back-to-backs and **injuries**. Each player gets a value from his box scores, and the live injury report adjusts the line when a player who usually plays is out. When ESPN's label is out of date, the status comes from its note instead.
- **Picks lock 45-75 minutes before tip-off**, after most injury news, and are never edited. A job runs every 30 minutes on game days.
- **AI recap** of the latest night, written by Gemini from box scores and fact-checked by code (every number must be in the data and every player named must have played)
- **Power ratings** and **playoff, play-in and title odds** from 5,000 simulations
- **Tested on 13 seasons:** tuned on 2016-2024, checked on 3,000+ games it wasn't tuned on: **about 67%** of winners (always picking the home team: 54.6%)

## Results
| Seasons it wasn't tuned on | Winners picked | For comparison |
|---|---|---|
| NFL, 2025 and 2026 | **about 65%** | Vegas favorites: about 66% |
| NBA, 2024-25 onward | **about 67%** | Always picking the home team: about 55% |

Against the spread the NFL model is about 49%, below break-even, and the site says so. I tested 20+ ideas across 25 seasons and left out most of them, including some that only looked good on the seasons they were tuned on. The [case study](CASE_STUDY.md) lists every one. The real test is the locked picks, and the live record is on the site's Model tabs.

## How it works
NFL: nflverse data → DuckDB (SQL) → rating model + simulations → Gemini API recap → fact-check + audit → GitHub Pages

NBA: ESPN data (scores, box scores, injury report) → Elo + player-value injury model → simulations → Gemini API recap → fact-check + audit → GitHub Pages

Runs on GitHub Actions every night, plus pregame jobs (NFL lines, NBA injuries and pick locks) triggered by a free external scheduler.

## Tools
Python · SQL (DuckDB) · Gemini API · GitHub Actions · GitHub Pages · Chart.js · The Odds API (free tier) · ESPN public data

## Key files
| File | What it does |
|---|---|
| `get_data.py`, `get_epa.py` | Download games, player stats, injuries, rosters and team EPA |
| `predict.py` | Team ratings, picks, locking picks before kickoff |
| `nfl_elo.py`, `nfl_injuries.py` | Elo rating and non-QB injury adjustments |
| `nfl_pregame.py` | Last QB check before NFL picks lock |
| `scorecard.py`, `versions.py` | Locked picks vs. Vegas, and which model version made each pick |
| `calibration.py` | Win chances and the calibration chart |
| `playoffs.py`, `awards.py` | Playoff and Super Bowl simulations, award races |
| `line_fix.py`, `odds.py` | Sportsbook lines captured before kickoff |
| `fact_check.py`, `audit.py` | Recap fact-check and the nightly audit |
| `tests/` | Automatic tests, run on every push |
| `model_lab*.py`, `nfl_*_lab.py` | The tests behind every model setting |
| `nba/get_nba.py`, `nba/get_box.py`, `nba/get_injuries.py` | NBA schedule and scores, box scores, injury report |
| `nba/nba_model.py`, `nba/nba_players.py` | NBA Elo ratings and the injury (player value) adjustment |
| `nba/nba_playoffs.py`, `nba/nba_recap.py`, `nba/nba_view.py` | NBA playoff odds, AI recap, the NBA tab and pick locks |
| `nba/nba_lab*.py` | The tests behind every NBA setting |
| `build_page.py` | Builds the site |

## How I used AI
AI wrote much of the code and the recaps. I directed the work, chose what to test, ran every test, and built the checks that verify the output.

## Run it locally

    python3 -m pip install -r requirements.txt
    export GEMINI_API_KEY="your-key"     # never put keys in the code
    python3 get_data.py
    python3 build_page.py
    python3 -m unittest discover -s tests   # run the tests

Built by Khizrali Kradiya
