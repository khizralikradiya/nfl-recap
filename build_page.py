import duckdb, markdown, re, os, datetime

WEEKLY = [("Scores","recap"),("Biggest margins","margins"),("Upsets","upsets"),
          ("Top passers","passers"),("Top rushers","rushers"),("Top receivers","receivers"),
          ("Fantasy MVPs","fantasy"),("Breakout players","breakouts")]
SEASON = [("Standings","standings"),("Passing leaders","season_passing"),
          ("Rushing leaders","season_rushing"),("Receiving leaders","season_receiving"),
          ("Fantasy leaders","season_fantasy")]

def md(t): return markdown.markdown(re.sub(r"([^\n])\n(\* )", r"\1\n\n\2", t))
def connect(wk=None):
    con = duckdb.connect(); w = f"WHERE week <= {wk}" if wk else ""
    con.execute(f"CREATE VIEW games AS SELECT * FROM 'games.csv' {w}")
    con.execute(f"CREATE VIEW stats AS SELECT * FROM 'player_stats.csv' {w}")
    return con
def table(con, f):
    rel = con.sql(open(f + ".sql").read())
    head = "".join("<th>" + c.replace("_", " ").title() + "</th>" for c in rel.columns)
    rows = "".join("<tr>" + "".join("<td>" + ("" if v is None else str(v)) + "</td>" for v in r) + "</tr>" for r in rel.fetchall())
    return "<table><tr>" + head + "</tr>" + rows + "</table>"
def recap(path): return md(open(path).read()) if os.path.exists(path) else ""

latest = connect().sql("SELECT MAX(week) FROM games WHERE home_score IS NOT NULL").fetchall()[0][0]
sections, options = "", '<option value="season">Full Season</option>'
for wk in range(latest, 0, -1):
    con = connect(wk); body = recap(f"recaps/week-{wk:02d}.md")
    for title, f in WEEKLY: body += "<h3>" + title + "</h3>" + table(con, f)
    sections += '<section id="w' + str(wk) + '" class="pane">' + body + "</section>"
    options += '<option value="w' + str(wk) + '">Week ' + str(wk) + "</option>"
con = connect(); body = recap("recaps/season.md")
for title, f in SEASON: body += "<h3>" + title + "</h3>" + table(con, f)
sections += '<section id="season" class="pane">' + body + "</section>"

css = """body{font-family:-apple-system,sans-serif;max-width:820px;margin:40px auto;padding:0 20px;line-height:1.6;color:#222}
h1{color:#013369}h3{color:#D50A0A;margin-top:28px}.meta{color:#777;font-size:14px}
select{font-size:16px;padding:6px 10px;margin:10px 0}table{border-collapse:collapse;width:100%;font-size:14px}
th,td{border-bottom:1px solid #ddd;padding:6px 8px;text-align:left}th{background:#f4f6fa}"""
js = "function show(id){document.querySelectorAll('.pane').forEach(p=>p.style.display=p.id==id?'block':'none')}"
updated = datetime.datetime.now().strftime("%B %d, %Y")
page = ('<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
  '<title>AI NFL Recap</title><style>' + css + '</style></head><body>'
  '<h1>AI NFL Recap</h1><p class="meta">Updated ' + updated + ' · Stats from SQL · Summaries by AI, verified against the data</p>'
  '<select id="pick" onchange="show(this.value)">' + options + '</select>' + sections +
  '<hr><p class="meta">Built by Khizrali Kradiya · SQL + DuckDB + Gemini API · Data: nflverse</p>'
  '<script>' + js + "show('w" + str(latest) + "');document.getElementById('pick').value='w" + str(latest) + "';</script></body></html>")
open("index.html", "w").write(page)
print("Built page with", latest, "weeks + season")
