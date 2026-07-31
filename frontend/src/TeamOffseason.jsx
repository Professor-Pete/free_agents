import { useState, useEffect } from "react";

const API = "http://localhost:8000";

export default function TeamOffseason() {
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
    fetch(`${API}/api/team/${abbr}/offseason`)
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
            {data.grade && (
              <div className={`big-grade g-${data.grade}`}>
                <div className="letter">{data.grade}</div>
                <div className="cat">Offseason</div>
              </div>
            )}
          </div>

          <div className="verdict">
            <p>{data.summary}</p>
          </div>

          <h3>How It Adds Up</h3>
          <div className="scoreline">
            <div className="sl-box">
              <div className="sl-val">{data.min_in}</div>
              <div className="sl-lab">minutes in</div>
            </div>
            <div className="sl-box">
              <div className="sl-val">{data.fit_in ?? "–"}</div>
              <div className="sl-lab">fit per minute in</div>
            </div>
            <div className="sl-box">
              <div className="sl-val">{data.min_out}</div>
              <div className="sl-lab">minutes out</div>
            </div>
            <div className="sl-box">
              <div className="sl-val">{data.fit_out ?? "–"}</div>
              <div className="sl-lab">fit per minute out</div>
            </div>
            <div className="sl-box net">
              <div className="sl-val">
                {data.net > 0 ? "+" : ""}
                {data.net ?? "–"}
              </div>
              <div className="sl-lab">net fit change</div>
            </div>
          </div>

          <p className="desc">
            The grade comes from the net: how much better or worse the minutes
            they brought in fit this team's needs than the minutes they lost.
            All-Stars carry a bonus and never grade below an A — in either
            direction, so losing one hurts as much as landing one helps.
            Signings alone graded {data.signings_grade || "n/a"}; trades alone
            graded {data.trades_grade || "n/a"}. Re-signings sit out of the
            comparison — the player was here before and is here now.
          </p>

          <h3>In</h3>
          {data.arrivals.length === 0 ? (
            <p className="empty small">No new rotation players.</p>
          ) : (
            <div className="os-list">
              {data.arrivals.map((p) => (
                <div key={p.player_id} className="trade-card">
                  <img
                    src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${p.player_id}.png`}
                    alt=""
                  />
                  <div className="rec-name">
                    <strong>{p.player_name}</strong>
                    {p.all_star === 1 && <span className="tag star">All-Star</span>}
                    <div className="meta">
                      {p.pos_name} &middot; {p.kind}
                      {p.source ? ` from ${p.source}` : ""} &middot; {p.min} mpg
                    </div>
                    {p.helps.length > 0 && (
                      <div className="meta">
                        {p.helps[0].category}: team {p.helps[0].team_rank}/30, him{" "}
                        {p.helps[0].player_rank}/{p.helps[0].pool_size}
                      </div>
                    )}
                  </div>
                  <div className="rec-stat">
                    <div className={`rec-val grade-text g-${p.grade}`}>{p.grade}</div>
                    <div className="rec-lab">{p.score}</div>
                  </div>
                </div>
              ))}
            </div>
          )}

          <h3>Out</h3>
          {data.exits.length === 0 ? (
            <p className="empty small">Nobody left the rotation.</p>
          ) : (
            <div className="os-list">
              {data.exits.map((p) => (
                <div key={p.player_id} className="trade-card">
                  <img
                    src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${p.player_id}.png`}
                    alt=""
                  />
                  <div className="rec-name">
                    <strong>{p.player_name}</strong>
                    {p.all_star === 1 && <span className="tag star">All-Star</span>}
                    <div className="meta">
                      {p.pos_name} &middot; {p.how}
                      {p.to ? ` to ${p.to}` : ""} &middot; {p.min} mpg
                    </div>
                    {p.helps.length > 0 && (
                      <div className="meta">
                        {p.helps[0].category}: team {p.helps[0].team_rank}/30, him{" "}
                        {p.helps[0].player_rank}/{p.helps[0].pool_size}
                      </div>
                    )}
                  </div>
                  <div className="rec-stat">
                    <div className={`rec-val grade-text g-${p.grade}`}>{p.grade}</div>
                    <div className="rec-lab">{p.score}</div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {data.retained.length > 0 && (
            <>
              <h3>Kept</h3>
              <div className="os-list">
                {data.retained.map((p) => (
                  <div key={p.player_id} className="trade-card">
                    <img
                      src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${p.player_id}.png`}
                      alt=""
                    />
                    <div className="rec-name">
                      <strong>{p.player_name}</strong>
                      <div className="meta">
                        {p.pos_name} &middot; re-signed &middot; {p.min} mpg
                      </div>
                    </div>
                    <div className="rec-stat">
                      <div className={`rec-val grade-text g-${p.grade}`}>{p.grade}</div>
                      <div className="rec-lab">{p.score}</div>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}

          <p className="desc">
            Salary and future picks aren't in this data, so a rebuild that banks
            assets will grade worse here than it may turn out to be. Minutes are
            last season's, earned in other roles on other teams.
          </p>
        </>
      )}
    </>
  );
}
