import duckdb, markdown, re, os, datetime, html, json
import predict as P
import playoffs as PO
import props as PR
import odds as OD
import props_view as PV
import views as V
SHOTS = PV.headshots()

WEEKLY = [("Scores","recap"),("Biggest Margins","margins"),("Upsets","upsets"),("Vs. Vegas","vegas_week"),
          ("Top Passers","passers"),("Top Rushers","rushers"),("Top Receivers","receivers"),("Target Share Leaders","usage_week"),
          ("Fantasy MVPs","fantasy"),("Breakout Players","breakouts")]
SEASON = [("Power Rankings","power"),("Team Efficiency (EPA)","season_epa"),("Strength of Schedule","sos"),("Standings","standings"),("Against the Spread","ats"),("Favorites & Totals","vegas_summary"),("Passing Leaders","season_passing"),
          ("Rushing Leaders","season_rushing"),("Receiving Leaders","season_receiving"),("Usage Leaders (WOPR)","season_usage"),("QB Efficiency","season_qb"),
          ("Fantasy Leaders","season_fantasy")]
PLAYER_TABS = [("Passing","passers"),("Rushing","rushers"),("Receiving","receivers"),
               ("Target Share","usage_week"),("Fantasy","fantasy"),("Breakouts","breakouts")]
TEAM_COLS = {"Team", "Winner", "Underdog Winner", "Matchup", "Covered", "Model Pick"}
GAMES = P.load_games()
LOCKED_WEEK = P.lock_picks(GAMES)   # save next week's picks before kickoff
PSTATS = PR.load_stats()
PROP_WEEK = PR.lock_props(PSTATS, GAMES)   # save next week's player projections before kickoff
if PROP_WEEK:
    try:
        OD.fetch_lines(GAMES, PROP_WEEK)     # sportsbook prop lines (needs ODDS_API_KEY)
    except Exception as e:
        print("odds: could not fetch prop lines:", e)

def md(t): return markdown.markdown(re.sub(r"([^\n])\n(\* )", r"\1\n\n\2", t))
HAS_EPA = os.path.exists("team_epa.csv")
def connect(wk=None):
    con = duckdb.connect(); w = f"WHERE week <= {wk}" if wk else ""
    con.execute(f"CREATE VIEW games AS SELECT * FROM 'games.csv' {w}")
    con.execute(f"CREATE VIEW stats AS SELECT * FROM 'player_stats.csv' {w}")
    if HAS_EPA:
        con.execute(f"CREATE VIEW epa AS SELECT * FROM 'team_epa.csv' {w}")
    return con
try:
    logos = dict(duckdb.sql("SELECT team_abbr, team_logo_espn FROM 'teams.csv'").fetchall())
except Exception:
    logos = {}
def cell(c, v):
    v = "—" if v is None else v
    return team_cell(v) if c in TEAM_COLS else html.escape(str(v))
def logo(t): return f'<img class="logo" src="{logos[t]}" alt="">' if t in logos else ""
def team_cell(v):
    s = str(v)
    if " @ " in s:
        a, h = s.split(" @ "); return f"{logo(a)}{a} @ {logo(h)}{h}"
    return f"{logo(s)}{s}" if s in logos else html.escape(s)
def table(con, f, title):
    rel = con.sql(open(f + ".sql").read())
    return render(title, rel.columns, rel.fetchall())
def render(title, cols, rows, note=""):
    if not rows:
        body = '<p class="empty">No data for this week.</p>'
    else:
        head = "".join(f"<th>{c}</th>" for c in cols)
        trs = ""
        for r in rows:
            tds = ""
            for c, v in zip(cols, r):
                v = "—" if v is None else v
                tds += f"<td>{team_cell(v) if c in TEAM_COLS else html.escape(str(v))}</td>"
            trs += f"<tr>{tds}</tr>"
        body = f'<div class="tbl"><table><tr>{head}</tr>{trs}</table></div>'
    sub = f'<p class="sub">{note}</p>' if note else ""
    return f'<div class="card"><h2 class="sec">{title}</h2>{sub}{body}</div>'
def recap_card(path):
    if not os.path.exists(path): return ""
    return f'<div class="card recap"><div class="label">AI Recap · verified against the data</div>{md(open(path).read())}</div>'
