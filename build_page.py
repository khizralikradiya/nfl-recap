import duckdb, markdown, re, os, sys, datetime, html, json
import predict as P
import nfl_pregame as NP
import playoffs as PO
import props as PR
import odds as OD
import props_view as PV
import views as V
import about as AB
import calibration as CAL
import scorecard as SC
import awards as AW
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
GAMES = P.load_games(types=P.ALL_GAMES)
REG_GAMES = [g for g in GAMES if g["type"] == "REG"]     # player props are regular season only
NP.check(GAMES)                     # last QB news, if a pick is about to lock
LOCKED_WEEK = P.lock_picks(GAMES)   # save next week's picks before kickoff
PSTATS = PR.load_stats()
PROP_WEEK = PR.lock_props(PSTATS, REG_GAMES)   # save next week's player projections before kickoff
if PROP_WEEK and not os.environ.get("NBA_ONLY"):   # the NBA pre-game job never spends Odds API credits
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
def small_logo(u):
    """ESPN serves 500px logos; ask its image resizer for an 80px copy (shown at 16-34px)."""
    m = re.match(r"https://a\.espncdn\.com(/i/teamlogos/.+\.png)$", u or "")
    return f"https://a.espncdn.com/combiner/i?img={m.group(1)}&w=80&h=80" if m else u
full_logos = dict(logos)
logos = {t: small_logo(u) for t, u in logos.items()}
def cell(c, v):
    v = "—" if v is None else v
    return team_cell(v) if c in TEAM_COLS else html.escape(str(v))
def logo(t):   # falls back to the full-size logo if the small copy ever fails to load
    return (f'<img class="logo" src="{logos[t]}" alt="" onerror="this.onerror=null;this.src=\'{full_logos[t]}\'">'
            if t in logos else "")
def team_cell(v):
    s = str(v)
    if " @ " in s:
        a, h = s.split(" @ "); return f"{logo(a)}{a} @ {logo(h)}{h}"
    return f"{logo(s)}{s}" if s in logos else html.escape(s)
def table(con, f, title):
    rel = con.sql(open(f + ".sql").read())
    return render(title, rel.columns, rel.fetchall())
def render(title, cols, rows, note=""):
    body = V.table_html(cols, rows, cell) if rows else '<p class="empty">No data yet.</p>'
    sub = f'<p class="sub">{note}</p>' if note else ""
    return f'<div class="card"><h2 class="sec">{title}</h2>{sub}{body}</div>'
