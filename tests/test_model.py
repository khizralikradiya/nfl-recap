"""Automatic tests. Run them yourself:  python3 -m unittest discover -s tests

They use made-up games or the finished 2025 season, never live data, so a failure
means the code changed, not the scores. The nightly audit runs them too.
"""
import csv, datetime, os, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path[:0] = [ROOT, os.path.join(ROOT, "nba")]
import nfl_pregame, playoffs, predict as P, scorecard, versions
import get_injuries, nba_model, nba_players, nba_view

GAMES_25, EPA_25 = "history/games-2025.csv", "history/epa-2025.csv"


def season_2025(change=None, types=P.ALL_GAMES):
    """The 2025 season, with each raw row passed through change(row) first (None drops it)."""
    rows = list(csv.DictReader(open(GAMES_25)))
    out = [r for r in (change(dict(r)) if change else r for r in rows) if r]
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "games.csv")
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(out)
        return P.load_games(path, EPA_25, types)


class NFLPicks(unittest.TestCase):
    def test_no_peeking(self):
        """Changing Week 10+ results must not change any Week 10 pick."""
        def flip(r):
            if int(r["week"]) >= 10 and r["home_score"]:
                r["home_score"], r["away_score"] = "0", "60"
            return r
        real = {p["home"]: p["model"] for p in P.predict(season_2025(), 10)}
        faked = {p["home"]: p["model"] for p in P.predict(season_2025(flip), 10)}
        self.assertEqual(real, faked)
        later = lambda g: {p["home"]: p["model"] for p in P.predict(g, 11)}
        self.assertNotEqual(later(season_2025()), later(season_2025(flip)))    # the test can see a change

    def lock_at(self, minutes_before):
        """Rows saved when lock_picks runs this long before a game's kickoff."""
        kick = datetime.datetime(2026, 1, 4, 13, 0, tzinfo=P.ET)
        blank = lambda r: dict(r, home_score="", away_score="") if int(r["week"]) >= 18 else r
        games = [g for g in season_2025(blank) if g["week"] <= 18]
        target = next(g for g in games if g["week"] == 18)
        for g in games:
            if g["week"] == 18:
                g["gameday"], g["gametime"] = ("2026-01-04", "13:00") if g is target else ("2026-01-05", "20:00")
        class Clock(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return (kick - datetime.timedelta(minutes=minutes_before)).astimezone(tz)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(P, "PICKS_DIR", d), \
                mock.patch.object(P.datetime, "datetime", Clock):
            P.lock_picks(games)
            first = list(P.load_locks(18, full=True).values())
            P.lock_picks(games)                                   # a second run must not add or change anything
            self.assertEqual(first, list(P.load_locks(18, full=True).values()))
            return first

    def test_lock_window(self):
        self.assertEqual(self.lock_at(76), [])                    # too early
        self.assertEqual(self.lock_at(-1), [])                    # already kicked off
        saved = self.lock_at(60)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["version"], versions.current("NFL"))

    def test_real_bracket_is_followed(self):
        """With every 2025 playoff game played, Seattle has a 100% chance."""
        with mock.patch.object(P, "load_locks", lambda w, full=False: {}):
            odds = playoffs.simulate(season_2025(), sims=20)
        self.assertEqual(odds["SEA"]["sb"], 100)
        self.assertEqual(sum(v["playoff"] == 100 for v in odds.values()), 14)

    def test_qb_feed(self):
        data = {"injuries": [{"injuries": [{"status": "Out", "athlete": {"displayName": "Test Passer Jr."}},
                                           {"status": "Out", "athlete": {"displayName": "Some Receiver"}}]}]}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "r.csv")
            open(path, "w").write("position,full_name,gsis_id\nQB,Test Passer,00-1\nWR,Some Receiver,00-2\n")
            rows = nfl_pregame.qb_rows(data, 5, path)
        self.assertEqual([(r["gsis_id"], r["status"]) for r in rows], [("00-1", "Out")])


