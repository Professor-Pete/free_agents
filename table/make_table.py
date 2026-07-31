# Builds the great_tables visual, in the style of The F5's "How to Make More
# Great Tables in Python". The article hardcodes four players; this pulls the
# real leaders from the API instead.
#
#   python make_table.py             (defaults to PIE)
#   python make_table.py ts_pct 10
#
# The backend must be running:  uvicorn main:app --reload

import sys

import pandas as pd
import requests
from great_tables import GT, loc, style

API = "http://localhost:8000"
STAT = sys.argv[1] if len(sys.argv) > 1 else "pie"
TOP_N = int(sys.argv[2]) if len(sys.argv) > 2 else 10

data = requests.get(f"{API}/api/leaders?stat={STAT}&limit={TOP_N}", timeout=15).json()
label = data["stat"]["label"]
df = pd.DataFrame(data["players"])

# Headshots and team logos come straight off the NBA CDN, keyed by id.
df["headshot"] = (
    "https://cdn.nba.com/headshots/nba/latest/1040x760/" + df["player_id"].astype(str) + ".png"
)
df["status"] = df.apply(
    lambda r: f"Signed · {r['new_team']}" if r["is_signed"] else "Unsigned", axis=1
)
df["rank"] = range(1, len(df) + 1)

df = df[["rank", "headshot", "player_name", "status", "position", "age",
         "gp", "min", "value", "ts_pct", "usg_pct"]]

table = (
    GT(df)
    .tab_header(
        title=f"Best Available: {label}",
        subtitle=f"Top {TOP_N} of the 2026 NBA free agent class, by 2025-26 {label}.",
    )
    # Turn the image URLs into actual rendered headshots.
    .fmt_image("headshot", height=45)
    .fmt_number(["value", "ts_pct", "usg_pct", "min"], decimals=1)
    .cols_label(
        rank="",
        headshot="",
        player_name="PLAYER",
        status="STATUS",
        position="POS",
        age="AGE",
        gp="GP",
        min="MPG",
        value=label.upper(),
        ts_pct="TS%",
        usg_pct="USG%",
    )
    # A shaded bar behind the numbers, the way the article does it.
    .data_color(
        columns="value",
        palette=["#ffffff", "#c8102e"],
        alpha=0.85,
    )
    .tab_spanner(label="LAST SEASON", columns=["gp", "min", "value", "ts_pct", "usg_pct"])
    .tab_source_note(
        "Data: NBA.com free agent tracker + NBA Stats API. "
        "Minimum 20 games and 10 minutes per game."
    )
    .cols_align("left", columns=["player_name", "status"])
    .cols_align("center", columns=["position", "age", "gp", "min"])
    .tab_style(
        style=style.text(weight="bold"),
        locations=loc.body(columns=["player_name", "value"]),
    )
    .tab_style(
        style=style.text(color="#71767b", size="small"),
        locations=loc.body(columns=["status"]),
    )
    .tab_options(
        table_font_names="Helvetica Neue",
        heading_title_font_size="26px",
        heading_subtitle_font_size="14px",
        heading_border_bottom_color="#1a1a1a",
        column_labels_font_size="11px",
        column_labels_font_weight="bold",
        column_labels_border_top_style="none",
        table_border_top_style="none",
        table_border_bottom_style="none",
        source_notes_font_size="11px",
        row_striping_include_table_body=True,
    )
)

table.write_raw_html(f"table_{STAT}.html")
print(f"Wrote table_{STAT}.html")
