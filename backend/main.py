# FastAPI server for the free agent tracker.
# Run:  uvicorn main:app --reload
# Docs: http://localhost:8000/docs

import sqlite3

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

DB = "free_agents.db"

app = FastAPI(title="NBA Free Agent Tracker")

# The React dev server runs on a different port, so the browser needs
# permission to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# The stats the UI can sort by, every one an indicator of one of the six team
# needs below -- that's the point of the leaderboard, finding players who fix a
# specific weakness. Team-context stats like net rating and pace are left out on
# purpose: they describe the lineups a player happened to share the floor with
# more than the player himself.
#
# "higher_is_better" flips the sort. For defensive rating and turnover rate the
# low numbers are the good ones.
STATS = {
    "def_rating": {"label": "Defensive Rating", "desc": "Points allowed per 100 possessions (lower is better)",  "higher_is_better": False, "unit": "",  "need": "Defense"},
    "off_rating": {"label": "Offensive Rating", "desc": "Points produced per 100 possessions",                   "higher_is_better": True,  "unit": "",  "need": "Offense"},
    "ts_pct":     {"label": "True Shooting %",  "desc": "Scoring efficiency, accounting for 3s and free throws", "higher_is_better": True,  "unit": "%", "need": "Shooting"},
    "efg_pct":    {"label": "Effective FG %",   "desc": "Field goal % with 3-pointers weighted properly",        "higher_is_better": True,  "unit": "%", "need": "Shooting"},
    "ast_pct":    {"label": "Assist %",         "desc": "Share of teammate field goals a player assisted",       "higher_is_better": True,  "unit": "%", "need": "Playmaking"},
    "ast_ratio":  {"label": "Assist Ratio",     "desc": "Assists per 100 possessions used",                      "higher_is_better": True,  "unit": "",  "need": "Playmaking"},
    "ast_to":     {"label": "Assist / Turnover","desc": "Assists divided by turnovers",                          "higher_is_better": True,  "unit": "",  "need": "Playmaking"},
    "reb_pct":    {"label": "Rebound %",        "desc": "Share of available rebounds grabbed",                   "higher_is_better": True,  "unit": "%", "need": "Rebounding"},
    "oreb_pct":   {"label": "Off. Rebound %",   "desc": "Share of available offensive rebounds grabbed",         "higher_is_better": True,  "unit": "%", "need": "Rebounding"},
    "dreb_pct":   {"label": "Def. Rebound %",   "desc": "Share of available defensive rebounds grabbed",         "higher_is_better": True,  "unit": "%", "need": "Rebounding"},
    "tm_tov_pct": {"label": "Turnover %",       "desc": "Turnovers per 100 possessions (lower is better)",       "higher_is_better": False, "unit": "%", "need": "Ball Security"},
}


# Report card categories. Each one pairs a team weakness with the individual
# stat a free agent would need to be good at to help fix it.
CATEGORIES = [
    {"key": "defense",    "label": "Defense",       "team_stat": "def_rating", "player_stat": "def_rating", "fix": "defenders who hold opponents to fewer points"},
    {"key": "offense",    "label": "Offense",       "team_stat": "off_rating", "player_stat": "off_rating", "fix": "players whose offense produces more points"},
    {"key": "shooting",   "label": "Shooting",      "team_stat": "ts_pct",     "player_stat": "ts_pct",     "fix": "efficient scorers"},
    {"key": "playmaking", "label": "Playmaking",    "team_stat": "ast_pct",    "player_stat": "ast_pct",    "fix": "passers who create for others"},
    {"key": "rebounding", "label": "Rebounding",    "team_stat": "reb_pct",    "player_stat": "reb_pct",    "fix": "rebounders"},
    {"key": "ball_care",  "label": "Ball Security", "team_stat": "tm_tov_pct", "player_stat": "tm_tov_pct", "fix": "low-turnover players"},
]

# A full game is 240 team minutes: roughly one center, two forwards, two guards.
# Anything a team returns below this is a hole in the depth chart.
TARGET_MINUTES = {"C": 48, "F": 96, "G": 96}

# A hole only counts if it is worth about a rotation player. Without this, a
# team two minutes short at one spot looks like it has a positional need and
# every recommendation gets funnelled into that position.
MIN_GAP = 10

# What position fit is worth when the spot was already covered. Neutral, not
# zero -- see the scoring note in team_moves.
POS_FLOOR = 0.4

# Fit score standing in for minutes a team loses and never replaces. They go to
# a bench player or a rookie, not to nobody, so the right comparison is a weak
# fit rather than an average one.
REPLACEMENT = 40

# Landing a top-25 player is a win whatever the depth chart looked like, and the
# six fit categories can't see that -- a defensive specialist and a superstar
# can rank alike in any one of them. All-Stars get a flat bump and never grade
# below an A, in either direction: losing one has to hurt as much as adding one
# helps, or the net comparison would be lopsided.
STAR_BONUS = 20
A_GRADE = 78

