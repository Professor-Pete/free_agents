import { useState, useEffect } from "react";

const API = "http://localhost:8000";

export default function TeamSignings() {
  const [teams, setTeams] = useState([]);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [abbr, setAbbr] = useState("ATL");

  useEffect(() => {
    fetch(`${API}/api/teams`)
      .then((r) => r.json())
      .then(setTeams);
  }, []);

  useEffect(() => {
    setLoading(true);
    fetch(`${API}/api/team/${abbr}/moves`)
      .then((r) => r.json())
      .then((d) => {
        setData(d);
        setLoading(false);
      });
  }, [abbr]);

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
      </div>

      {loading && <p className="empty">Loading...</p>}

      {!loading && data && (
        <>
          <div className="team-head">
            <img
              src={`https://cdn.nba.com/logos/nba/${data.team.team_id}/primary/L/logo.svg`}
              alt=""
            />
            <div>
              <h2>{data.team.team_name}</h2>
              <p>
                {data.team.w}-{data.team.l} &middot; net rating{" "}
                {data.team.net_rating > 0 ? "+" : ""}
                {data.team.net_rating}
              </p>
            </div>
            {data.overall_grade && (
              <div className={`big-grade g-${data.overall_grade}`}>
                <div className="letter">{data.overall_grade}</div>
                <div className="cat">Offseason</div>
              </div>
            )}
          </div>

          <p className="desc">
            Grades how well each addition fits what this team actually needed —
            not how good the player is in the abstract. A team already strong
            everywhere has little to fix, so its moves grade lower by design.
          </p>

          <h3>Holes Going Into Free Agency</h3>
          <p className="desc">
            Minutes short at each spot counting only players under contract, so
            re-signings get credit for filling their own hole.
          </p>
          <div className="depth">
            {data.holes.map((h) => (
              <div key={h.pos} className="depth-row">
                <span className="pos">{h.pos_name}</span>
                <div className="track">
                  <div
                    className={h.hole >= 10 ? "fill hole" : "fill"}
                    style={{
                      width: `${Math.min(100, Math.max(0, (h.hole / h.target) * 100))}%`,
                    }}
                  />
                </div>
                <span className={h.hole >= 10 ? "gap hole-text" : "gap"}>
                  {h.hole >= 10 ? `${h.hole} min short` : "no real hole"}
                </span>
              </div>
            ))}
          </div>

          <h3>Moves</h3>

          {data.moves.length === 0 && (
            <p className="empty">
              No free agent additions with enough 2025-26 minutes to grade.
            </p>
          )}

          {data.moves.map((m) => (
            <div key={m.player_id} className="move">
              <div className={`move-grade g-${m.grade}`}>
                <div className="letter">{m.grade}</div>
                <div className="score">{m.score}</div>
              </div>

              <img
                src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${m.player_id}.png`}
                alt=""
              />

              <div className="move-body">
                <div className="move-title">
                  <strong>{m.player_name}</strong>
                  <span className="kind">{m.kind}</span>
                  {m.status === "Reported" && (
                    <span className="tag reported">Reported</span>
                  )}
                  <span className={`tag ${m.fa_type.toLowerCase()}`}>
                    {m.fa_type}
                  </span>
                </div>

                <div className="meta">
                  {m.pos_name} &middot; age {m.age} &middot; {m.min} mpg &middot;{" "}
                  {m.ppg} pts / {m.rpg} reb / {m.apg} ast
                  {m.kind === "Signed" && ` · from ${m.old_team}`}
                </div>

                <div className="fixes">
                  {m.helps.map((h) => (
                    <div key={h.category} className="fix">
                      <strong>{h.category}</strong> — team ranked{" "}
                      <b>{h.team_rank} of 30</b>, he ranked{" "}
                      <b>
                        {h.player_rank} of {h.pool_size}
                      </b>{" "}
                      free agents ({h.stat_label} {h.value})
                    </div>
                  ))}
                  <div className="fix muted">
                    {m.pos_hole >= 10
                      ? `Filled a ${m.fills_name.toLowerCase()} spot that was ${m.pos_hole} minutes short`
                      : `${m.fills_name} was already covered, so no depth bonus — but no penalty either`}
                    {m.multi_pos && ` (listed ${m.position}, so he covers either spot)`}
                    .
                  </div>
                </div>
              </div>
            </div>
          ))}

          <h3>Who They Lost</h3>
          {data.departures.length === 0 ? (
            <p className="empty small">No rotation players left in free agency.</p>
          ) : (
            <div className="depth">
              {data.departures.map((d) => (
                <div key={d.player_name} className="depth-row">
                  <span className="pos wide">{d.player_name}</span>
                  <span className="meta">
                    {d.position} &middot; {d.min} mpg &middot; {d.how}
                  </span>
                  <span className="gap">{d.to ? `to ${d.to}` : "unsigned"}</span>
                </div>
              ))}
            </div>
          )}
          <p className="desc">
            Anyone on last season's roster who isn't on this one, so trades show
            up next to free agents walking — often the trade is what opened the
            hole. Context only: the offseason grade covers additions.
          </p>
        </>
      )}
    </>
  );
}
