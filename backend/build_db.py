# Builds free_agents.db: scrapes the NBA free agent tracker, pulls player
# stats, team stats and rosters from the NBA API, and writes it all to SQLite.
# Run this before the API.
#
#   python build_db.py            (defaults to the 2026 tracker / 2025-26 season)
#   python build_db.py 2025

import json
import re
import sqlite3
import sys
import time

import pandas as pd
import requests
from nba_api.stats.endpoints import (
    commonteamroster,
    leaguedashplayerstats,
    leaguedashteamstats,
)
from nba_api.stats.static import teams

# The tracker year (2026) is the offseason; the stats season is the one that
# just ended (2025-26).
YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
# Stats come from the season that just ended; rosters from the one about to
# start, since that is the only view that includes offseason trades.
SEASON = f"{YEAR - 1}-{str(YEAR)[-2:]}"
UPCOMING = f"{YEAR}-{str(YEAR + 1)[-2:]}"
DB = "free_agents.db"

# --- 1. Scrape the free agent tracker -----------------------------------

print(f"Scraping the {YEAR} free agent tracker...")

url = f"https://www.nba.com/players/free-agent-tracker/{YEAR}"
headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
html = requests.get(url, headers=headers, timeout=30).text

# The page is server-rendered by Next.js, so the full player list is sitting
# in a __NEXT_DATA__ script tag as JSON. Much cleaner than parsing the table.
match = re.search(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S
)
if not match:
    raise SystemExit("Could not find __NEXT_DATA__ on the page; the layout changed.")

players = json.loads(match.group(1))["props"]["pageProps"]["players"]
print(f"  found {len(players)} free agents")

raw = pd.DataFrame(players)

# Team ids come back as strings like "1610612737"; map them to abbreviations.
team_abbr = {str(t["id"]): t["abbreviation"] for t in teams.get_teams()}

fa = pd.DataFrame(
    {
        "player_id": raw["playerId"],
        "player_name": raw["playerDisplayName"],
        "position": raw["position"],
        "age": raw["age"],
        "experience": raw["exp"],
        # "ufa" = unrestricted, "rfa" = restricted
        "fa_type": raw["type"].str.upper(),
        "old_team": raw["oldTeamId"].map(team_abbr).fillna(""),
        "new_team": raw["newTeamId"].map(team_abbr).fillna(""),
        # "S" = already signed somewhere, "U" = still unsigned
        "is_signed": (raw["availability"] == "S").astype(int),
        "news": raw["articleLabel"],
        "ppg": raw["PPG"],
        "rpg": raw["RPG"],
        "apg": raw["APG"],
    }
)

# NBA.com only flips a player to "signed" once the deal is official. A few
# have agreed to terms and still show as unsigned, with the destination buried
# in the news headline ("Reports: Agrees to deal with BKN"). Pick those up too,
# otherwise the moves report misses them.
abbrs = set(team_abbr.values())
signed_with = []
for news, is_signed, new_team in zip(fa["news"], fa["is_signed"], fa["new_team"]):
    if is_signed:
        signed_with.append(new_team)
        continue
    text = news.lower()
    is_deal = "agree" in text or "reach deal" in text
    is_not_deal = any(w in text for w in ("decline", "waive", "buyout", "release"))
    found = [w.strip(",.") for w in news.split() if w.strip(",.") in abbrs]
    signed_with.append(found[0] if is_deal and not is_not_deal and found else "")

fa["signed_with"] = signed_with
fa["is_reported"] = ((fa["is_signed"] == 0) & (fa["signed_with"] != "")).astype(int)
print(f"  {(fa['is_signed'] == 1).sum()} officially signed, "
      f"{fa['is_reported'].sum()} reported agreements")

# --- 2. Player advanced stats -------------------------------------------

print(f"Pulling {SEASON} player advanced stats...")

stats = leaguedashplayerstats.LeagueDashPlayerStats(
    season=SEASON,
    season_type_all_star="Regular Season",
    measure_type_detailed_defense="Advanced",
    per_mode_detailed="PerGame",
).get_data_frames()[0]
print(f"  got {len(stats)} players league-wide")

stats = stats[
    [
        "PLAYER_ID",
        "PLAYER_NAME",
        "TEAM_ABBREVIATION",
        "GP",
        "MIN",
        "OFF_RATING",
        "DEF_RATING",
        "NET_RATING",
        "AST_PCT",
        "AST_TO",
        "AST_RATIO",
        "OREB_PCT",
        "DREB_PCT",
        "REB_PCT",
        "TM_TOV_PCT",
        "EFG_PCT",
        "TS_PCT",
        "USG_PCT",
        "PACE",
        "PIE",
    ]
]
stats.columns = [c.lower() for c in stats.columns]
stats = stats.rename(columns={"team_abbreviation": "team", "player_name": "name"})