# For comparing letter grades to each other.
GRADE_ORDER = {"F": 1, "D": 2, "C": 3, "B": 4, "A": 5}


def _article(grade):
    """'an A' / 'a B' -- for grades dropped into the write-up."""
    return f"{'an' if grade in ('A', 'F') else 'a'} {grade}"

POSITION_NAMES = {"C": "Center", "F": "Forward", "G": "Guard"}


@app.get("/api/stats")
def list_stats():
    """The stats the UI can rank by, for building the dropdown."""
    return [{"key": k, **v} for k, v in STATS.items()]


@app.get("/api/teams")
def list_teams():
    """All 30 teams, for the report card dropdown."""
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        """
        SELECT team_id, team_name, abbr, w, l, net_rating
        FROM team_stats
        ORDER BY team_name
        """
    ).fetchall()
    con.close()
    return [dict(r) for r in rows]


@app.get("/api/leaders")
def leaders(
    stat: str = "ts_pct",
    limit: int = 10,
    min_gp: int = 20,
    min_mpg: float = 10.0,
    fa_type: str = "all",
    signed: str = "all",
):
    """Top free agents in one advanced stat."""
    if stat not in STATS:
        raise HTTPException(400, f"Unknown stat '{stat}'")
    if fa_type not in ("all", "UFA", "RFA"):
        raise HTTPException(400, "fa_type must be all, UFA, or RFA")
    if signed not in ("all", "signed", "unsigned"):
        raise HTTPException(400, "signed must be all, signed, or unsigned")

    # `stat` is safe to interpolate because it was just checked against STATS.
    # Everything else is a bound parameter.
    order = "DESC" if STATS[stat]["higher_is_better"] else "ASC"
    sql = f"""
        SELECT f.player_id, f.player_name, f.position, f.age, f.fa_type,
               f.old_team, f.new_team, f.is_signed, f.news,
               f.ppg, f.rpg, f.apg,
               s.team, s.gp, s.min, s.{stat} AS value,
               s.ts_pct, s.all_star
        FROM free_agents f
        JOIN player_stats s ON s.player_id = f.player_id
        WHERE s.gp >= ? AND s.min >= ?
          AND (? = 'all' OR f.fa_type = ?)
          AND (? = 'all' OR f.is_signed = (? = 'signed'))
        ORDER BY value {order}
        LIMIT ?
    """

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        sql, (min_gp, min_mpg, fa_type, fa_type, signed, signed, limit)
    ).fetchall()
    con.close()

    return {
        "stat": {"key": stat, **STATS[stat]},
        "count": len(rows),
        "players": [dict(r) for r in rows],
    }


