# Case study: building and testing NFL and NBA prediction models

**Live site:** https://khizralikradiya.github.io/nfl-recap/ · **Code:** this repo
**Built by:** Khizrali Kradiya · Python, SQL (DuckDB), GitHub Actions, Gemini API

## The problem

I wanted a weekly NFL site that does three things well: recaps each week with real stats, picks every game, and earns trust. Most pick sites show a hot streak and hide the rest, so this one had to be checkable by anyone. Every pick is saved before kickoff and never edited, every number traces back to public data, and the model is tested on seasons it never saw.

## How it works

1. **Pull data every night.** Scores, player stats, play-by-play, injury reports and rosters come from nflverse, a free public NFL dataset.
2. **Query it.** 20+ SQL queries in DuckDB build standings, leaders, upsets and player tables.
3. **Rate teams and pick games.** Each team gets a rating built half from point margins and half from EPA (how well it played, snap by snap), adjusted for schedule and home field. A team starting a backup QB loses points.
4. **Capture the Vegas line.** DraftKings' line (FanDuel as backup) is saved 10 to 25 minutes before kickoff and frozen once the game starts.
5. **Lock picks.** Picks are saved about 75 minutes before kickoff, after a last check of quarterback news, and never changed. (Through Week 16 of 2026 they were saved about a day before.) Earlier weeks are backtested by re-running the model with only the games before each week, and the site shows them separately.
6. **Write and check.** AI writes the weekly recap from the query results. A fact-checker matches every number and claim to the data and blocks anything it can't verify.
7. **Audit everything.** About 2,250 automated checks rebuild records, standings, lines and lock times from the raw data. If one fails, the site doesn't update.

It runs for free: GitHub Actions and GitHub Pages for hosting, a free odds API tier for lines, and a free scheduler to trigger the pregame line pulls on time.

## How I tested the model

I tuned every setting on **2015 to 2024** and judged it only on **2025 and 2026**, seasons it never saw. Anything that didn't hold up on those unseen games was left out.

**Result:** on 2025 and 2026, the model picked **65.2%** of winners, about the same as the Vegas favorites (**65.4%**).

| Idea tested | What happened on unseen seasons | Kept? |
|---|---|---|
| EPA blended with point margins | Matched Vegas at picking winners | Yes |
| Backup-QB adjustment | Tuning kept it at 4 to 6 points every time | Yes |
| Leaving out garbage time (win chance under 15% or over 85%) | Same winners, smaller average miss | Yes |
| Weighting recent games more | No gain | No |
| Rest days, last season's ratings as a starting point, capping blowouts | Margins got more accurate but fewer winners were picked | No |
| Non-QB injuries, valued by each player's snap share | Same winners (65.2%), more accurate win chances (Brier 0.2261 → 0.2245) | Yes |
| Wind and cold weather | Fewer winners on unseen seasons (65.2% → 64.5%) | No |
| Blending 50/50 with an Elo rating | 14 more winners over 12 seasons, smaller average miss in all 12 (test: 10.79 → 10.21 points), better win chances | Yes |
| Opponent-adjusted rating for each QB | 2 more test-season winners but a worse average miss on training seasons | No |
| Starting each season from preseason Vegas win totals | More winners in 9 of 12 seasons (+63 picks overall) and better win chances in 11 of 12, but fewer winners in 2025 and 2026 | From 2027 |
| Bigger backup-QB and injury adjustments (the Elo blend had cut them in half) | More winners on training seasons (1,477 → 1,485 of 2,299), one fewer on unseen seasons, bigger average miss | No |
| Counting "Questionable" players at part weight | No gain | No |
| Waiting for the inactives list, non-QBs | 13 fewer winners over 12 seasons | No |
| Waiting for the inactives list, QBs only | Rare (42 games in 12 seasons): 28 right instead of 26 | Yes |
| Success rate instead of EPA | Fewer winners (62.2%) | No |

## The playoffs

The same model picks every playoff round. Run on the 2015 to 2025 playoffs, using only earlier games each time, it went **87-46 (65.4%)**; Vegas favorites went 84-49 (63.2%). Most of those seasons were also used to tune the settings, and 133 games is a small sample, so I read this as "keeps up with Vegas," not "beats it."

## Finding: the model was overconfident early in the season

I turned each predicted margin into a win chance and checked whether "70%" picks really win about 70% of the time, across **2,698 games**. They mostly did, except early in the season: in Weeks 3 to 5, games the model called by 15+ points won only about 55% of the time, because the ratings rest on just a few games. I fixed this by trusting margins less early on and fully by Week 13. Now every confidence range lands within a few points of its actual win rate, and the site charts this live.

## Keeping score honestly

- **Same games.** The site compares my locked picks with Vegas on exactly the same games, with each side's record, average miss and win-chance error, and says how likely the gap is to be luck.
- **Versions.** The model changed several times in December 2026, so every pick is tied to the version that made it (`versions.py`), and the site shows each version's record.
- **The test seasons are getting worn out.** I've now checked dozens of ideas against 2025 and 2026, so some could pass by luck. From here, settings are frozen until a season ends, and picks locked before the game are the real test.
- **Automatic tests.** `tests/` checks that picks never use later results, never lock early or after kickoff, and that settings can't change without a new version number.

## What the model can't do