class NBAPicks(unittest.TestCase):
    def test_injury_notes(self):
        cases = {"Smith (knee) has been upgraded to probable for Tuesday's game.": "Probable",
                 "Smith (knee) has been downgraded from probable to out for Tuesday's game.": "Out",
                 "Smith (knee) won't play Tuesday against the Magic.": "Out",
                 "Smith (rest) is available for Tuesday's game after being listed as questionable.": "Available",
                 "Smith (ankle) is questionable for Tuesday's game.": "Questionable",
                 "Smith (ankle) has been downgraded to doubtful for Tuesday's game.": "Doubtful",
                 "Smith is questionable to return to Tuesday's game.": None,
                 "Smith (ankle) has been ruled out for Monday's game.": None,
                 "Smith had surgery Tuesday and is expected to play in March.": None,
                 "Smith will be re-evaluated in two weeks.": None}
        for note, want in cases.items():
            self.assertEqual(get_injuries.note_status(note, "Tuesday"), want, note)

    def games(self):
        teams = ["ATL", "BOS", "CHI", "DEN"]
        out = []
        for i in range(40):
            h, a = teams[i % 4], teams[(i + 1 + i // 4 % 3) % 4]
            out.append(dict(id=str(i), season=2025, stype=2, date=f"2024-{11 + i // 28}-{1 + i % 28:02d}", home=h, away=a,
                            home_score=100 + i % 7, away_score=101 + i % 5, completed=1, neutral=0,
                            fav=h, spread=3.0, note="", tip=None))
        return out

    def test_no_peeking(self):
        a, b = self.games(), self.games()
        for g in b[30:]:
            g["home_score"] = 160
        nba_model.run(a); nba_model.run(b)
        self.assertEqual([g["pred_margin"] for g in a[:31]], [g["pred_margin"] for g in b[:31]])

    def test_star_out_moves_line(self):
        g = self.games()
        nba_model.run(g); base = g[20]["pred_margin"]
        nba_model.run(g, short={g[20]["id"]: (-10.0, 0.0)})
        self.assertLess(g[20]["pred_margin"], base)

    def test_lock_window(self):
        now = datetime.datetime.now(nba_view.ET)
        def upcoming(i, minutes):
            return dict(id=i, date="2027-01-01", home="BOS", away="CHI", completed=0, home_prob=.6, pred_margin=2.0,
                        fav="BOS", spread=2.5, tip=now + datetime.timedelta(minutes=minutes))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(nba_view, "PICKS", os.path.join(d, "p.csv")):
            saved = nba_view.lock_picks([upcoming("early", 90), upcoming("ready", 60), upcoming("started", -5)])
        self.assertEqual(list(saved), ["ready"])
        self.assertEqual(saved["ready"]["version"], versions.current("NBA"))


class Scorecard(unittest.TestCase):
    def test_same_games(self):
        row = lambda m, v, actual: dict(model=m, vegas=v, actual=actual, model_home=m > 0, p_model=.6, p_vegas=.6)
        s = scorecard.summary([row(3, 5, 7), row(-2, 1, 4), row(4, -1, 10), row(-3, -3, 2)])
        self.assertEqual((s["n"], s["model"], s["vegas"], s["only_model"], s["only_vegas"]), (4, 2, 2, 1, 1))
        self.assertAlmostEqual(s["model_miss"], (4 + 6 + 6 + 5) / 4)

    def test_luck(self):
        self.assertEqual(scorecard.luck(5, 5), 1.0)
        self.assertAlmostEqual(scorecard.luck(4, 10), 0.1796, places=3)


class Versions(unittest.TestCase):
    def test_matched_by_time(self):
        self.assertEqual(versions.at("NBA", "2026-12-12 19:12 ET"), "1.0")
        self.assertEqual(versions.at("NFL", "2026-12-24 12:19 ET"), "3.0")
        self.assertEqual(versions.of("NFL", {"version": "9.9", "locked_at": "2026-12-24 12:19 ET"}), "9.9")

    def test_settings_match_version(self):
        for sport in versions.LOG:
            self.assertEqual(versions.fingerprint(sport), versions.SETTINGS[sport],
                             f"{sport} settings changed: add a version to versions.py, then update its fingerprint")


if __name__ == "__main__":
    unittest.main()
