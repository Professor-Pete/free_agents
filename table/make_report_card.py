# Builds a team report card as a great_tables visual: the team's weakest
# categories, and the free agents at their thin positions who would help.
#
#   python make_report_card.py LAL
#   python make_report_card.py DET all
#
# The backend must be running:  uvicorn main:app --reload

import sys

import pandas as pd
import requests
from great_tables import GT, loc, style

API = "http://localhost:8000"
TEAM = sys.argv[1].upper() if len(sys.argv) > 1 else "LAL"
POOL = sys.argv[2] if len(sys.argv) > 2 else "unsigned"

report = requests.get(f"{API}/api/team/{TEAM}/report?signed={POOL}", timeout=15).json()
team = report["team"]

# One row per recommended player, grouped under the category they would fix.
rows = []
for r in report["recommendations"]:
    for p in r["players"]:
        rows.append(
            {
                "group": f"{r['category']}  ·  grade {r['grade']}  ·  {r['rank']} of 30 in the NBA",
                "headshot": f"https://cdn.nba.com/headshots/nba/latest/1040x760/{p['player_id']}.png",
                "player_name": p["player_name"],
                "detail": f"{p['pos_name']} · age {p['age']} · {p['fa_type']} · last with {p['old_team']}",
                "mpg": p["min"],
                "ppg": p["ppg"],
                "stat": r["stat_label"],
                "value": p["value"],
            }
        )

if not rows:
    raise SystemExit(f"No recommendations for {TEAM} with pool '{POOL}'.")

df = pd.DataFrame(rows)

grades = "   ".join(f"{g['label']} {g['grade']}" for g in report["grades"])
holes = ", ".join(report["needed_positions"])

table = (
    GT(df, groupname_col="group")
    .tab_header(
        title=f"{team['team_name']} — Free Agent Report Card",
        subtitle=f"{team['w']}-{team['l']}, net rating {team['net_rating']:+}.  {grades}",
    )
    .fmt_image("headshot", height=45)
    .fmt_number(["value", "mpg", "ppg"], decimals=1)
    .cols_label(
        headshot="",
        player_name="PLAYER",
        detail="",
        mpg="MPG",
        ppg="PPG",
        stat="FIXES",
        value="VALUE",
    )
    # No color gradient on "value" here -- unlike the leaderboard table, this
    # column mixes stats (defensive rating ~108, turnover % ~6), so one shared
    # scale would just be comparing units against each other.
    .cols_align("left", columns=["player_name", "detail", "stat"])
    .tab_style(
        style=style.text(weight="bold"),
        locations=loc.body(columns="player_name"),
    )
    .tab_style(
        style=style.text(weight="bold", color="#c8102e", size="large"),
        locations=loc.body(columns="value"),
    )
    .tab_style(
        style=style.text(color="#71767b", size="small"),
        locations=loc.body(columns=["detail", "stat"]),
    )
    .tab_style(
        style=[style.fill("#f4f4f2"), style.text(weight="bold", size="small")],
        locations=loc.row_groups(),
    )
    .tab_source_note(
        f"Positions shown are the ones {TEAM} has holes at: {holes}. "
        "Depth chart is 2025-26 minutes that return after free agent departures."
    )
    .tab_source_note(
        "Data: NBA.com free agent tracker + NBA Stats API. "
        "Minimum 20 games and 10 minutes per game."
    )
    .tab_options(
        table_font_names="Helvetica Neue",
        heading_title_font_size="24px",
        heading_subtitle_font_size="13px",
        heading_border_bottom_color="#1a1a1a",
        column_labels_font_size="11px",
        column_labels_font_weight="bold",
        column_labels_border_top_style="none",
        table_border_top_style="none",
        table_border_bottom_style="none",
        source_notes_font_size="11px",
    )
)

table.write_raw_html(f"report_{TEAM}.html")
print(f"Wrote report_{TEAM}.html")
