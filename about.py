"""The "How it works" page: where every number comes from and how it's checked."""

def about_html(n_checks=None):
    steps = [
        ("Pull the data", "Every night, NFL scores and player stats come from nflverse, a free public NFL dataset. NBA data comes from ESPN, and on game days the injury report is pulled every 30 minutes."),
        ("Clean and query it", "20+ SQL queries (DuckDB) build the standings, leaders, upsets and player tables."),
        ("Pick every game", "A rating model predicts each game's margin, adjusting for backup QBs. Picks are saved about 75 minutes before kickoff and never edited."),
        ("Capture the Vegas line", "DraftKings' line is saved 10 to 25 minutes before kickoff and frozen once the game starts."),
        ("Grade and write it up", "Results are graded against the closing line, and AI writes the weekly recap from the data."),
        ("Check everything", "A nightly audit recomputes the numbers from the raw data. If anything is off, the site doesn't update."),
    ]
    flow = "".join(f'<li><b>{t}</b><span>{d}</span></li>' for t, d in steps)

    def sec(title, items):
        return f'<h3>{title}</h3><ul class="defs">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>"

    data = sec("Where the numbers come from", [
        "<b>Scores and player stats:</b> nflverse, refreshed every night.",
        "<b>Game lines (spread and moneyline):</b> DraftKings, with FanDuel as a backup, through The Odds API. "
        "From Week 14 on, the line is saved 10 to 25 minutes before kickoff and locked once the game starts. "
        "Each game card shows which book and what time.",
        "<b>Weeks 1 to 13:</b> closing lines from nflverse. One was wrong at the source (Chiefs at Rams, Week 13) "
        "and was corrected to KC -1.5.",
        "<b>Player prop lines:</b> the average of DraftKings and FanDuel.",
    ])
    model = sec("How the model works", [
        "<b>Team ratings:</b> half from each team's point margins and half from its EPA margins (how well it actually "
        "played, snap by snap), both adjusted for strength of schedule and home field. EPA leaves out garbage time: "
        "plays where a team's win chance was under 15% or over 85%.",
        "<b>Other injuries:</b> each non-QB starter listed Out (or Doubtful, counted 75%) moves the line by up to "
        "1.5 points on offense or 1 on defense, scaled by his usual share of snaps. Tested on unseen seasons: same "
        "winners, more accurate win chances.",
        "<b>Quarterbacks:</b> a team starting a backup QB loses 4 points. For upcoming games, that comes from nflverse's "
        "expected starter and the injury report (usual starter listed Out or Doubtful), checked again about 75 minutes "
        "before kickoff.",
        "<b>Predicted margin:</b> home rating minus away rating, plus home field and the QB and injury adjustments, "
        "then blended 50/50 with an Elo rating (a second rating that moves after every game, more for bigger wins). "
        "Over 12 seasons the blend picked 14 more winners and missed by less in every season.",
        "<b>No peeking:</b> a pick for Week N only uses games from before Week N. The model starts in Week 3, once there's enough data.",
        "<b>Locked vs. backtested:</b> each pick is saved about 75 minutes before kickoff (the day of the game "
        "through Week 16) and never edited. Live picks started in Week 13. Earlier weeks are backtested by re-running the same model with "
        "only the games before each week. They're shown separately.",
        "<b>Tested on 12 seasons:</b> every setting was chosen on 2015 to 2024, then checked on 2025 and 2026 games "
        "it never saw. On those, the model picked 65.2% of winners, about the same as the Vegas favorites (65.4%). "
        "Ideas that didn't beat that on unseen games (recent-game weighting, rest days, success rate, wind and cold) "
        "were left out. Starting each season from the sportsbooks' preseason win totals helped in 9 of 12 seasons "
        "but cost picks in 2025 and 2026, so it starts with the 2027 season.",
        "<b>Playoffs:</b> the same model picks every round. Run on the 2015 to 2025 playoffs it went 87-46 (65%); "
        "Vegas favorites went 84-49 (63%). Most of those seasons were also used to tune it.",
        "<b>Win chances:</b> each pick's predicted margin is turned into a win chance. Early in the season the "
        "margin is trusted less, since the ratings rest on only a few games. The settings were fit on 2015 to 2024, "
        "and the Model tab charts how often picks at each confidence level actually won.",
        "<b>Player projections:</b> each player's season average, adjusted for the opponent's defense, then corrected "
        "for how much projections ran high in earlier weeks so Overs and Unders stay balanced.",
    ])
    terms = sec("What the labels mean", [
        "<b>Upset:</b> the underdog won outright.",
        "<b>Covered:</b> the team that beat the spread. <b>Push:</b> the final margin landed exactly on the spread.",
        "<b>Model against the spread:</b> when the model's line differs from Vegas by at least half a point, it takes "
        "that side. Games where they agree aren't counted.",
        "<b>Vegas favorites:</b> how often the favorite won, over the same weeks the model picks (Week 3 on).",
        "<b>Close:</b> decided by 3 points or fewer. <b>Blowout:</b> 21 or more.",
        "<b>Playoff odds:</b> 10,000 simulations of the remaining games using the same blended ratings as the picks. Ties are broken by "
        "point differential, not the full NFL tiebreaker rules, so treat these as close estimates.",
        "<b>Super Bowl odds:</b> in each of those simulations, the playoff bracket is played out game by game. "
        "The projected Super Bowl is the team most likely to win each conference.",
        "<b>Award races:</b> simple formulas, not predictions of the voters. MVP: QB EPA per game plus team win %. "
        "Offensive Player of the Year: yards from scrimmage plus 20 per touchdown (non-QBs). Defensive Player of the "
        "Year and Defensive Rookie: 2 per sack, 3 per interception, 2 per forced fumble, 1 per tackle for loss, "
        "0.5 per QB hit or pass defended, 6 per defensive touchdown. Offensive Rookie: PPR fantasy points. "
        "Coach of the Year: biggest jump in win % from last season.",
    ])
    checks = sec("How it's checked", [
        f"<b>Nightly audit:</b> {'about ' + format(n_checks, ',') + ' checks' if n_checks else 'hundreds of checks'} rebuild "
        "scores, records, standings, lines and lock times from the raw data and compare them with this page. If one fails, "
        "the update stops.",
        "<b>AI recap fact-check:</b> every number, player and \"biggest\" claim in a recap is matched to the data. "
        "The AI gets two tries to fix any mistake. If it still fails, the recap isn't published.",
        "<b>Model versions:</b> every pick is tied to the model version that made it, and the Model tabs show each version's record.",
        "<b>Code tests:</b> automatic tests check that picks never use later results and never lock after a game starts.",
        "<b>Line check:</b> sportsbook lines are compared with nflverse, and any disagreement is logged.",
    ])
    nba = (sec("NBA: how it works", [
        "<b>Data:</b> scores, schedules, box scores, betting lines and the injury report come from ESPN's free public "
        "data, refreshed every night and every 30 minutes on game days.",
        "<b>Team ratings:</b> an Elo rating for every team that moves after each game, more for bigger wins (with a "
        "damper so a favorite running up the score doesn't count too much). Ratings carry over between seasons but "
        "are pulled partway back to average, because rosters change.",
        "<b>Second opinion:</b> the Elo margin is blended 25% with a rating built from opponent-adjusted point "
        "margins, which made unseen-season picks and win chances slightly better.",
        "<b>Predicted margin:</b> rating gap plus home court (about 2 points) and a back-to-back penalty (about 2 "
        "points for a team that played the night before), plus the injury adjustment.",
        "<b>Season start:</b> each team's first rating of a season is pulled 20% toward what its current roster is "
        "worth (player values, so offseason trades and signings count right away).",
        "<b>Injuries:</b> each player gets a value from his last 20 box scores (points, shooting efficiency, rebounds, "
        "assists, steals, blocks and turnovers, minus what a bench replacement would produce in those minutes). "
        "Before each game, the team's expected value tonight is compared with its average over its last 10 games, so "
        "only new absences move the line; a player who's been out for a month is already in the rating. Out counts "
        "as not playing, Doubtful as a 25% chance to play, Questionable 50%, Day-To-Day 60%, Probable 90%. If ESPN's note about tonight's game disagrees with its label, "
        "the note is used.",
        "<b>When picks lock:</b> every 30 minutes on game days the injury report is pulled again, and each game's "
        "pick locks 45 to 75 minutes before tip-off. Picks are never edited, and a game that tips off before its "
        "pick locks isn't counted.",
        "<b>Vegas line:</b> ESPN's line when the pick locks (or the latest one before tip-off if it wasn't posted yet). "
        "The model never looks at it.",
        "<b>Tested on 13 seasons:</b> settings were tuned on 2016 to 2024 and checked on 3,000 games from 2024-25 "
        "through this season that the model never saw: 67.4% of winners picked (always picking the home team: 54.6%). "
        "The injury adjustment and the roster-based season start were kept because they made the win chances more "
        "accurate on those games. Ideas that didn't help were left out: extra penalties for 3 games in 4 nights and "
        "long road trips, an altitude edge for Denver and Utah, extra weight for stars' absences, adding players' "
        "plus-minus to their values, a team rating built only from players' box scores, and a separate playoff mode.",
        "<b>Playoff odds:</b> 5,000 simulations of the rest of the season, the play-in and every round. Teams get "
        "better or worse as a season goes on, so each simulation lets every rating drift by about as much as real "
        "ratings have moved after mid-December since 2016. Ties use a coin flip, not the NBA's full tiebreakers.",
        "<b>AI recap:</b> Gemini writes a recap of the latest night from the box scores. Code checks that every "
        "number appears in the data and every player named actually played; if not, the AI rewrites it (up to 3 "
        "tries) or it isn't published.",
        "<b>Checked nightly:</b> the audit fails the update if a pick was ever locked after tip-off, picks a team "
        "that isn't playing, or the playoff and title odds don't add up.",
    ]))
    return (f'<div class="card about"><h2 class="sec">How it works</h2>'
            f'<p class="sub">Everything on this site is rebuilt automatically every night. Here\'s the pipeline, '
            f'where each number comes from, and how it gets checked.</p>'
            f'<ol class="flow">{flow}</ol></div>'
            f'<div class="card about">{data}{model}{terms}{checks}{nba}'
            f'<p class="sub"><a href="https://github.com/khizralikradiya/nfl-recap/blob/main/CASE_STUDY.md">Read the case study</a>: how the model was built and tested, what didn\'t work, and what it can\'t do.</p>'
            f'<p class="sub">Built with Python, SQL (DuckDB), the Gemini API and GitHub Actions. '
            f'<a href="https://github.com/khizralikradiya/nfl-recap">See the code on GitHub</a>.</p></div>')