@app.get("/api/team/{abbr}/report")
def team_report(
    abbr: str,
    signed: str = "unsigned",
    per_category: int = 3,
    min_gp: int = 20,
    min_mpg: float = 10.0,
):
    """Report card for one team: grades, depth chart holes, and free agent fits."""
    if signed not in ("all", "signed", "unsigned"):
        raise HTTPException(400, "signed must be all, signed, or unsigned")

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    team = con.execute(
        "SELECT * FROM team_stats WHERE abbr = ?", (abbr.upper(),)
    ).fetchone()
    if team is None:
        con.close()
        raise HTTPException(404, f"No team with abbreviation '{abbr}'")
    team = dict(team)

    # --- Grades. Rank 1 is best in the league, 30 is worst. ---
    grades = []
    for c in CATEGORIES:
        rank = team[c["team_stat"] + "_rank"]
        grades.append(
            {
                "key": c["key"],
                "label": c["label"],
                "value": team[c["team_stat"]],
                "rank": rank,
                "grade": "A" if rank <= 6 else "B" if rank <= 12 else "C" if rank <= 18 else "D" if rank <= 24 else "F",
                "stat_label": STATS[c["player_stat"]]["label"],
            }
        )

    # --- Depth chart, built from the upcoming-season roster so that offseason
    # trades are already accounted for. ---
    current = con.execute(
        """
        SELECT r.player_id, r.position, p.min
        FROM roster r
        JOIN player_stats p ON p.player_id = r.player_id
        WHERE r.team = ?
        """,
        (abbr.upper(),),
    ).fetchall()

    # A player listed "F-C" really does cover both spots, so split his minutes
    # across them rather than dumping all of it on the first letter. Splitting
    # instead of double counting keeps the roster total honest.
    retained = {"C": 0.0, "F": 0.0, "G": 0.0}
    for row in current:
        spots = [c for c in "CFG" if c in row["position"]]
        for spot in spots:
            retained[spot] += row["min"] / len(spots)

    # Who left: anyone on last season's roster who isn't on this one. That
    # catches trades as well as free agents walking.
    gone = con.execute(
        """
        SELECT rp.position, p.min
        FROM roster_prev rp
        JOIN player_stats p ON p.player_id = rp.player_id
        WHERE rp.team = ?
          AND rp.player_id NOT IN (SELECT player_id FROM roster WHERE team = ?)
        """,
        (abbr.upper(), abbr.upper()),
    ).fetchall()

    departing = {"C": 0.0, "F": 0.0, "G": 0.0}
    for row in gone:
        spots = [c for c in "CFG" if c in row["position"]]
        for spot in spots:
            departing[spot] += row["min"] / len(spots)

    depth = []
    for pos, target in TARGET_MINUTES.items():
        depth.append(
            {
                "pos": pos,
                "pos_name": POSITION_NAMES[pos],
                "retained": round(retained[pos], 1),
                "departing": round(departing[pos], 1),
                "target": target,
                # Positive gap = minutes the team still has to fill.
                "gap": round(target - retained[pos], 1),
            }
        )
    depth.sort(key=lambda d: d["gap"], reverse=True)

    # Positions with a real hole. If the depth chart is basically full, don't
    # force-fit the recommendations into one spot -- open it up to everyone
    # and let the team take the best player available.
    needed = [d["pos"] for d in depth if d["gap"] >= MIN_GAP]
    has_positional_need = len(needed) > 0
    if not has_positional_need:
        needed = ["C", "F", "G"]

    # --- Recommendations. Worst grades first, filtered to needed positions. ---
    weak = sorted(grades, key=lambda g: g["rank"], reverse=True)[:3]

    recommendations = []
    for g in weak:
        stat = next(c for c in CATEGORIES if c["key"] == g["key"])["player_stat"]
        order = "DESC" if STATS[stat]["higher_is_better"] else "ASC"
        # Match on the whole position string, not just the first letter: an
        # "F-C" fills a center hole just as well as a listed "C" does.
        eligible = " OR ".join("INSTR(f.position, ?) > 0" for _ in needed)

        # `stat` and `order` come from CATEGORIES/STATS, never user input.
        rows = con.execute(
            f"""
            SELECT f.player_id, f.player_name, f.position, f.age, f.fa_type,
                   f.old_team, f.new_team, f.is_signed, f.ppg, f.rpg, f.apg,
                   s.gp, s.min, s.{stat} AS value
            FROM free_agents f
            JOIN player_stats s ON s.player_id = f.player_id
            WHERE s.gp >= ? AND s.min >= ?
              AND ({eligible})
              AND (? = 'all' OR f.is_signed = (? = 'signed'))
              AND f.old_team != ?
            ORDER BY value {order}
            LIMIT ?
            """,
            (min_gp, min_mpg, *needed, signed, signed, abbr.upper(), per_category),
        ).fetchall()

        players = []
        for r in rows:
            p = dict(r)
            spots = [c for c in "CFG" if c in p["position"]]
            p["pos_name"] = " / ".join(POSITION_NAMES[s] for s in spots)
            # Which of the team's holes this player is being suggested for.
            p["fills"] = [POSITION_NAMES[s] for s in spots if s in needed]
            players.append(p)

        recommendations.append(
            {
                "category": g["label"],
                "grade": g["grade"],
                "rank": g["rank"],
                "stat_label": g["stat_label"],
                "why": f"{team['team_name']} rank {g['rank']} of 30 in {g['label'].lower()}. Target {next(c for c in CATEGORIES if c['key'] == g['key'])['fix']}.",
                "players": players,
            }
        )

    con.close()

    return {
        "team": team,
        "grades": grades,
        "depth": depth,
        "has_positional_need": has_positional_need,
        "needed_positions": [POSITION_NAMES.get(p, p) for p in needed],
        "recommendations": recommendations,
    }


