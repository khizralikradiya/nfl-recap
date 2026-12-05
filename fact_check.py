"""Fact-checks the AI recaps against the data they were written from.

For every bullet/sentence in a recap:
- every number must appear in the stats rows for the players or teams it
  mentions (so "Gibbs 205 yards" must match Gibbs' row, not just any 205),
- every "Player (TEAM)" must be a real player on that team in the data,
- "biggest blowout", "closest game" and "biggest upset" must name the right game.

make_recap.py / make_season.py call check() and ask the AI to fix any problems;
a recap that still fails is saved as a draft and never published.
Run `python3 fact_check.py` to check every published recap.
"""
import csv, os, re, sys, glob

NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
WEEKLY = ["recap", "passers", "rushers", "receivers", "margins", "upsets", "fantasy", "breakouts"]
SEASON = ["standings", "season_passing", "season_rushing", "season_receiving", "season_fantasy"]

def nums(text):
    out = []
    for m in NUM.findall(str(text)):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out

def tables_from_duckdb(names, week=None):
    import duckdb
    con = duckdb.connect()
    w = f"WHERE week <= {week}" if week else ""
    con.execute(f"CREATE VIEW games AS SELECT * FROM 'games.csv' {w}")
    con.execute(f"CREATE VIEW stats AS SELECT * FROM 'player_stats.csv' {w}")
    out = {}
    for n in names:
        rel = con.sql(open(f"{n}.sql").read())
        cols = rel.columns
        out[n] = [dict(zip(cols, r)) for r in rel.fetchall()]
    return out

def teams():
    """Names and nicknames -> schedule abbreviation."""
    used = set()
    for r in csv.DictReader(open("games.csv")):
        used.update((r["home_team"], r["away_team"]))
    names = {}
    for r in csv.DictReader(open("teams.csv")):
        if r["team_abbr"] not in used:
            continue
        names[r["team_name"]] = r["team_abbr"]
        names[r["team_nick"]] = r["team_abbr"]
        city = r["team_name"][: -len(r["team_nick"])].strip()
        if city and city not in ("New York", "Los Angeles"):   # shared cities are ambiguous
            names[city] = r["team_abbr"]
    return names, used

def players():
    return {r["player_display_name"] for r in csv.DictReader(open("player_stats.csv")) if r["player_display_name"]}

def same(t, s):
    """Text number t matches source number s (allowing rounding and percentages)."""
    for v in (s, s * 100):
        if abs(t - v) < 1e-9:
            return True
        dec = len(str(t).split(".")[1]) if "." in str(t) and not str(t).endswith(".0") else 0
        if round(v, dec) == t:
            return True
    return False

def segments(text):
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for part in line.split(";"):
            pieces = re.split(r"(?<=[a-z0-9)%])\. (?=[A-Z*])", part)
            merged = []
            for p in pieces:
                if merged and re.search(r"\b(St|Jr|Sr|vs|Mr)$", merged[-1]):
                    merged[-1] += ". " + p
                else:
                    merged.append(p)
            for seg in merged:
                if seg.strip():
                    yield seg.strip()

def row_text(r):
    return " ".join(str(v) for v in r.values())

