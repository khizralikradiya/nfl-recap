"""Which version of the model made each pick.

Add a line whenever a change could alter a pick: new number, when it went live (ET),
what changed. New picks are stamped with the version; older ones are matched by the time
they locked. tests/ fails if the settings change but no version was added
(python3 versions.py prints the new fingerprints).
"""
import hashlib, json, os, sys

LOG = {
    "NFL": [
        ("1.0", "2026-12-04 00:00", "Ratings from point margins"),
        ("2.0", "2026-12-08 18:09", "Added EPA (garbage time left out) and the backup-QB penalty"),
        ("3.0", "2026-12-12 21:27", "Added non-QB injuries and the 50/50 blend with Elo"),
        ("3.1", "2026-12-29 13:51", "Picks lock about 75 minutes before kickoff, after a last QB check; playoffs covered"),
    ],
    "NBA": [
        ("1.0", "2026-12-12 00:00", "Elo ratings with home court and back-to-backs"),
        ("2.0", "2026-12-12 20:03", "Added injuries; picks lock about an hour before tip-off"),
        ("3.0", "2026-12-12 21:27", "Added the roster-based season start and the blend with a margin rating"),
        ("3.1", "2026-12-29 13:51", "Injury status comes from ESPN's note when its label is out of date"),
    ],
}
# Fingerprint of the settings used by the newest version of each model
SETTINGS = {"NFL": "b006f18de8", "NBA": "3f731b04b9"}


def at(sport, locked_at):
    """The version that was live at a lock time like '2026-12-28 18:46 ET'."""
    t = locked_at[:16]
    return max((v for v in LOG[sport] if v[1] <= t), key=lambda v: v[1], default=LOG[sport][0])[0]


def of(sport, pick):
    """A saved pick's version: its stamp if it has one, else matched by lock time."""
    return pick.get("version") or at(sport, pick["locked_at"])


def current(sport):
    return LOG[sport][-1][0]


def fingerprint(sport):
    """Short code that changes if any setting behind the picks changes."""
    if sport == "NFL":
        import predict as P, nfl_elo as E, nfl_injuries as I, calibration as C
        s = [P.W_EPA, P.EPA_SCALE, P.QB_PENALTY, P.QB_RECENT, P.WT_FROM, P.WT_PTS, P.WT_GAMES, P.WT_HOME,
             E.K, E.HFA, E.CARRY, E.PER_PT, E.BLEND, I.OFF_PTS, I.DEF_PTS, sorted(I.STATUS.items()), C.SIGMA, C.RAMP]
    else:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "nba"))
        import nba_model as M, nba_players as N, nba_srs as S
        s = [sorted(M.PARAMS.items()), M.SRS_BLEND, sorted(M.SRS_SETTINGS.items()), S.HCA, N.REPL, N.LAST_GAMES,
             N.ROTATION, N.STAR, N.PMW, sorted(N.PLAY_CHANCE.items())]
    return hashlib.sha256(json.dumps(s).encode()).hexdigest()[:10]


if __name__ == "__main__":
    for sport in LOG:
        print(sport, current(sport), fingerprint(sport), "ok" if fingerprint(sport) == SETTINGS[sport] else "CHANGED: add a version")