@app.get("/api/team/{abbr}/moves")
def team_moves(abbr: str, min_gp: int = 20, min_mpg: float = 10.0):
    """Grades what a team has actually done in free agency so far."""
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    team = con.execute(
        "SELECT * FROM team_stats WHERE abbr = ?", (abbr.upper(),)
    ).fetchone()
    if team is None:
        con.close()
        raise HTTPException(404, f"No team with abbreviation '{abbr}'")
    team = dict(team)
    abbr = abbr.upper()

    # How badly the team needs each category. Rank 1 is best in the league, so
    # 30 becomes a need of 1.0 and 1 becomes 0.0.
    needs = {}
    for c in CATEGORIES:
        needs[c["key"]] = (team[c["team_stat"] + "_rank"] - 1) / 29

    # The free agent pool, used to rank each signing against its peers -- the
    # "14th of 149 free agents in turnover rate" number.
    pool = con.execute(
        """
        SELECT f.player_id, s.off_rating, s.def_rating, s.ts_pct,
               s.ast_pct, s.reb_pct, s.tm_tov_pct
        FROM free_agents f
        JOIN player_stats s ON s.player_id = f.player_id
        WHERE s.gp >= ? AND s.min >= ?
        """,
        (min_gp, min_mpg),
    ).fetchall()
    pool = [dict(r) for r in pool]

    # The hole at each position *before* free agency. Start from the upcoming
    # roster (so offseason trades count) and take out anyone this team signed
    # or re-signed as a free agent. Judging against this is fair to re-signings,
    # who would otherwise look like they filled nothing because they are
    # already on the roster.
    locked = con.execute(
        """
        SELECT r.position, p.min
        FROM roster r
        JOIN player_stats p ON p.player_id = r.player_id
        LEFT JOIN free_agents f
               ON f.player_id = r.player_id AND f.signed_with = r.team
        WHERE r.team = ? AND f.player_id IS NULL
        """,
        (abbr,),
    ).fetchall()

    # Same even split across listed positions as the depth chart uses.
    supply = {"C": 0.0, "F": 0.0, "G": 0.0}
    for row in locked:
        spots = [c for c in "CFG" if c in row["position"]]
        for spot in spots:
            supply[spot] += row["min"] / len(spots)

    holes = {}
    for pos, target in TARGET_MINUTES.items():
        holes[pos] = round(target - supply[pos], 1)

    # Everyone this team added or kept, official or reported.
    signings = con.execute(
        """
        SELECT f.player_id, f.player_name, f.position, f.age, f.fa_type,
               f.old_team, f.is_signed, f.is_reported, f.news,
               f.ppg, f.rpg, f.apg,
               s.gp, s.min, s.off_rating, s.def_rating, s.ts_pct,
               s.ast_pct, s.reb_pct, s.tm_tov_pct, s.all_star
        FROM free_agents f
        JOIN player_stats s ON s.player_id = f.player_id
        WHERE f.signed_with = ? AND s.gp >= ? AND s.min >= ?
          -- Sign-and-trades appear on the free agent tracker AND in the trade
          -- log. They cost assets, so they belong to the trades page; without
          -- this they'd be counted as an arrival twice.
          AND f.player_id NOT IN (SELECT player_id FROM trades WHERE to_team = ?)
        ORDER BY s.min DESC
        """,
        (abbr, min_gp, min_mpg, abbr),
    ).fetchall()

    # Who they lost: anyone on last season's roster who is gone now, so a trade
    # shows up alongside a free agent walking -- often the trade is what created
    # the hole. `now_with` is their current team, if they landed anywhere.
    leavers = con.execute(
        """
        SELECT rp.player_id, rp.player_name, rp.position, s.gp, s.min,
               s.off_rating, s.def_rating, s.ts_pct, s.ast_pct, s.reb_pct,
               s.tm_tov_pct, s.all_star,
               f.player_id AS was_fa, f.signed_with,
               (SELECT team FROM roster WHERE player_id = rp.player_id) AS now_with
        FROM roster_prev rp
        JOIN player_stats s ON s.player_id = rp.player_id
        LEFT JOIN free_agents f ON f.player_id = rp.player_id
        WHERE rp.team = ?
          AND rp.player_id NOT IN (SELECT player_id FROM roster WHERE team = ?)
          AND s.gp >= ? AND s.min >= ?
        ORDER BY s.min DESC
        """,
        (abbr, abbr, min_gp, min_mpg),
    ).fetchall()
    con.close()

    # Arrivals and departures are scored in the same pass, so the combined
    # offseason view can compare what came in against what went out.
    moves, departures = [], []
    for row, is_departure in (
        [(r, False) for r in signings] + [(r, True) for r in leavers]
    ):
        p = dict(row)
        # Every spot this player is listed at. A "F-C" signing plugs a center
        # hole, so credit him for the biggest one he can actually cover.
        spots = [c for c in "CFG" if c in p["position"]]
        pos = max(spots, key=lambda s: holes.get(s, 0))

        # Rank the player in each category against the free agent pool, then
        # weight those ranks by how badly the team needed that category.
        fits = []
        weighted, total_weight = 0.0, 0.0
        for c in CATEGORIES:
            stat = c["player_stat"]
            better = [x for x in pool if (
                x[stat] > p[stat] if STATS[stat]["higher_is_better"] else x[stat] < p[stat]
            )]
            rank = len(better) + 1
            percentile = 1 - (rank - 1) / max(len(pool) - 1, 1)

            weighted += needs[c["key"]] * percentile
            total_weight += needs[c["key"]]
            fits.append(
                {
                    "category": c["label"],
                    "team_rank": team[c["team_stat"] + "_rank"],
                    "player_rank": rank,
                    "pool_size": len(pool),
                    "value": p[stat],
                    "stat_label": STATS[stat]["label"],
                    "need": round(needs[c["key"]], 3),
                    "score": round(needs[c["key"]] * percentile, 3),
                }
            )

        fits.sort(key=lambda f: f["score"], reverse=True)

        # Weight the single best match heavily. A specialist who is elite at
        # the one thing a team is worst at is a good signing even if he does
        # nothing else -- straight averaging across all six categories buries
        # that, especially for a bad team that needs everything.
        #
        # Measure that best match against the team's own biggest need. Without
        # this, "need x percentile" caps a perfect signing at the team's need
        # level, so a league-best defender joining a merely-19th-ranked defense
        # could never score well. The floor stops a team that is good at
        # everything from dividing by almost zero.
        best_fit = fits[0]["score"] / max(max(needs.values()), 0.34)
        average_fit = weighted / total_weight if total_weight else 0.5
        need_fit = min(0.65 * best_fit + 0.35 * average_fit, 1.0)

        # Credit for filling a thin spot, capped so it can't carry a bad signing.
        # Scaled from POS_FLOOR rather than 0: signing into a position that was
        # already covered earns no bonus, but it isn't a bad move either, and
        # zeroing a quarter of the score made it arithmetically impossible for
        # such a signing to grade A however well it fit the team's needs.
        hole_share = min(max(holes.get(pos, 0), 0) / TARGET_MINUTES.get(pos, 96), 1)
        pos_fit = POS_FLOOR + (1 - POS_FLOOR) * hole_share
        score = round(100 * (0.75 * need_fit + 0.25 * pos_fit))
        if p["all_star"]:
            score = min(100, max(score + STAR_BONUS, A_GRADE))

        entry = {
            **p,
            "pos": pos,
            # Full listed position, plus the specific hole he is credited for.
            "pos_name": " / ".join(POSITION_NAMES[s] for s in spots),
            "fills_name": POSITION_NAMES[pos],
            "score": score,
            "grade": "A" if score >= 78 else "B" if score >= 64 else "C" if score >= 50 else "D" if score >= 36 else "F",
            # The two categories where this player helps the team most.
            "helps": fits[:2],
        }

        if is_departure:
            entry["how"] = "Free agency" if p["was_fa"] else "Trade or release"
            entry["to"] = p["now_with"] or p["signed_with"] or ""
            departures.append(entry)
        else:
            entry["multi_pos"] = len(spots) > 1
            entry["kind"] = "Re-signed" if p["old_team"] == abbr else "Signed"
            entry["status"] = "Reported" if p["is_reported"] else "Official"
            entry["need_fit"] = round(need_fit, 3)
            entry["pos_fit"] = round(pos_fit, 3)
            entry["pos_hole"] = holes.get(pos, 0)
            moves.append(entry)

    overall = round(sum(m["score"] for m in moves) / len(moves)) if moves else None

    return {
        "team": team,
        "holes": [
            {"pos": k, "pos_name": POSITION_NAMES[k], "hole": v,
             "target": TARGET_MINUTES[k]}
            for k, v in holes.items()
        ],
        "moves": moves,
        "departures": departures,
        "overall_score": overall,
        "overall_grade": (
            None if overall is None else
            "A" if overall >= 78 else "B" if overall >= 64 else
            "C" if overall >= 50 else "D" if overall >= 36 else "F"
        ),
    }