def highlights(con, wk):
    g = con.sql(f"""SELECT away_team, away_score, home_team, home_score FROM games
        WHERE week = {wk} AND home_score IS NOT NULL
        ORDER BY ABS(home_score - away_score), gameday LIMIT 1""").fetchall()
    p = con.sql(f"""SELECT player_display_name, position, team, headshot_url,
        ROUND(fantasy_points_ppr, 1),
        COALESCE(passing_yards,0) + COALESCE(rushing_yards,0) + COALESCE(receiving_yards,0),
        COALESCE(passing_tds,0) + COALESCE(rushing_tds,0) + COALESCE(receiving_tds,0)
        FROM stats WHERE week = {wk} ORDER BY fantasy_points_ppr DESC NULLS LAST LIMIT 1""").fetchall()
    out = ""
    if g:
        a, asc, h, hsc = g[0]
        out += (f'<div class="card"><div class="label">Game of the Week</div><div class="score">'
                f'<span class="team">{logo(a)}{a}</span><span>{asc} – {hsc}</span>'
                f'<span class="team">{h}{logo(h)}</span></div><p class="sub">Closest finish of the week</p></div>')
    if p:
        n, pos, t, img, pts, yds, td = p[0]
        out += (f'<div class="card"><div class="label">Player of the Week</div><div class="player">'
                f'<img class="head" src="{img or ""}" alt=""><div><b>{html.escape(n)}</b><br>'
                f'{pos} · {logo(t)}{t}<br>{pts} PPR pts · {yds} yds · {td} TD</div></div></div>')
    return f'<div class="hl">{out}</div>'

def charts_card(con):
    rows = con.sql(open("team_weekly.sql").read()).fetchall()
    data = {}
    for t, wk, pf, pa in rows: data.setdefault(t, []).append([wk, pf, pa])
    opts = "".join(f'<option>{t}</option>' for t in sorted(data))
    epa = {}
    if HAS_EPA:
        for t, net, off, de, *_ in con.sql(open("season_epa.sql").read()).fetchall():
            epa[t] = [off, de]
    payload = json.dumps({"games": data, "logos": logos, "epa": epa})
    tier_title = "Team Tiers (EPA per play)" if epa else "Offense vs Defense"
    tier_note = ("Offensive vs defensive EPA per play. Top right = efficient on both sides of the ball."
                 if epa else "Points scored vs allowed per game. Top right = scores a lot and allows little.")
    return (f'<div class="card"><h2 class="sec">{tier_title}</h2>'
            f'<p class="sub">{tier_note}</p>'
            f'<div class="chart"><canvas id="tiers"></canvas></div></div>'
            f'<div class="card"><h2 class="sec">Team Points by Week</h2>'
            f'<select id="teampick" onchange="drawTeam(this.value)">{opts}</select>'
            f'<div class="chart"><canvas id="teamline"></canvas></div></div>'
            f'<script>const CHART_DATA = {payload};</script>')

latest = connect().sql("SELECT MAX(week) FROM games WHERE home_score IS NOT NULL").fetchall()[0][0]
sections, options = "", '<option value="season">Full Season</option>'
for wk in range(latest, 0, -1):
    con = connect(wk)
    body = highlights(con, wk) + recap_card(f"recaps/week-{wk:02d}.md")
    body += V.games_html(GAMES, wk, logo)                     # scores, lines, upsets, model picks
    body += PV.props_html(PR.graded(PSTATS, wk), wk, logo, SHOTS)
    stat_tabs = []
    for label, f in PLAYER_TABS:
        rel = con.sql(open(f + ".sql").read())
        stat_tabs.append((label, rel.columns, rel.fetchall()))
    body += V.tabs_card("Player Stats", stat_tabs, f"ps{wk}", cell)
    sections += f'<section id="w{wk}" class="pane">{body}</section>'
    total, played = con.sql(f"SELECT COUNT(*), COUNT(home_score) FROM games WHERE week = {wk}").fetchall()[0]
    tag = f" (in progress · {played}/{total} games)" if played < total else ""
    options += f'<option value="w{wk}">Week {wk}{tag}</option>'
con = connect()
body = recap_card("recaps/season.md") + charts_card(con)
next_wk = min((g["week"] for g in GAMES if g["hs"] is None), default=None)
for title, f in SEASON:
    if f == "season_epa" and not HAS_EPA:
        continue
    body += table(con, f, title)
    if f == "power":
        body += render("Model vs Vegas", *P.accuracy_table(GAMES),
                       note="Locked = saved before kickoff and never changed. Backtested = past weeks re-run using only earlier games.")
        if next_wk:
            body += render(f"Model Picks · Week {next_wk}", *P.picks_table(GAMES, next_wk))
        body += render("Projection Accuracy", *PR.backtest(PSTATS, GAMES),
                       note="Average miss per player, Weeks 4+ (lower is better), vs just using the season average")
        line_weeks = [w for w in range(1, 23) if os.path.exists(OD.lines_path(w))]
        if line_weeks:
            body += render("Prop Picks vs Sportsbooks", *PR.prop_record(PSTATS, line_weeks),
                           note="Over/under picks from my projections against DraftKings/FanDuel lines")
        if next_wk and next_wk > latest:
            body += PV.props_html(PR.graded(PSTATS, next_wk), next_wk, logo, SHOTS)
        odds = PO.simulate(GAMES)
        for conf in ("AFC", "NFC"):
            body += render(f"{conf} Playoff Odds", *PO.conference_table(GAMES, conf, odds),
                           note="10,000 simulations of the rest of the season using my rating model")
