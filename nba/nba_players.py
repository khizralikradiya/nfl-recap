"""Player values and 'who's missing' adjustments from box scores.

Player value = average Game Score (a box-score impact stat: points, shooting
efficiency, rebounds, assists, steals, blocks, turnovers) over his last 20 games,
minus what a replacement-level bench player would produce in the same minutes.

For each team game:
    rotation  = players who played for this team in its last 10 games
    strength  = sum of values of rotation players who play tonight
    baseline  = the team's average strength over those last 10 games
    shortfall = strength - baseline   (negative = missing more than usual)

Comparing to the recent baseline matters: a player out for a month is already
baked into the team's rating, so only NEW absences (or returns) move the line.
"""
import csv, glob, os
from collections import defaultdict, deque

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
REPL = 0.35          # Game Score per minute of a replacement-level player
LAST_GAMES = 20      # player games averaged for his value
ROTATION = 10        # team games that define the rotation and the baseline
STAR_LINE = 8.0      # value above which a player counts as a star (top ~25 players)
STAR = 0.0           # extra weight on star value (tested in nba_lab3.py)
PMW = 0.0            # weight on plus-minus relative to the team (tested in nba_lab5.py)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def made_att(x):
    try:
        m, a = x.split("-")
        return float(m), float(a)
    except (AttributeError, ValueError):
        return 0.0, 0.0


def game_score(r):
    fgm, fga = made_att(r["FG"])
    ftm, fta = made_att(r["FT"])
    return (num(r["PTS"]) + 0.4 * fgm - 0.7 * fga - 0.4 * (fta - ftm) + 0.5 * num(r["REB"])
            + num(r["STL"]) + 0.7 * num(r["AST"]) + 0.7 * num(r["BLK"]) - num(r["TO"]))


def load_box(seasons=None, pmw=None):
    """{game_id: {team: [(player_id, minutes, value score), ...] for players who played}}
    value score = Game Score, plus PMW x the player's +/- beyond his team's margin
    over the same minutes (so a bench player on a great team isn't inflated)."""
    pmw = PMW if pmw is None else pmw
    raw = defaultdict(lambda: defaultdict(list))
    for p in sorted(glob.glob(os.path.join(DATA, "box-*.csv"))):
        if seasons and int(p[-8:-4]) not in seasons:
            continue
        for r in csv.DictReader(open(p)):
            mins = num(r["MIN"])
            if r["dnp"] == "1" or mins <= 0:
                continue
            raw[r["game_id"]][r["team"]].append((r["player_id"], mins, game_score(r), num(r["PM"])))
    box = defaultdict(lambda: defaultdict(list))
    for gid, teams in raw.items():
        for team, rows in teams.items():
            margin = sum(pm for *_, pm in rows) / 5.0        # five players on court
            for pid, mins, gs, pm in rows:
                rel = pm - margin * mins / 48.0
                box[gid][team].append((pid, mins, gs + pmw * rel))
    return box


class Tracker:
    """Walks games in date order and keeps each player's recent games and each
    team's recent lineups. Call value()/strength() BEFORE add() for a game."""

    def __init__(self, repl=REPL, star=0.0):
        self.repl = repl
        self.star = star          # extra weight on value above STAR_LINE (stars matter more?)
        self.player = defaultdict(lambda: deque(maxlen=LAST_GAMES))   # (min, gmsc)
        self.team = defaultdict(lambda: deque(maxlen=ROTATION))       # sets of player ids
        self.team_season = {}
        self.last_team = {}

    def value(self, pid):
        h = self.player.get(pid)
        if not h:
            return 0.0
        mins = sum(m for m, _ in h) / len(h)
        gs = sum(g for _, g in h) / len(h)
        v = gs - self.repl * mins
        return v + self.star * max(v - STAR_LINE, 0.0)

    def rotation(self, team):
        """Players who played for this team in its last 10 games and haven't since
        played for another team (so traded players drop off)."""
        if not self.team[team]:
            return set()
        return {p for p in set().union(*self.team[team]) if self.last_team.get(p) == team}

    def baseline(self, team):
        hist = self.team[team]
        if len(hist) < 3:
            return None
        rot = self.rotation(team)
        return sum(sum(self.value(p) for p in lineup if p in rot) for lineup in hist) / len(hist)

    def strength(self, team, available):
        """available: {player_id: chance he plays (0-1)} for this team's rotation."""
        return sum(self.value(p) * available.get(p, 0.0) for p in self.rotation(team))

    def usual_chance(self, team, pid):
        """With no injury news a player counts by how often he played in the team's
        last 10 games. That makes 'no news' line up exactly with the team's recent
        baseline, so only the injury report moves the line."""
        hist = self.team[team]
        return sum(pid in lineup for lineup in hist) / max(len(hist), 1)

    def shortfall(self, team, available):
        b = self.baseline(team)
        return 0.0 if b is None else self.strength(team, available) - b

    def add(self, season, team, played):
        if self.team_season.get(team) != season:       # new season: fresh rotation
            self.team[team].clear()
            self.team_season[team] = season
        for pid, mins, gs in played:
            self.player[pid].append((mins, gs))
            self.last_team[pid] = team
        self.team[team].append({pid for pid, _, _ in played})