@app.get("/api/team/{abbr}/trades")
def team_trades(abbr: str, min_gp: int = 20, min_mpg: float = 10.0):
    """Grades a team's offseason trades, both sides of each deal."""
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    team = con.execute(
        "SELECT * FROM team_stats WHERE abbr = ?", (abbr.upper(),)
    ).fetchone()
    if team is None:
        con.close()
        raise HTTPException(404, f"No team with abbreviation '{abbr}'")
    team = dict(team)
    abbr = abbr.upper()

    needs = {}
    for c in CATEGORIES:
        needs[c["key"]] = (team[c["team_stat"] + "_rank"] - 1) / 29

    pool = con.execute(
        """
        SELECT f.player_id, s.off_rating, s.def_rating, s.ts_pct,
               s.ast_pct, s.reb_pct, s.tm_tov_pct
        FROM free_agents f
        JOIN player_stats s ON s.player_id = f.player_id
        WHERE s.gp >= ? AND s.min >= ?
        """,
        (min_gp, min_mpg),
    ).fetchall()
    pool = [dict(r) for r in pool]

    # Holes as of the end of last season, before any offseason move. A trade
    # usually happens before free agency, and in a swap like Claxton out /
    # Randle in the outgoing player was still on the roster at the time.
    before = con.execute(
        """
        SELECT rp.position, p.min
        FROM roster_prev rp
        JOIN player_stats p ON p.player_id = rp.player_id
        WHERE rp.team = ?
        """,
        (abbr,),
    ).fetchall()

    supply = {"C": 0.0, "F": 0.0, "G": 0.0}
    for row in before:
        spots = [c for c in "CFG" if c in row["position"]]
        for spot in spots:
            supply[spot] += row["min"] / len(spots)

    holes = {}
    for pos, target in TARGET_MINUTES.items():
        holes[pos] = round(target - supply[pos], 1)

    # Everyone this team moved, in either direction.
    rows = con.execute(
        """
        SELECT t.player_id, t.player_name, t.position, t.to_team, t.from_team,
               t.trade_date, t.is_draft_rights,
               s.gp, s.min, s.off_rating, s.def_rating, s.ts_pct,
               s.ast_pct, s.reb_pct, s.tm_tov_pct, s.all_star
        FROM trades t
        LEFT JOIN player_stats s ON s.player_id = t.player_id
        WHERE t.to_team = ? OR t.from_team = ?
        ORDER BY t.trade_date DESC, t.player_name
        """,
        (abbr, abbr),
    ).fetchall()
    con.close()

    # Score both sides the same way, so "did we get a better fit than we gave
    # up" is an apples-to-apples comparison.
    scored = []
    for row in rows:
        p = dict(row)
        p["direction"] = "in" if p["to_team"] == abbr else "out"
        p["other_team"] = p["from_team"] if p["direction"] == "in" else p["to_team"]
        spots = [c for c in "CFG" if c in p["position"]]
        p["pos_name"] = " / ".join(POSITION_NAMES[s] for s in spots)

        # Draft rights and anyone short of the minutes filter can't be scored.
        if p["min"] is None or p["gp"] < min_gp or p["min"] < min_mpg:
            p["score"] = None
            p["grade"] = None
            p["helps"] = []
            p["unscored"] = (
                "Draft pick" if p["is_draft_rights"]
                else "No 2025-26 minutes" if p["min"] is None
                else "Below the minutes filter"
            )
            scored.append(p)
            continue
        p["unscored"] = None

        fits = []
        weighted, total_weight = 0.0, 0.0
        for c in CATEGORIES:
            stat = c["player_stat"]
            better = [x for x in pool if (
                x[stat] > p[stat] if STATS[stat]["higher_is_better"] else x[stat] < p[stat]
            )]
            rank = len(better) + 1
            percentile = 1 - (rank - 1) / max(len(pool) - 1, 1)
            weighted += needs[c["key"]] * percentile
            total_weight += needs[c["key"]]
            fits.append(
                {
                    "category": c["label"],
                    "team_rank": team[c["team_stat"] + "_rank"],
                    "player_rank": rank,
                    "pool_size": len(pool),
                    "value": p[stat],
                    "stat_label": STATS[stat]["label"],
                    "score": round(needs[c["key"]] * percentile, 3),
                }
            )
        fits.sort(key=lambda f: f["score"], reverse=True)

        pos = max(spots, key=lambda s: holes.get(s, 0))
        best_fit = fits[0]["score"] / max(max(needs.values()), 0.34)
        average_fit = weighted / total_weight if total_weight else 0.5
        need_fit = min(0.65 * best_fit + 0.35 * average_fit, 1.0)
        hole_share = min(max(holes.get(pos, 0), 0) / TARGET_MINUTES[pos], 1)
        pos_fit = POS_FLOOR + (1 - POS_FLOOR) * hole_share

        p["score"] = round(100 * (0.75 * need_fit + 0.25 * pos_fit))
        if p["all_star"]:
            p["score"] = min(100, max(p["score"] + STAR_BONUS, A_GRADE))
        p["grade"] = "A" if p["score"] >= 78 else "B" if p["score"] >= 64 else "C" if p["score"] >= 50 else "D" if p["score"] >= 36 else "F"
        p["fills_name"] = POSITION_NAMES[pos]
        p["pos_hole"] = holes.get(pos, 0)
        p["helps"] = fits[:2]
        scored.append(p)

    # One entry per deal, keyed by the date it was finalised.
    deals = []
    for date in sorted({p["trade_date"] for p in scored}, reverse=True):
        got = [p for p in scored if p["trade_date"] == date and p["direction"] == "in"]
        gave = [p for p in scored if p["trade_date"] == date and p["direction"] == "out"]

        in_scored = [p for p in got if p["score"] is not None]
        out_scored = [p for p in gave if p["score"] is not None]

        # Weight by minutes, so a 33-minute starter counts for more than a
        # 12-minute bench piece. A flat average would say a team that turned
        # one star into four rotation players came out behind on every count.
        if in_scored:
            avg_in = (sum(p["score"] * p["min"] for p in in_scored)
                      / sum(p["min"] for p in in_scored))
            # Nothing gradeable going out -- a pure pick trade -- so compare
            # against a neutral 50 rather than nothing.
            avg_out = (
                sum(p["score"] * p["min"] for p in out_scored)
                / sum(p["min"] for p in out_scored)
                if out_scored else 50
            )
            net = round(avg_in - avg_out)
        else:
            avg_in = avg_out = None
            net = None

        deals.append(
            {
                "date": date,
                "partners": sorted({p["other_team"] for p in got + gave}),
                "got": got,
                "gave": gave,
                "avg_in": round(avg_in) if avg_in is not None else None,
                "avg_out": round(avg_out) if avg_out is not None else None,
                "net": net,
                "grade": (
                    None if net is None else
                    "A" if net >= 12 else "B" if net >= 4 else
                    "C" if net >= -4 else "D" if net >= -12 else "F"
                ),
                "min_in": round(sum(p["min"] for p in got if p["min"]), 1),
                "min_out": round(sum(p["min"] for p in gave if p["min"]), 1),
            }
        )

    rated = [d["net"] for d in deals if d["net"] is not None]
    overall = round(sum(rated) / len(rated)) if rated else None

    return {
        "team": team,
        "holes": [
            {"pos": k, "pos_name": POSITION_NAMES[k], "hole": v,
             "target": TARGET_MINUTES[k]}
            for k, v in holes.items()
        ],
        "deals": deals,
        "overall_net": overall,
        "overall_grade": (
            None if overall is None else
            "A" if overall >= 12 else "B" if overall >= 4 else
            "C" if overall >= -4 else "D" if overall >= -12 else "F"
        ),
    }


