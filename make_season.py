import duckdb, os, sys, time
from google import genai

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
con = duckdb.connect()
con.execute("CREATE VIEW games AS SELECT * FROM 'games.csv'")
con.execute("CREATE VIEW stats AS SELECT * FROM 'player_stats.csv'")
data = ""
for name in ["standings", "season_passing", "season_rushing", "season_receiving", "season_fantasy"]:
    data += f"\n### {name}\n" + str(con.sql(open(f"{name}.sql").read())) + "\n"

prompt = f"""You are an NFL writer. Write a 'State of the NFL' season summary.
Use ONLY the stats below. Do not invent facts. Cover the best and worst teams,
the stat leaders and the top fantasy players. Put a blank line before every
bullet list. Under 300 words.
{data}"""

client = genai.Client()
for attempt in range(5):
    try:
        r = client.models.generate_content(model=MODEL, contents=prompt); break
    except Exception as e:
        print(f"Error: {e} - retrying in 30s ({attempt+1}/5)"); time.sleep(30)
else:
    sys.exit("Season summary failed - run it again later")
os.makedirs("recaps", exist_ok=True)
open("recaps/season.md", "w").write(r.text)
print("Saved season summary")