# These come back as decimals (0.588); show them as 58.8. Note that player
# tm_tov_pct is the one exception -- the API already returns it as 6.1, not
# 0.061 -- so it is deliberately not in this list.
for col in ["ast_pct", "oreb_pct", "dreb_pct", "reb_pct",
            "efg_pct", "ts_pct", "usg_pct", "pie"]:
    stats[col] = (stats[col] * 100).round(1)

# The "All Star" season type returns whoever actually appeared in the All-Star
# game. That's a read on star talent the six fit categories can't see -- a
# top-25 player is worth acquiring regardless of positional need.
print("Pulling All-Star rosters...")
allstars = leaguedashplayerstats.LeagueDashPlayerStats(
    season=SEASON,
    season_type_all_star="All Star",
    measure_type_detailed_defense="Base",
    per_mode_detailed="Totals",
).get_data_frames()[0]
stats["all_star"] = stats["player_id"].isin(set(allstars["PLAYER_ID"])).astype(int)
print(f"  {int(stats['all_star'].sum())} All-Stars matched")

# --- 3. Team advanced stats ---------------------------------------------

print(f"Pulling {SEASON} team advanced stats...")

team_stats = leaguedashteamstats.LeagueDashTeamStats(
    season=SEASON,
    season_type_all_star="Regular Season",
    measure_type_detailed_defense="Advanced",
    per_mode_detailed="PerGame",
).get_data_frames()[0]

team_stats = team_stats[
    [
        "TEAM_ID",
        "TEAM_NAME",
        "GP",
        "W",
        "L",
        "W_PCT",
        "OFF_RATING",
        "DEF_RATING",
        "NET_RATING",
        "AST_PCT",
        "OREB_PCT",
        "DREB_PCT",
        "REB_PCT",
        "TM_TOV_PCT",
        "EFG_PCT",
        "TS_PCT",
        "PACE",
    ]
]
team_stats.columns = [c.lower() for c in team_stats.columns]
team_stats["abbr"] = team_stats["team_id"].astype(str).map(team_abbr)

# Team percentages are all decimals, tm_tov_pct included -- unlike the player
# table above. Same column name, different scale, straight from the API.
for col in ["ast_pct", "oreb_pct", "dreb_pct", "reb_pct", "tm_tov_pct",
            "efg_pct", "ts_pct"]:
    team_stats[col] = (team_stats[col] * 100).round(1)

# Rank 1 = best in the league. Defensive rating and turnover rate are the two
# where a low number is the good one, so those rank ascending.
for col in ["off_rating", "ts_pct", "ast_pct", "reb_pct"]:
    team_stats[col + "_rank"] = team_stats[col].rank(ascending=False).astype(int)
for col in ["def_rating", "tm_tov_pct"]:
    team_stats[col + "_rank"] = team_stats[col].rank(ascending=True).astype(int)

print(f"  got {len(team_stats)} teams")

# --- 4. Rosters ---------------------------------------------------------

# Two rosters. UPCOMING is the live one -- it already reflects offseason trades
# and signings, so it is what the depth chart should be built from. SEASON is
# last year's end-of-season roster, and the difference between the two is who
# actually left, trades included.
print("Pulling rosters (60 calls, this takes a couple of minutes)...")

rosters, prev_rosters = [], []
for t in teams.get_teams():
    for season, bucket in ((UPCOMING, rosters), (SEASON, prev_rosters)):
        r = commonteamroster.CommonTeamRoster(
            team_id=t["id"], season=season
        ).get_data_frames()[0]
        r = r[["PLAYER_ID", "PLAYER", "POSITION", "HOW_ACQUIRED"]]
        r.columns = ["player_id", "player_name", "position", "acquired"]
        r["team_id"] = t["id"]
        r["team"] = t["abbreviation"]
        bucket.append(r)
        time.sleep(0.6)  # be polite to stats.nba.com

roster = pd.concat(rosters, ignore_index=True)
roster_prev = pd.concat(prev_rosters, ignore_index=True)

# Positions look like "G", "F-C", "G-F" -- that is as granular as NBA.com gets
# (no point guard vs shooting guard). The first letter is the primary spot,
# used for counting minutes so a two-way player isn't counted twice. The full
# string is what decides which holes a player is eligible to fill.
roster["primary_pos"] = roster["position"].str[0]
roster_prev["primary_pos"] = roster_prev["position"].str[0]
print(f"  {len(roster)} spots on {UPCOMING} rosters, "
      f"{len(roster_prev)} on {SEASON}")

# --- 5. Offseason trades ------------------------------------------------

# There is no trade endpoint, but every roster row carries a HOW_ACQUIRED note
# like "Traded from MIN on 07/10/26". Parsing those gives both sides of every
# deal: a player is incoming for the team he's now on and outgoing for the team
# named in the text.
trades = roster[roster["acquired"].str.contains("Traded from", na=False)].copy()
trades["from_team"] = trades["acquired"].str.extract(r"Traded from (\w{3})")
trades["trade_date"] = pd.to_datetime(
    trades["acquired"].str.extract(r"on (\d{2}/\d{2}/\d{2})")[0],
    format="%m/%d/%y",
    errors="coerce",
)
# Draft-pick swaps read "Draft Rights Traded from ..." and involve players who
# have never taken an NBA minute.
trades["is_draft_rights"] = trades["acquired"].str.contains("Draft Rights").astype(int)