@app.get("/api/team/{abbr}/offseason")
def team_offseason(abbr: str, min_gp: int = 20, min_mpg: float = 10.0):
    """One grade for the whole offseason: signings and trades together."""
    # Both of these already score players the same way, so combining them is
    # just bookkeeping -- no separate scoring pass.
    signings = team_moves(abbr, min_gp=min_gp, min_mpg=min_mpg)
    trades = team_trades(abbr, min_gp=min_gp, min_mpg=min_mpg)
    team = signings["team"]

    # Everything genuinely new: free agent additions plus trade acquisitions.
    # A player is one or the other, never both, so there's no double counting.
    #
    # Re-signings are deliberately left out of both sides. The player was on the
    # roster before and is on it now, so counting him as an arrival with no
    # matching departure would inflate a team's minutes gained for standing
    # still. They're reported separately as retentions.
    arrivals = [m for m in signings["moves"] if m["kind"] != "Re-signed"]
    retained = [m for m in signings["moves"] if m["kind"] == "Re-signed"]
    for deal in trades["deals"]:
        for p in deal["got"]:
            if p["score"] is not None:
                arrivals.append({**p, "kind": "Trade", "source": p["other_team"]})
    for a in arrivals:
        a.setdefault("source", a.get("old_team", ""))

    # Departures already cover both routes out -- free agency and trades --
    # because they're derived from last season's roster minus this one's.
    exits = [d for d in signings["departures"] if d["score"] is not None]

    min_in = sum(p["min"] for p in arrivals)
    min_out = sum(p["min"] for p in exits)
    fit_in = sum(p["score"] * p["min"] for p in arrivals) / min_in if arrivals else None
    fit_out = sum(p["score"] * p["min"] for p in exits) / min_out if exits else None

    # The two sides almost never involve the same number of minutes, and that
    # gap is not free. Both are compared against the larger of the two, with the
    # shortfall priced rather than ignored:
    #
    #   - Minutes lost and never replaced fall to a bench player or a rookie, so
    #     the unfilled part of the incoming side scores REPLACEMENT.
    #   - Minutes added beyond what left displace someone already in the
    #     rotation, not a scrub, so the unfilled part of the outgoing side
    #     scores an average 50.
    #
    # This generalises what used to be two special cases for an empty side, and
    # gives the same answer when one side really is empty. Comparing the raw
    # per-minute averages made shedding minutes pure profit: Brooklyn dropped
    # 82 minutes of 55-fit, added 65 minutes of 67-fit, and graded an A on the
    # strength of the 17 minutes it simply left uncovered.
    basis = max(min_in, min_out)
    if (fit_in is None and fit_out is None) or basis <= 0:
        net = None
    else:
        eff_in = ((fit_in * min_in + REPLACEMENT * (basis - min_in)) / basis
                  if fit_in is not None else REPLACEMENT)
        eff_out = ((fit_out * min_out + 50 * (basis - min_out)) / basis
                   if fit_out is not None else 50)
        net = round(eff_in - eff_out)

    grade = (
        None if net is None else
        "A" if net >= 12 else "B" if net >= 4 else
        "C" if net >= -4 else "D" if net >= -12 else "F"
    )

    # This grade is billed as the signings and trades grades combined, so it
    # cannot outrank both of them. The net measures how much the roster's fit
    # improved, which is a different question from how good the moves were, and
    # on its own scale a team could shed enough bad fits to grade A on a summer
    # of B and C moves -- Brooklyn read B signings, B trades, A overall. The net
    # is still returned, so an improvement built on middling moves stays visible
    # in the write-up.
    components = [g for g in (signings["overall_grade"], trades["overall_grade"]) if g]
    capped_from = None
    if grade and components:
        best = max(components, key=GRADE_ORDER.get)
        if GRADE_ORDER[grade] > GRADE_ORDER[best]:
            capped_from, grade = grade, best

    arrivals.sort(key=lambda p: p["score"] * p["min"], reverse=True)
    exits.sort(key=lambda p: p["score"] * p["min"], reverse=True)

    # --- The write-up. Every clause below is pulled from the numbers above. ---
    worst = sorted(
        [{"label": c["label"], "rank": team[c["team_stat"] + "_rank"]} for c in CATEGORIES],
        key=lambda g: g["rank"], reverse=True,
    )
    holes = [h for h in signings["holes"] if h["hole"] >= MIN_GAP]

    lines = []
    lines.append(
        f"{team['team_name']} went {team['w']}-{team['l']} last season and came into "
        f"the offseason ranked {worst[0]['rank']} of 30 in {worst[0]['label'].lower()} "
        f"and {worst[1]['rank']} in {worst[1]['label'].lower()}"
        + (", with the depth chart short at "
           + (" and ".join([", ".join(h["pos_name"].lower() for h in holes[:-1]),
                            holes[-1]["pos_name"].lower()])
              if len(holes) > 1 else holes[0]["pos_name"].lower())
           + "." if holes
           else ", with no real hole in the depth chart.")
    )

    if arrivals:
        best = arrivals[0]
        how = (f"traded from {best['source']}" if best["kind"] == "Trade"
               else f"signed from {best['source']}" if best["source"]
               else "signed")
        credential = (
            f"ranks {best['helps'][0]['player_rank']} of "
            f"{best['helps'][0]['pool_size']} free agents in "
            f"{best['helps'][0]['category'].lower()} — where the team ranked "
            f"{best['helps'][0]['team_rank']} of 30."
        )
        if len(arrivals) == 1:
            lines.append(
                f"Their only new rotation player is {best['player_name']} "
                f"({how}, graded {best['grade']}), {round(min_in, 1)} minutes a "
                f"game last season, who {credential}"
            )
        else:
            lines.append(
                f"They brought in {len(arrivals)} new rotation players, together "
                f"logging {round(min_in, 1)} minutes a game last season, led by "
                f"{best['player_name']} ({how}, graded {best['grade']}), who "
                f"{credential}"
            )
    else:
        lines.append("They added no new rotation players who clear the minutes filter.")

    if retained:
        lines.append(
            f"They also kept {'one' if len(retained) == 1 else len(retained)} "
            f"of their own free agents "
            f"({', '.join(r['player_name'] for r in retained[:3])}"
            + (", among others" if len(retained) > 3 else "") + ")."
        )

    if exits:
        worst_loss = exits[0]
        lines.append(
            f"Out the door went {len(exits)} "
            f"{'player' if len(exits) == 1 else 'players'} accounting for "
            f"{round(min_out, 1)} minutes, most notably {worst_loss['player_name']} "
            f"({worst_loss['how'].lower()}"
            + (f" to {worst_loss['to']}" if worst_loss["to"] else "") + ")."
        )
    else:
        lines.append("They lost nobody from the rotation.")

    if net is not None and fit_in is not None and fit_out is not None:
        direction = "better" if net > 0 else "worse" if net < 0 else "about the same as"
        lines.append(
            f"Per minute on the floor, what they added fits their needs {direction} "
            f"than what they lost ({round(fit_in)} against {round(fit_out)}), and they "
            + ("added " if min_in >= min_out else "shed ")
            + f"{abs(round(min_in - min_out, 1))} minutes of rotation time overall."
        )
    elif net is not None and fit_in is None:
        lines.append(
            f"With nobody new coming in, those minutes fall to bench players and "
            f"rookies, which is what the grade compares the departures against."
        )

    verdict = {
        "A": "a clear net gain — they targeted their actual weaknesses and got better players back than they gave up",
        "B": "a solid offseason: the roster fits its needs better than it did in April",
        "C": "roughly a wash — activity without much movement in how well the roster fits its problems",
        "D": "a step back on fit, though cap space or picks this data can't see may tell a different story",
        "F": "a clear downgrade in fit on the players who actually changed hands",
    }
    if grade and capped_from:
        # The improvement outran the moves. Saying "that's a clear net gain"
        # here would contradict the letter actually shown next to it.
        lines.append(
            f"That swing on its own would grade {_article(capped_from)}, but the "
            f"moves behind it didn't: nothing this offseason graded better than "
            f"{_article(grade)}, so that is where the overall sits."
        )
    elif grade:
        lines.append(f"Overall that's {verdict[grade]}.")

    # A grade built on very little churn shouldn't read like a verdict on the
    # whole roster.
    if min_in + min_out < 60:
        lines.append(
            f"Worth keeping in perspective: only {round(min_in + min_out, 1)} "
            f"minutes changed hands, so this is a quiet offseason being graded "
            f"on a small sample of moves."
        )

    return {
        "team": team,
        "grade": grade,
        "net": net,
        "fit_in": round(fit_in) if fit_in is not None else None,
        "fit_out": round(fit_out) if fit_out is not None else None,
        "min_in": round(min_in, 1),
        "min_out": round(min_out, 1),
        "arrivals": arrivals,
        "retained": retained,
        "exits": exits,
        "signings_grade": signings["overall_grade"],
        "trades_grade": trades["overall_grade"],
        "summary": " ".join(lines),
    }


@app.get("/api/player/{player_id}")
def player(player_id: int):
    """Every stat for one player."""
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    row = con.execute(
        """
        SELECT f.*, s.*
        FROM free_agents f
        JOIN player_stats s ON s.player_id = f.player_id
        WHERE f.player_id = ?
        """,
        (player_id,),
    ).fetchone()
    con.close()

    if row is None:
        raise HTTPException(404, "Player not found")
    return dict(row)