# How likely a player is to play, by ESPN injury status (anything unknown counts as playing)
PLAY_CHANCE = {"out": 0.0, "suspension": 0.0, "doubtful": 0.25, "questionable": 0.5,
               "day-to-day": 0.6, "probable": 0.9, "available": 1.0}


def shortfalls_all(games, box=None, injuries=None, repl=REPL, star=None):
    """{game_id: (home shortfall, away shortfall)} for every game.
    Played games use who actually played. Unplayed games use the current injury
    report: each rotation player counts by his chance to play."""
    box = box if box is not None else load_box()
    tr = Tracker(repl, STAR if star is None else star)
    out, pending = {}, []
    for g in games:
        if g["completed"]:
            if g["id"] not in box:
                continue
            b = box[g["id"]]
            av = {s: {pid: 1.0 for pid, _, _ in b.get(g[s], [])} for s in ("home", "away")}
            out[g["id"]] = (tr.shortfall(g["home"], av["home"]), tr.shortfall(g["away"], av["away"]))
            for s in ("home", "away"):
                tr.add(g["season"], g[s], b.get(g[s], []))
        else:
            pending.append(g)
    chance = {}
    for r in (injuries or []):
        chance[r["player_id"]] = PLAY_CHANCE.get((r["status"] or "").strip().lower(), 1.0)
    missing = {}
    for g in pending:
        sides = []
        for s in ("home", "away"):
            rot = tr.rotation(g[s])
            av = {p: min(chance.get(p, 1.0), tr.usual_chance(g[s], p)) for p in rot}
            sides.append(tr.shortfall(g[s], av))
            # only players on the injury report, with the value they take away vs. a normal night
            missing[(g["id"], s)] = sorted(
                ((tr.value(p) * (tr.usual_chance(g[s], p) - av[p]), p, chance[p]) for p in rot
                 if p in chance and av[p] < tr.usual_chance(g[s], p)), reverse=True)
        out[g["id"]] = tuple(sides)
    return out, missing, tr


def roster_priors(games, box=None, repl=REPL, first_games=3, top=8):
    """{season: {team: roster value minus league average}} at the start of each season.
    Roster = players who appear for the team in its first few games (a stand-in for the
    opening-night roster, which isn't in the historical data). Each player's value is
    from his last 20 games before the season, wherever he played; rookies count as 0."""
    box = box if box is not None else load_box()
    tr = Tracker(repl)
    out, season, roster, seen = {}, None, {}, {}
    def close(season):
        if season is None or not roster:
            return
        vals = {t: sum(sorted((max(v, 0) for v in roster[t].values()), reverse=True)[:top]) for t in roster}
        avg = sum(vals.values()) / len(vals)
        out[season] = {t: v - avg for t, v in vals.items()}
    for g in games:
        if g["season"] != season:
            close(season)
            season, roster, seen = g["season"], {}, {}
            frozen = {pid: tr.value(pid) for pid in tr.player}     # values as of season start
        if not g["completed"] or g["id"] not in box:
            continue
        b = box[g["id"]]
        for s in ("home", "away"):
            t = g[s]
            if seen.get(t, 0) < first_games:
                seen[t] = seen.get(t, 0) + 1
                for pid, _, _ in b.get(t, []):
                    roster.setdefault(t, {})[pid] = frozen.get(pid, 0.0)
            tr.add(g["season"], t, b.get(t, []))
    close(season)
    return out
