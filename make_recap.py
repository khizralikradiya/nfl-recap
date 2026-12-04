import duckdb
from google import genai

con = duckdb.connect()
con.execute("CREATE VIEW games AS SELECT * FROM 'games.csv'")
con.execute("CREATE VIEW stats AS SELECT * FROM 'player_stats.csv'")

files = ["recap", "passers", "rushers", "receivers",
         "margins", "upsets", "fantasy", "breakouts"]
data = ""
for name in files:
    data += f"\n### {name}\n" + str(con.sql(open(f"{name}.sql").read())) + "\n"

prompt = f"""You are an NFL writer. Write a fun weekly recap for fans.
Use ONLY the stats below. Do not invent any facts, scores or players.
Include a headline, the biggest upset, the closest game, the biggest blowout,
top performers, fantasy MVPs and breakout players. Under 350 words.
{data}"""

client = genai.Client()
response = client.models.generate_content(model="gemini-3.5-flash", contents=prompt)
open("recap.md", "w").write(response.text)
print(response.text)
