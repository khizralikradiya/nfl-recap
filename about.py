"""The "How it works" page: where every number comes from and how it's checked."""

def about_html(n_checks=None):
    steps = [
        ("Pull the data", "Every night, scores and player stats come from nflverse, a free public NFL dataset."),
        ("Clean and query it", "20+ SQL queries (DuckDB) build the standings, leaders, upsets and player tables."),
        ("Pick every game", "A rating model predicts each game's margin, adjusting for backup QBs. Picks are saved before kickoff and never edited."),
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
        "<b>Quarterbacks:</b> a team starting a backup QB loses 4 points. For upcoming games, that comes from nflverse's "
        "expected starter and the injury report (usual starter listed Out or Doubtful).",
        "<b>Predicted margin:</b> home rating minus away rating, plus home field and the QB adjustment.",
        "<b>No peeking:</b> a pick for Week N only uses games from before Week N. The model starts in Week 3, once there's enough data.",
        "<b>Locked vs. backtested:</b> each pick is saved the day of the game, after the week's injury reports, and "
        "never edited. Live picks started in Week 13. Earlier weeks are backtested by re-running the same model with "
        "only the games before each week. They're shown separately.",
        "<b>Tested on 12 seasons:</b> every setting was chosen on 2015 to 2024, then checked on 2025 and 2026 games "
        "it never saw. On those, the model picked 65.2% of winners, about the same as the Vegas favorites (65.4%). "
        "Ideas that didn't beat that on unseen games (recent-game weighting, rest days, non-QB injuries, success rate) "
        "were left out.",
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
        "<b>Playoff odds:</b> 10,000 simulations of the remaining games using the model's ratings. Ties are broken by "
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
        "<b>Line check:</b> sportsbook lines are compared with nflverse, and any disagreement is logged.",
    ])
    return (f'<div class="card about"><h2 class="sec">How it works</h2>'
            f'<p class="sub">Everything on this site is rebuilt automatically every night. Here\'s the pipeline, '
            f'where each number comes from, and how it gets checked.</p>'
            f'<ol class="flow">{flow}</ol></div>'
            f'<div class="card about">{data}{model}{terms}{checks}'
            f'<p class="sub"><a href="https://github.com/khizralikradiya/nfl-recap/blob/main/CASE_STUDY.md">Read the case study</a>: how the model was built and tested, what didn\'t work, and what it can\'t do.</p>'
            f'<p class="sub">Built with Python, SQL (DuckDB), the Gemini API and GitHub Actions. '
            f'<a href="https://github.com/khizralikradiya/nfl-recap">See the code on GitHub</a>.</p></div>')
