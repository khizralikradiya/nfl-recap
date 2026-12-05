import duckdb, sys, os, time
from google import genai

week = int(sys.argv[1])
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")

con = duckdb.connect()
con.execute(f"CREATE VIEW games AS SELECT * FROM 'games.csv' WHERE week <= {week}")
con.execute(f"CREATE VIEW stats AS SELECT * FROM 'player_stats.csv' WHERE week <= {week}")

files = ["recap", "passers", "rushers", "receivers",
         "margins", "upsets", "fantasy", "breakouts"]
data = ""
for name in files:
    data += f"\n### {name}\n" + str(con.sql(open(f"{name}.sql").read())) + "\n"

prompt = f"""You are an NFL writer. Write a fun recap of Week {week} for fans.
Use ONLY the stats below. Do not invent any facts, scores or players.
Include a headline, the biggest upset, the closest game, the biggest blowout,
top performers, fantasy MVPs and breakout players. Skip any section with no data.
Put a blank line before every bullet list. Under 350 words.
{data}"""

client = genai.Client()
import fact_check
tables = fact_check.tables_from_duckdb(files, week)
fact_check.write_checked(client, MODEL, prompt, tables, f"recaps/week-{week:02d}.md", week)
