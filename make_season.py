import duckdb, os, sys, time
from google import genai

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
import csv
# only use fully finished weeks, so a Thursday game doesn't make the summary half-updated
done = {}
for g in csv.DictReader(open("games.csv")):
    if g["game_type"] == "REG":
        done.setdefault(int(g["week"]), []).append(g["home_score"] not in ("", "NA"))
WEEK = max(w for w, d in done.items() if all(d))
con = duckdb.connect()
con.execute(f"CREATE VIEW games AS SELECT * FROM 'games.csv' WHERE week <= {WEEK}")
con.execute(f"CREATE VIEW stats AS SELECT * FROM 'player_stats.csv' WHERE week <= {WEEK}")
data = ""
for name in ["standings", "season_passing", "season_rushing", "season_receiving", "season_fantasy"]:
    data += f"\n### {name}\n" + str(con.sql(open(f"{name}.sql").read())) + "\n"

prompt = f"""You are an NFL writer. Write a 'State of the NFL' season summary.
Use ONLY the stats below. Do not invent facts. Cover the best and worst teams,
the stat leaders and the top fantasy players. Put a blank line before every
bullet list. Under 300 words.
{data}"""

client = genai.Client()
import fact_check
tables = fact_check.tables_from_duckdb(["standings", "season_passing", "season_rushing", "season_receiving", "season_fantasy"], WEEK)
fact_check.write_checked(client, MODEL, prompt, tables, "recaps/season.md")