def check(text, tables, week=None):
    team_names, abbrs = teams()
    known = players()
    rows = [r for t in tables.values() for r in t]
    all_nums = [n for r in rows for v in r.values() for n in nums(v)]
    ok_extra = {float(week)} if week else set()
    problems = []

    def find(seg):
        found_p = sorted([p for p in known if re.search(rf"(?<![\w.]){re.escape(p)}(?![\w])", seg)], key=len, reverse=True)
        ps = []
        for p in found_p:                      # drop "Josh Allen" if "Josh Allen Jr." matched
            if not any(p != q and p in q for q in ps):
                ps.append(p)
        ts = {a for n, a in team_names.items() if re.search(rf"\b{re.escape(n)}\b", seg)}
        ts |= {a for a in re.findall(r"\b[A-Z]{2,3}\b", seg) if a in abbrs}
        return ps, ts

    for seg in segments(text):
        clean = re.sub(r"\*", "", seg)
        ps, ts = find(clean)
        # "Name (TEAM" must be a real player for that team in this data
        for name, inside in re.findall(r"([A-Z][\w.'\-]+(?: [A-Z][\w.'\-]+)+) \(([^)]*)\)", clean):
            tabs = [a for a in re.findall(r"\b[A-Z]{2,3}\b", inside) if a in abbrs]
            if not tabs:
                continue
            words = name.split()
            hits = [" ".join(words[i:]) for i in range(len(words)) if " ".join(words[i:]) in known]
            if not hits:
                if any(w in team_names for w in (name, words[-1])):
                    continue
                problems.append(f'"{name}" is not a player in the data')
                continue
            name = hits[0]
            if not any(r.get("Player") == name for r in rows):
                problems.append(f'"{name}" is not in the stats for this recap')
            elif not any(r.get("Player") == name and r.get("Team") in tabs for r in rows):
                problems.append(f'"{name}" listed on {tabs[0]}, but the data has a different team')
        # numbers must belong to the players/teams named in the same sentence
        if ps:
            pool = [r for r in rows if r.get("Player") in ps]
        elif ts:
            pool = [r for r in rows if all(re.search(rf"\b{a}\b", row_text(r)) for a in ts)] or \
                   [r for r in rows if any(re.search(rf"\b{a}\b", row_text(r)) for a in ts)]
        else:
            pool = rows
        pool_nums = [n for r in pool for v in r.values() for n in nums(v)]
        for n in nums(clean):
            if n in ok_extra or n <= 3 and not (ps or ts):
                continue
            if not any(same(n, s) for s in pool_nums):
                who = ", ".join(ps) or ", ".join(sorted(ts)) or "anything in the data"
                where = "" if any(same(n, s) for s in all_nums) else " (not in the data at all)"
                problems.append(f'{n:g} doesn\'t match {who}{where}: "{seg[:90]}"')
        # superlatives must name the right game
        low = clean.lower()
        def need(label, good_rows):
            good = [{a for a in abbrs if re.search(rf"\b{a}\b", str(r.get("Matchup", "")))} for r in good_rows]
            if ts and not (any(ts <= g for g in good) or ts <= set().union(*good)):
                problems.append(f'{label} names the wrong game: "{seg[:90]}"')
        if "margins" in tables and tables["margins"]:
            m = tables["margins"]
            hi = max(r["Margin"] for r in m); lo = min(r["Margin"] for r in m if r["Margin"] is not None)
            if "blowout" in low:
                need("Biggest blowout", [r for r in m if r["Margin"] == hi])
            if "closest" in low:
                need("Closest game", [r for r in m if r["Margin"] == lo])
        if "upset" in low and "upsets" in tables:
            u = tables["upsets"]
            if u:
                top = max(abs(nums(r["Pregame Line"])[0]) for r in u)
                need("Biggest upset", [r for r in u if abs(nums(r["Pregame Line"])[0]) == top])
            elif ts:
                problems.append(f'mentions an upset, but no underdog won this week: "{seg[:90]}"')
    return list(dict.fromkeys(problems))

def write_checked(client, model, prompt, tables, out_path, week=None, tries=3):
    """Ask the AI for a write-up, fact-check it, and let it fix its own mistakes.
    Publishes to out_path only if it passes; otherwise saves a draft and fails."""
    import time
    ask, problems, text = prompt, [], ""
    for attempt in range(tries):
        for wait in range(5):
            try:
                text = client.models.generate_content(model=model, contents=ask).text
                break
            except Exception as e:
                print(f"AI busy ({e}), retrying in 30s"); time.sleep(30)
        else:
            sys.exit("AI unavailable - run it again later")
        problems = check(text, tables, week)
        if not problems:
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            open(out_path, "w").write(text)
            print(f"Fact-check passed (attempt {attempt + 1}); saved {out_path}")
            return True
        print(f"Fact-check found {len(problems)} problem(s) on attempt {attempt + 1}:")
        for p in problems: print("  -", p)
        ask = (prompt + "\n\nYour previous draft had these errors:\n- " + "\n- ".join(problems)
               + "\n\nRewrite the whole piece. Every number, player, team and superlative must come "
                 "straight from the data above. If you can't support a claim, leave it out.")
    draft = os.path.join(os.path.dirname(out_path), "drafts", os.path.basename(out_path))
    os.makedirs(os.path.dirname(draft), exist_ok=True)
    open(draft, "w").write(text)
    sys.exit(f"Not published: still {len(problems)} fact-check problem(s). Draft saved to {draft}")

def check_all(load=tables_from_duckdb):
    bad = {}
    for path in sorted(glob.glob("recaps/week-*.md")):
        wk = int(re.findall(r"\d+", os.path.basename(path))[0])
        p = check(open(path).read(), load(WEEKLY, wk), wk)
        if p: bad[path] = p
    weeks = [int(re.findall(r"\d+", os.path.basename(p))[0]) for p in glob.glob("recaps/week-*.md")]
    if os.path.exists("recaps/season.md") and weeks:
        # the season summary is rewritten right after the latest weekly recap
        p = check(open("recaps/season.md").read(), load(SEASON, max(weeks)))
        if p: bad["recaps/season.md"] = p
    return bad

if __name__ == "__main__":
    bad = check_all()
    for path, probs in bad.items():
        print(f"\n{path}:")
        for p in probs: print("  -", p)
    print("\nAll recaps pass." if not bad else f"\n{len(bad)} recap(s) with problems.")
    sys.exit(1 if bad else 0)