It doesn't know anything Vegas doesn't. I tested mixing my line with the closing line, and tuning gave Vegas all of the weight, so I left the mix out.

It doesn't beat the spread. Against the closing line it's right about **49%** of the time, below the roughly 52.4% needed to profit after the sportsbook's cut. That's normal, because sportsbooks set spreads to split the betting. The site says this openly next to every spread pick.

## Data problems I caught

- **A wrong line at the source.** A reader pointed out that the site's line for Chiefs at Rams was flipped. nflverse had it wrong, so I added sportsbook lines captured right before kickoff, a correction file, and a check that logs any disagreement between sources.
- **AI recap errors.** Early recaps sometimes stated numbers that didn't match the data. The fact-checker now ties each number to the player or team it describes, and the AI gets two tries to fix a mistake before the recap is held back.
- **Unreliable scheduling.** GitHub's built-in timer ran hours late, which would have missed pregame lines. A free external scheduler now triggers the runs on time.

## How I used AI

AI wrote much of the code and the weekly recaps. I directed the work, decided what to test, ran every test, and built the checks that verify the output, because AI-generated code and text both need to be verified, not trusted.

## Adding the NBA

The NBA is a different problem. Teams play almost every night, a single star can swing a game by several points, and injury news often breaks an hour before tip-off. So the NBA side needed three things the NFL side didn't.

**1. Ratings that update every game.** Each team has an Elo rating that moves after every game, more for bigger wins, with home court and a back-to-back penalty. I tuned it on 2016 to 2024 and checked it on 3,000 games from 2024-25 through this season that it never saw: **67.4%** of winners picked (always picking the home team gets 54.6%), and picks it gives a 70-80% chance won 75.6% of the time.

**2. A way to value players.** I downloaded about 16,000 box scores (400,000 player-games) and gave every player a value from his recent production minus what a bench replacement would produce. The key design choice: compare tonight's expected lineup with the team's last 10 games, not with full strength. A player who's been out for a month is already in the team's rating, so only new absences should move the line.

| Idea tested (unseen games) | Result | Kept? |
|---|---|---|
| Elo ratings with home court and back-to-backs | 67.3% winners | Yes |
| Adjust for who's missing (from box scores) | Win chances more accurate (Brier 0.2112 → 0.2088), average miss 11.30 → 11.18 points | Yes |
| Re-grade results using the injury-adjusted line | Worse on training seasons | No |
| Start each season from the roster's value (player values after trades and signings) | First 20 games of a season: 66.7% → 67.8% of winners, better win chances | Yes |
| 3 games in 4 nights, long road trips, Denver/Utah altitude | No gain on unseen seasons | No |
| Extra weight when a star is out | Slightly worse on unseen seasons | No |
| Blend 25% with a second rating from opponent-adjusted point margins | Unseen seasons: 67.5% → 67.9% of winners, better win chances | Yes |
| Add each player's plus-minus to his value | Tuning chose zero weight: no gain | No |
| Team rating built only from players' box-score values | 61% of winners alone; made the blend worse (box scores barely see defense) | No |
| Smaller home-court edge (1.0 to 1.8 points, or one that follows the league average) | Win chances about the same, fewer winners on unseen seasons (67.7% → 67.5% at best) | No |
| Add points when a player returns from missed games | Fewer winners on training and unseen seasons (unseen games with a return: 68.2% → 67.7%). Half credit for the biggest stars looked better, but on only 86 unseen games | No |
| Playoff mode (bigger rating gaps, bigger star impact) | Better on training playoffs, worse on the 169 unseen playoff games | No |

**3. Picks that wait for injury news.** A job runs every 30 minutes on game days, pulls ESPN's injury report, and locks each pick 45 to 75 minutes before tip-off.

### A bug I caught

On the first run, a manual update locked a night's picks at 7:12 PM, after two games had already tipped off. Nothing was wrong with the picks themselves, but counting them would have made the record dishonest. I removed the two that had started (I checked each game's tip-off time), made the code refuse to lock any game that has started, and added an audit check that fails the update if a pick is ever locked after tip-off.

### A bias I caught

With no injury news, the live model first assumed every rotation player would play. Real teams rarely have everyone (rest days, minor knocks), so every team looked stronger than its recent baseline. Giving each player his recent play rate by default fixed it: with no news, the adjustment is exactly zero, and only the injury report moves the line.

### A mismatch I caught

ESPN's injury label can lag its own note. On one day, players marked "Out" had notes saying they were probable that night, and the model was counting them as fully out. Now, when the note is about today's game, the status comes from the note, and ESPN's original label is saved next to it.

### What the NBA side can't do yet

ESPN doesn't keep historical betting lines, so there's no backtest against the spread. The record against Vegas starts with the first locked picks and builds up from there.

## What I'd do next

- **A judgment call on win totals:** across 12 seasons, starting from preseason win totals clearly helped, but it lost picks in the two most recent seasons. Rather than switch the model mid-season, it turns on for 2027, and the case study reports both sides.
- **NFL:** I tested rating each quarterback individually instead of a flat backup penalty. It didn't beat the simpler version on unseen games (one extra correct pick in about 400), so I kept the flat penalty.
- **NBA:** grade picks against the spread as the season goes, and test whether star players' value should depend on the opponent
- Track whether Vegas lines move toward the model's picks between open and close
