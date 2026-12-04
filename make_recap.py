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
for attempt in range(5):
    try:
        r = client.models.generate_content(model=MODEL, contents=prompt)
        break
    except Exception as e:
        print(f"Week {week}: server busy, retrying in 30s ({attempt+1}/5)")
        time.sleep(30)
else:
    sys.exit(f"Week {week} failed - run it again later")

os.makedirs("recaps", exist_ok=True)
open(f"recaps/week-{week:02d}.md", "w").write(r.text)
print(f"Saved Week {week}")