def recap_card(path):
    if not os.path.exists(path): return ""
    return f'<div class="card recap"><div class="label">AI recap, checked against the data</div>{md(open(path).read())}</div>'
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
        out += (f'<div class="card"><div class="label">Game of the week</div><div class="score">'
                f'<span class="team">{logo(a)}{a}</span><span>{asc} – {hsc}</span>'
                f'<span class="team">{h}{logo(h)}</span></div><p class="sub">Closest finish of the week</p></div>')
    if p:
        n, pos, t, img, pts, yds, td = p[0]
        out += (f'<div class="card"><div class="label">Player of the week</div><div class="player">'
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
    tier_title = "Team tiers (EPA per play)" if epa else "Offense vs defense"
    tier_note = ("Offensive vs defensive EPA per play. Top right = efficient on both sides of the ball."
                 if epa else "Points scored vs allowed per game. Top right = scores a lot and allows little.")
    return (f'<div class="card"><h2 class="sec">{tier_title}</h2>'
            f'<p class="sub">{tier_note}</p>'
            f'<div class="chart"><canvas id="tiers"></canvas></div></div>'
            f'<div class="card"><h2 class="sec">Points by week</h2>'
            f'<select id="teampick" onchange="drawTeam(this.value)">{opts}</select>'
            f'<div class="chart"><canvas id="teamline"></canvas></div></div>'
            f'<script>const CHART_DATA = {payload};</script>')

latest = connect().sql("SELECT MAX(week) FROM games WHERE home_score IS NOT NULL").fetchall()[0][0]
sections, chips = "", ""
for wk in range(latest, 0, -1):
    con = connect(wk)
    body = highlights(con, wk) + recap_card(f"recaps/week-{wk:02d}.md")
    body += V.games_html(GAMES, wk, logo)                     # scores, lines, upsets, model picks
    body += PV.props_html(PR.graded(PSTATS, wk), wk, logo, SHOTS)
    stat_tabs = []
    for label, f in PLAYER_TABS:
        rel = con.sql(open(f + ".sql").read())
        stat_tabs.append((label, rel.columns, rel.fetchall()))
    body += V.tabs_card("Player stats", stat_tabs, f"ps{wk}", cell)
    sections += f'<section id="w{wk}" class="pane">{body}</section>'
    total, played = con.sql(f"SELECT COUNT(*), COUNT(home_score) FROM games WHERE week = {wk}").fetchall()[0]
    live = f' <span class="live">{played}/{total}</span>' if played < total else ""
    chips += f'<button data-w="w{wk}" onclick="pickWeek(\'w{wk}\')">{P.week_name(GAMES, wk)}{live}</button>'
con = connect()
def tabs_from(items):
    out = []
    for label, f in items:
        if f == "season_epa" and not HAS_EPA:
            continue
        rel = con.sql(open(f + ".sql").read())
        out.append((label, rel.columns, rel.fetchall()))
    return out

# Season page: summary, charts, then two tabbed sections
body = recap_card("recaps/season.md") + charts_card(con)
body += V.tabs_card("Teams", tabs_from([("Power rankings","power"),("Standings","standings"),
                    ("Efficiency (EPA)","season_epa"),("Schedule strength","sos")]), "teams", cell)
body += V.tabs_card("Players", tabs_from([("Passing","season_passing"),("Rushing","season_rushing"),
                    ("Receiving","season_receiving"),("Usage","season_usage"),("QB efficiency","season_qb"),
                    ("Fantasy","season_fantasy")]), "players", cell)
sections += f'<section id="season" class="pane">{body}</section>'

# Model page: record, next picks, playoff odds, betting, props
next_wk = min((g["week"] for g in GAMES if g["hs"] is None), default=None)
body = SC.card(SC.nfl_rows(GAMES), V, "nflsc", "Vegas has an edge here: its line is the closing one, saved after my pick.")
body += render("Every week since Week 3", *P.accuracy_table(GAMES),
              note="Locked picks are saved before kickoff and never changed. Backtested picks re-run past weeks using only earlier games.")
body += CAL.card_html()
if next_wk and next_wk > latest:
    body += V.games_html(GAMES, next_wk, logo).replace('<h2 class="sec">Games', f'<h2 class="sec">{P.week_name(GAMES, next_wk)} picks', 1)
    body += V.disagreements_html(GAMES, next_wk, logo)
odds = PO.simulate(GAMES)
body += V.tabs_card("Playoff odds", [(c, *PO.conference_table(GAMES, c, odds)) for c in ("AFC", "NFC")],
                    "odds", cell, note="10,000 simulations of the rest of the season using the same blended ratings as my picks.")
afc, nfc = PO.projected_matchup(odds)
body += V.tabs_card("Super Bowl odds", [(c, *PO.super_bowl_table(odds, c)) for c in ("AFC", "NFC")], "sb", cell,
                    note=f"Projected Super Bowl: {afc} vs. {nfc}. Same 10,000 simulations, with the playoff bracket "
                         "played out game by game (higher seed at home, Super Bowl on a neutral field).")
body += V.tabs_card("Award races", AW.races(), "awards", cell,
                    note="Who leads each award by a simple formula from this season's stats. Not betting odds or a "
                         "prediction of the voters. Formulas are on the How it works tab.")
body += V.tabs_card("Betting results", tabs_from([("Against the spread","ats"),("Favorites and totals","vegas_summary")]),
                    "bets", cell)
prop_tabs = []
line_weeks = [w for w in range(1, 23) if os.path.exists(OD.lines_path(w))]
if line_weeks:
    prop_tabs.append(("Picks vs sportsbooks", *PR.prop_record(PSTATS, line_weeks)))
prop_tabs.append(("Projection accuracy", *PR.backtest(PSTATS, REG_GAMES)))
body += V.tabs_card("Player props", prop_tabs, "propsrec", cell,
                    note="How my player projections do against DraftKings and FanDuel lines, and against a plain season average.")
if next_wk and next_wk > latest:
    body += PV.props_html(PR.graded(PSTATS, next_wk), next_wk, logo, SHOTS)
sections += f'<section id="model" class="pane">{body}</section>'
try:
    sys.path.insert(0, "nba")
    import nba_view as NBA
    nba = NBA.nba_html(V)
except Exception as e:                  # an NBA problem must never take down the NFL site
    print("::warning::NBA tab failed:", e)
    msg = '<div class="card"><p class="empty">NBA data is updating. Check back soon.</p></div>'
    nba = {"tonight": msg, "standings": msg, "model": msg}
sections += f'<section id="nba" class="pane">{nba["tonight"]}</section>'
sections += f'<section id="nba-standings" class="pane">{nba["standings"]}</section>'
sections += f'<section id="nba-model" class="pane">{nba["model"]}</section>'
sections += f'<section id="about" class="pane">{AB.about_html(1900)}</section>'

css = open("style.css").read()
updated = datetime.datetime.now(P.ET).strftime("%b %-d, %Y at %-I:%M %p ET")
page = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Sports Recap: NFL + NBA</title>
<meta name="description" content="NFL and NBA results, game picks locked before kickoff and tip-off, playoff odds and AI recaps from my own models. Updated every night.">
<meta property="og:type" content="website">
<meta property="og:title" content="AI Sports Recap: NFL + NBA">
<meta property="og:description" content="NFL and NBA results, game picks locked before kickoff and tip-off, playoff odds and AI recaps from my own models. Updated every night.">
<meta property="og:url" content="https://khizralikradiya.github.io/nfl-recap/">
<meta property="og:image" content="https://khizralikradiya.github.io/nfl-recap/preview.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Barlow:wght@400;500;600;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script><style>{css}</style></head><body>
<header><div class="wrap"><div class="brand">AI Sports Recap<small>NFL and NBA results, picks and projections from my own models</small></div>
<div class="sport"><button data-s="nfl" onclick="go('week')">NFL</button><button data-s="nba" onclick="go('nba')">NBA</button></div></div>
<div class="wrap"><nav class="views" id="nav-nfl"><button data-v="week" onclick="go('week')">This week</button><button data-v="season" onclick="go('season')">Season</button><button data-v="model" onclick="go('model')">Model</button><button data-v="about" onclick="go('about')">How it works</button></nav>
<nav class="views" id="nav-nba"><button data-v="nba" onclick="go('nba')">Tonight</button><button data-v="nba-standings" onclick="go('nba-standings')">Standings &amp; odds</button><button data-v="nba-model" onclick="go('nba-model')">Model</button><button data-v="about" onclick="go('about')">How it works</button></nav>
</div></header>
<div class="wrap"><div class="weeks" id="weeks">{chips}</div><p class="upd">Updated {updated}</p></div>
<main class="wrap">{sections}</main>
<footer>Built by Khizrali Kradiya · Python, SQL (DuckDB), Gemini API · Data: nflverse, ESPN, DraftKings and FanDuel lines via The Odds API</footer>
<script>
let charts = {{}};
if (window.Chart) {{ Chart.defaults.font.family = 'Barlow, sans-serif'; Chart.defaults.color = '#627D98'; }}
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
      {{label:"Scored", data:g.map(r=>r[1]), borderColor:"#2F7D4A", backgroundColor:"#2F7D4A", tension:.3}},
      {{label:"Allowed", data:g.map(r=>r[2]), borderColor:"#C2412D", backgroundColor:"#C2412D", tension:.3}}]}},
    options:{{maintainAspectRatio:false, scales:{{y:{{beginAtZero:true,title:{{display:true,text:"Points"}}}}}}}}}});
}}
function drawCal(k){{
  if (typeof Chart === "undefined") return;
  const d = CAL_DATA[k], b = d.bins;
  if (charts.cal) charts.cal.destroy();
  charts.cal = new Chart(document.getElementById("calib"), {{
    data:{{labels:b.map(x=>x.label), datasets:[
      {{type:"line", label:"Predicted", data:b.map(x=>x.expected), borderColor:"#334E68", backgroundColor:"#334E68", borderDash:[5,4], pointRadius:3, order:0}},
      {{type:"bar", label:"Actually won", data:b.map(x=>x.actual), backgroundColor:"#2F7D4A", order:1}}]}},
    options:{{maintainAspectRatio:false, plugins:{{tooltip:{{callbacks:{{afterLabel:c=>c.dataset.type=="bar" ? `${{b[c.dataIndex].wins}} of ${{b[c.dataIndex].games}} picks won` : ""}}}}}},
      scales:{{x:{{title:{{display:true,text:"Model's win chance for its pick"}}}},
              y:{{min:40,max:100,title:{{display:true,text:"% of picks that won"}}}}}}}}}});
  document.getElementById("calnote").textContent = `${{d.games}} games, Week 3 on. Brier score ${{d.brier}} (lower is better; a coin flip scores 0.25).`;
}}
function ptab(b,id){{const c=b.closest(".card");c.querySelectorAll(".ppane").forEach(p=>p.style.display=p.id==id?"block":"none");c.querySelectorAll(".ptab").forEach(x=>x.classList.toggle("on",x==b))}}
let curWeek = 'w{latest}';
function showAll(b){{b.previousElementSibling.classList.add('open');b.remove()}}
function show(id){{
  document.querySelectorAll('.pane').forEach(p=>p.style.display=p.id==id?'block':'none');
  window.scrollTo(0,0);
  if (id=="season") {{ drawTiers(); if(!charts.line) drawTeam(document.getElementById("teampick").value); }}
  if (id=="model" && !charts.cal) drawCal(document.getElementById("calpick").value);
}}
function pickWeek(w){{curWeek=w;document.querySelectorAll('#weeks button').forEach(b=>b.classList.toggle('on',b.dataset.w==w));go('week')}}
let curSport = 'nfl';
function go(v, fromHash){{
  if (v.startsWith('nba')) curSport = 'nba'; else if (v != 'about') curSport = 'nfl';
  document.querySelectorAll('.sport button').forEach(b=>b.classList.toggle('on',b.dataset.s==curSport));
  document.getElementById('nav-nfl').style.display = curSport=='nfl' ? 'flex' : 'none';
  document.getElementById('nav-nba').style.display = curSport=='nba' ? 'flex' : 'none';
  document.querySelectorAll('nav.views button').forEach(b=>b.classList.toggle('on',b.dataset.v==v));
  document.getElementById('weeks').style.display = v=='week' ? 'flex' : 'none';
  const id = v=='week' ? curWeek : v;
  if (!fromHash && location.hash.slice(1) != id) history.replaceState(null, '', '#' + id);
  show(id);
}}
// Remember the open tab or week in the address (#model, #season, #nba, #nba-standings, #about, #w13), so a refresh stays put
function fromHash(){{
  const h = location.hash.slice(1);
  if (['season','model','about','nba','nba-standings','nba-model'].includes(h)) {{ go(h, true); return; }}
  if (/^w[0-9]+$/.test(h) && document.getElementById(h)) curWeek = h;
  document.querySelectorAll('#weeks button').forEach(b=>b.classList.toggle('on',b.dataset.w==curWeek));
  go('week', true);
}}
window.addEventListener('hashchange', fromHash);
fromHash();</script>
</body></html>"""
# Speed: images load only when scrolled near, decode off the main thread, and
page = re.sub(r"<img (?![^>]*loading=)", '<img loading="lazy" decoding="async" ', page)
open("index.html", "w").write(page)
print("Built page with", latest, "weeks + season")
