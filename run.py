import duckdb, sys

con = duckdb.connect()
con.execute("CREATE VIEW games AS SELECT * FROM 'games.csv'")
con.execute("CREATE VIEW stats AS SELECT * FROM 'player_stats.csv'")

sql = open(sys.argv[1]).read()
print(con.sql(sql))
