import { useState, useEffect } from "react";

const API = "http://localhost:8000";

export default function TeamReport() {
  const [teams, setTeams] = useState([]);
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);

  const [abbr, setAbbr] = useState("ATL");
  const [signed, setSigned] = useState("unsigned");

  useEffect(() => {
    fetch(`${API}/api/teams`)
      .then((r) => r.json())
      .then(setTeams);
  }, []);

  useEffect(() => {
    setLoading(true);
    fetch(`${API}/api/team/${abbr}/report?signed=${signed}`)
      .then((r) => r.json())
      .then((d) => {
        setReport(d);
        setLoading(false);
      });
  }, [abbr, signed]);

  return (
    <>
      <div className="controls">
        <label>
          Team
          <select value={abbr} onChange={(e) => setAbbr(e.target.value)}>
            {teams.map((t) => (
              <option key={t.team_id} value={t.abbr}>
                {t.team_name}
              </option>
            ))}
          </select>
        </label>

        <label>
          Free agent pool
          <select value={signed} onChange={(e) => setSigned(e.target.value)}>
            <option value="unsigned">Still unsigned</option>
            <option value="all">Everyone on the tracker</option>
            <option value="signed">Already signed</option>
          </select>
        </label>
      </div>

      {loading && <p className="empty">Loading...</p>}

      {!loading && report && (
        <>
          <div className="team-head">
            <img
              src={`https://cdn.nba.com/logos/nba/${report.team.team_id}/primary/L/logo.svg`}
              alt=""
            />
            <div>
              <h2>{report.team.team_name}</h2>
              <p>
                {report.team.w}-{report.team.l} &middot; net rating{" "}
                {report.team.net_rating > 0 ? "+" : ""}
                {report.team.net_rating}
              </p>
            </div>
          </div>

          <h3>Report Card</h3>
          <div className="grades">
            {report.grades.map((g) => (
              <div key={g.key} className={`grade-card g-${g.grade}`}>
                <div className="letter">{g.grade}</div>
                <div className="cat">{g.label}</div>
                <div className="rk">
                  {g.value} &middot; {g.rank} of 30
                </div>
              </div>
            ))}
          </div>

          <h3>Depth Chart</h3>
          <p className="desc">
            Built from the {new Date().getFullYear()}-
            {String(new Date().getFullYear() + 1).slice(-2)} roster, so offseason
            trades are already counted. A player listed at two spots has his
            minutes split between them.
          </p>
          <div className="depth">
            {report.depth.map((d) => (
              <div key={d.pos} className="depth-row">
                <span className="pos">{d.pos_name}</span>
                <div className="track">
                  <div
                    className={d.gap >= 10 ? "fill hole" : "fill"}
                    style={{
                      width: `${Math.min(100, (d.retained / d.target) * 100)}%`,
                    }}
                  />
                </div>
                <span className="mins">
                  {d.retained} / {d.target} min
                </span>
                <span className={d.gap >= 10 ? "gap hole-text" : "gap"}>
                  {d.gap >= 10 ? `needs ${d.gap}` : "covered"}
                </span>
              </div>
            ))}
          </div>

          <h3>Who They Should Target</h3>
          <p className="desc">
            {report.has_positional_need
              ? `Filtered to ${report.needed_positions.join(" and ")} — the spots with real holes.`
              : "No meaningful hole in the depth chart, so this is best player available at any position."}
          </p>

          {report.recommendations.map((r) => (
            <div key={r.category} className="rec">
              <div className="rec-head">
                <span className={`pill g-${r.grade}`}>{r.grade}</span>
                <strong>{r.category}</strong>
                <span className="rec-why">{r.why}</span>
              </div>

              {r.players.length === 0 && (
                <p className="empty small">
                  No free agents at the needed positions clear the minutes filter.
                </p>
              )}

              <div className="rec-players">
                {r.players.map((p) => (
                  <div key={p.player_id} className="rec-card">
                    <img
                      src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${p.player_id}.png`}
                      alt=""
                    />
                    <div className="rec-name">
                      <strong>{p.player_name}</strong>
                      <div className="meta">
                        {p.pos_name} &middot; age {p.age} &middot; {p.old_team}
                        <span className={`tag ${p.fa_type.toLowerCase()}`}>
                          {p.fa_type}
                        </span>
                      </div>
                      {p.fills.length > 0 && (
                        <div className="meta">
                          Fills: {p.fills.join(" or ")}
                        </div>
                      )}
                      <div className="meta">
                        {p.min} mpg &middot; {p.ppg} pts / {p.rpg} reb / {p.apg} ast
                      </div>
                    </div>
                    <div className="rec-stat">
                      <div className="rec-val">{p.value}</div>
                      <div className="rec-lab">{r.stat_label}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </>
      )}
    </>
  );
}