sections += f'<section id="season" class="pane">{body}</section>'

css = open("style.css").read()
updated = datetime.datetime.now().strftime("%B %d, %Y")
page = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI NFL Recap</title><script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script><style>{css}</style></head><body>
<header><div class="wrap"><div class="kicker">2026 NFL Season</div><h1>AI NFL Recap</h1>
<p>Stats from SQL · Summaries written by AI and verified against the data</p></div></header>
<div class="bar"><div class="wrap"><select id="pick" onchange="show(this.value)">{options}</select>
<span class="upd">Updated {updated}</span></div></div>
<main class="wrap">{sections}</main>
<footer>Built by Khizrali Kradiya · Python, SQL (DuckDB), Gemini API · Data: nflverse</footer>
<script>
let charts = {{}};
function avg(a){{return a.reduce((x,y)=>x+y,0)/a.length}}
function drawTiers(){{
  if (charts.tiers || typeof Chart === "undefined") return;
  const useEpa = Object.keys(CHART_DATA.epa||{{}}).length > 0;
  const pts = useEpa
    ? Object.entries(CHART_DATA.epa).map(([t,v])=>({{x:v[0], y:v[1], team:t}}))
    : Object.entries(CHART_DATA.games).map(([t,g])=>({{x:+avg(g.map(r=>r[1])).toFixed(1), y:+avg(g.map(r=>r[2])).toFixed(1), team:t}}));
  const imgs = pts.map(p=>{{const i=new Image(28,28); i.src=CHART_DATA.logos[p.team]||""; i.onload=()=>charts.tiers&&charts.tiers.update(); return i;}});
  charts.tiers = new Chart(document.getElementById("tiers"), {{type:"scatter",
    data:{{datasets:[{{data:pts, pointStyle:imgs, pointRadius:14}}]}},
    options:{{maintainAspectRatio:false, plugins:{{legend:{{display:false}},
      tooltip:{{callbacks:{{label:c=>useEpa ? `${{c.raw.team}}: offense ${{c.raw.x}}, defense ${{c.raw.y}} EPA/play` : `${{c.raw.team}}: ${{c.raw.x}} scored, ${{c.raw.y}} allowed`}}}}}},
      scales:{{x:{{title:{{display:true,text:useEpa ? "Offensive EPA per play (higher = better)" : "Points scored per game"}}}},
              y:{{reverse:true,title:{{display:true,text:useEpa ? "Defensive EPA allowed per play (lower = higher on chart)" : "Points allowed per game (fewer = higher)"}}}}}}}}}});
}}
function drawTeam(t){{
  if (typeof Chart === "undefined") return;
  const g = CHART_DATA.games[t] || [];
  if (charts.line) charts.line.destroy();
  charts.line = new Chart(document.getElementById("teamline"), {{type:"line",
    data:{{labels:g.map(r=>"Wk "+r[0]), datasets:[
      {{label:"Scored", data:g.map(r=>r[1]), borderColor:"#1d4e89", backgroundColor:"#1d4e89", tension:.3}},
      {{label:"Allowed", data:g.map(r=>r[2]), borderColor:"#d50a0a", backgroundColor:"#d50a0a", tension:.3}}]}},
    options:{{maintainAspectRatio:false, scales:{{y:{{beginAtZero:true,title:{{display:true,text:"Points"}}}}}}}}}});
}}
function ptab(b,id){{const c=b.closest(".card");c.querySelectorAll(".ppane").forEach(p=>p.style.display=p.id==id?"block":"none");c.querySelectorAll(".ptab").forEach(x=>x.classList.toggle("on",x==b))}}
function show(id){{
  document.querySelectorAll('.pane').forEach(p=>p.style.display=p.id==id?'block':'none');
  window.scrollTo(0,0);
  if (id=="season") {{ drawTiers(); if(!charts.line) drawTeam(document.getElementById("teampick").value); }}
}}
show('w{latest}');document.getElementById('pick').value='w{latest}';</script>
</body></html>"""
open("index.html", "w").write(page)
print("Built page with", latest, "weeks + season")
