# Case study: building and testing an NFL prediction model

**Live site:** https://khizralikradiya.github.io/nfl-recap/ · **Code:** this repo
**Built by:** Khizrali Kradiya · Python, SQL (DuckDB), GitHub Actions, Gemini API

## The problem

I wanted a weekly NFL site that does three things well: recaps each week with real stats, picks every game, and earns trust. Most pick sites show a hot streak and hide the rest, so this one had to be checkable by anyone. Every pick is saved before kickoff and never edited, every number traces back to public data, and the model is tested on seasons it never saw.

## How it works

1. **Pull data every night.** Scores, player stats, play-by-play, injury reports and rosters come from nflverse, a free public NFL dataset.
2. **Query it.** 20+ SQL queries in DuckDB build standings, leaders, upsets and player tables.
3. **Rate teams and pick games.** Each team gets a rating built half from point margins and half from EPA (how well it played, snap by snap), adjusted for schedule and home field. A team starting a backup QB loses points.
4. **Capture the Vegas line.** DraftKings' line (FanDuel as backup) is saved 10 to 25 minutes before kickoff and frozen once the game starts.
5. **Lock picks.** Picks are saved about a day before kickoff and never changed. Earlier weeks are backtested by re-running the model with only the games before each week, and the site shows them separately.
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
| Rest days, non-QB injuries, last season's ratings as a starting point, capping blowouts | Margins got more accurate but fewer winners were picked | No |
| Success rate instead of EPA | Fewer winners (62.2%) | No |

## Finding: the model was overconfident early in the season

I turned each predicted margin into a win chance and checked whether "70%" picks really win about 70% of the time, across **2,698 games**. They mostly did, except early in the season: in Weeks 3 to 5, games the model called by 15+ points won only about 55% of the time, because the ratings rest on just a few games. I fixed this by trusting margins less early on and fully by Week 13. Now every confidence range lands within a few points of its actual win rate, and the site charts this live.

## What the model can't do

It doesn't beat the spread. Against the closing line it's right about **49%** of the time, below the roughly 52.4% needed to profit after the sportsbook's cut. That's normal, because sportsbooks set spreads to split the betting. The site says this openly next to every spread pick.

## Data problems I caught

- **A wrong line at the source.** A reader pointed out that the site's line for Chiefs at Rams was flipped. nflverse had it wrong, so I added sportsbook lines captured right before kickoff, a correction file, and a check that logs any disagreement between sources.
- **AI recap errors.** Early recaps sometimes stated numbers that didn't match the data. The fact-checker now ties each number to the player or team it describes, and the AI gets two tries to fix a mistake before the recap is held back.
- **Unreliable scheduling.** GitHub's built-in timer ran hours late, which would have missed pregame lines. A free external scheduler now triggers the runs on time.

## How I used AI

AI wrote much of the code and the weekly recaps. I directed the work, decided what to test, ran every test, and built the checks that verify the output, because AI-generated code and text both need to be verified, not trusted.

## What I'd do next

- Rate each quarterback individually instead of a flat backup penalty (being tested now)
- Track whether Vegas lines move toward the model's picks between open and close