# Only this offseason. Anything earlier was an in-season or prior-year deal.
trades = trades[trades["trade_date"] >= f"{YEAR}-06-01"].copy()
trades["trade_date"] = trades["trade_date"].dt.strftime("%Y-%m-%d")
trades = trades.rename(columns={"team": "to_team"})[
    ["player_id", "player_name", "position", "to_team", "from_team",
     "trade_date", "is_draft_rights"]
]
print(f"  {len(trades)} offseason trade moves "
      f"({int(trades['is_draft_rights'].sum())} of them draft rights)")

# --- 6. Write to SQLite -------------------------------------------------

con = sqlite3.connect(DB)

con.executescript(
    """
    DROP TABLE IF EXISTS free_agents;
    DROP TABLE IF EXISTS player_stats;
    DROP TABLE IF EXISTS team_stats;
    DROP TABLE IF EXISTS roster;
    DROP TABLE IF EXISTS roster_prev;
    DROP TABLE IF EXISTS trades;

    CREATE TABLE free_agents (
        player_id   INTEGER PRIMARY KEY,
        player_name TEXT    NOT NULL,
        position    TEXT,
        age         INTEGER,
        experience  INTEGER,
        fa_type     TEXT,
        old_team    TEXT,
        new_team    TEXT,
        is_signed   INTEGER,
        -- Destination for both official signings and reported agreements.
        signed_with TEXT,
        is_reported INTEGER,
        news        TEXT,
        ppg         REAL,
        rpg         REAL,
        apg         REAL
    );

    CREATE TABLE player_stats (
        player_id  INTEGER PRIMARY KEY,
        name       TEXT,
        team       TEXT,
        gp         INTEGER,
        min        REAL,
        off_rating REAL,
        def_rating REAL,
        net_rating REAL,
        ast_pct    REAL,
        ast_to     REAL,
        ast_ratio  REAL,
        oreb_pct   REAL,
        dreb_pct   REAL,
        reb_pct    REAL,
        tm_tov_pct REAL,
        efg_pct    REAL,
        ts_pct     REAL,
        usg_pct    REAL,
        pace       REAL,
        pie        REAL,
        all_star   INTEGER
    );

    CREATE TABLE team_stats (
        team_id         INTEGER PRIMARY KEY,
        team_name       TEXT,
        abbr            TEXT,
        gp              INTEGER,
        w               INTEGER,
        l               INTEGER,
        w_pct           REAL,
        off_rating      REAL,
        def_rating      REAL,
        net_rating      REAL,
        ast_pct         REAL,
        oreb_pct        REAL,
        dreb_pct        REAL,
        reb_pct         REAL,
        tm_tov_pct      REAL,
        efg_pct         REAL,
        ts_pct          REAL,
        pace            REAL,
        off_rating_rank INTEGER,
        ts_pct_rank     INTEGER,
        ast_pct_rank    INTEGER,
        reb_pct_rank    INTEGER,
        def_rating_rank INTEGER,
        tm_tov_pct_rank INTEGER
    );

    -- Upcoming season, i.e. the live roster after offseason trades.
    CREATE TABLE roster (
        team_id     INTEGER,
        team        TEXT,
        player_id   INTEGER,
        player_name TEXT,
        position    TEXT,
        primary_pos TEXT,
        acquired    TEXT
    );

    -- Last season's end-of-year roster, for working out who left.
    CREATE TABLE roster_prev (
        team_id     INTEGER,
        team        TEXT,
        player_id   INTEGER,
        player_name TEXT,
        position    TEXT,
        primary_pos TEXT,
        acquired    TEXT
    );

    -- One row per player moved this offseason. Incoming for to_team,
    -- outgoing for from_team.
    CREATE TABLE trades (
        player_id       INTEGER,
        player_name     TEXT,
        position        TEXT,
        to_team         TEXT,
        from_team       TEXT,
        trade_date      TEXT,
        is_draft_rights INTEGER
    );
    """
)

fa.to_sql("free_agents", con, if_exists="append", index=False)
stats.to_sql("player_stats", con, if_exists="append", index=False)
team_stats.to_sql("team_stats", con, if_exists="append", index=False)
roster.to_sql("roster", con, if_exists="append", index=False)
roster_prev.to_sql("roster_prev", con, if_exists="append", index=False)
trades.to_sql("trades", con, if_exists="append", index=False)

con.commit()
con.close()

matched = len(set(fa["player_id"]) & set(stats["player_id"]))
print(f"\nWrote {DB}")
print(f"  {len(fa)} free agents ({matched} with {SEASON} stats)")
print(f"  {len(stats)} players, {len(team_stats)} teams")
print(f"  {len(roster)} roster spots ({UPCOMING}), {len(roster_prev)} ({SEASON})")
