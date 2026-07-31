import { useState, useEffect } from "react";

const API = "http://localhost:8000";

export default function TeamTrades() {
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
    fetch(`${API}/api/team/${abbr}/trades`)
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
                <div className="cat">Trades</div>
              </div>
            )}
          </div>

          <p className="desc">
            Each deal is graded on whether the minutes coming back fit this
            team's needs better than the minutes going out. Both sides are
            scored the same way, weighted by playing time — the same player can
            grade differently for two teams, because they need different things.
          </p>

          {data.deals.length === 0 && (
            <p className="empty">No offseason trades for this team.</p>
          )}

          {data.deals.map((deal) => (
            <div key={deal.date} className="deal">
              <div className="deal-head">
                {deal.grade ? (
                  <span className={`pill g-${deal.grade}`}>{deal.grade}</span>
                ) : (
                  <span className="pill neutral">–</span>
                )}
                <strong>
                  {new Date(deal.date + "T00:00:00").toLocaleDateString("en-US", {
                    month: "long",
                    day: "numeric",
                    year: "numeric",
                  })}
                </strong>
                <span className="kind">with {deal.partners.join(" / ")}</span>
                {deal.net !== null ? (
                  <span className="deal-net">
                    fit per minute <b>{deal.avg_out}</b> out &rarr;{" "}
                    <b>{deal.avg_in}</b> in ({deal.net > 0 ? "+" : ""}
                    {deal.net}) &middot; {deal.min_out} &rarr; {deal.min_in} mpg
                  </span>
                ) : (
                  <span className="deal-net">Picks only — not graded</span>
                )}
              </div>

              <div className="deal-sides">
                <div>
                  <div className="side-label in">Acquired</div>
                  {deal.got.length === 0 && <p className="side-none">Nobody</p>}
                  {deal.got.map((p) => (
                    <div key={p.player_id} className="trade-card">
                      <img
                        src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${p.player_id}.png`}
                        alt=""
                      />
                      <div className="rec-name">
                        <strong>{p.player_name}</strong>
                        <div className="meta">
                          {p.pos_name} &middot; from {p.other_team}
                          {p.min ? ` · ${p.min} mpg` : ""}
                        </div>
                        {p.helps.length > 0 && (
                          <div className="meta">
                            {p.helps[0].category}: team {p.helps[0].team_rank}/30,
                            him {p.helps[0].player_rank}/{p.helps[0].pool_size}
                          </div>
                        )}
                        {p.unscored && <div className="meta">{p.unscored}</div>}
                      </div>
                      {p.grade ? (
                        <div className="rec-stat">
                          <div className={`rec-val grade-text g-${p.grade}`}>
                            {p.grade}
                          </div>
                          <div className="rec-lab">{p.score}</div>
                        </div>
                      ) : (
                        <div className="rec-stat">
                          <div className="rec-lab">n/a</div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                <div>
                  <div className="side-label out">Gave up</div>
                  {deal.gave.length === 0 && <p className="side-none">Nobody</p>}
                  {deal.gave.map((p) => (
                    <div key={p.player_id} className="trade-card">
                      <img
                        src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${p.player_id}.png`}
                        alt=""
                      />
                      <div className="rec-name">
                        <strong>{p.player_name}</strong>
                        <div className="meta">
                          {p.pos_name} &middot; to {p.other_team}
                          {p.min ? ` · ${p.min} mpg` : ""}
                        </div>
                        {p.helps.length > 0 && (
                          <div className="meta">
                            {p.helps[0].category}: team {p.helps[0].team_rank}/30,
                            him {p.helps[0].player_rank}/{p.helps[0].pool_size}
                          </div>
                        )}
                        {p.unscored && <div className="meta">{p.unscored}</div>}
                      </div>
                      {p.grade ? (
                        <div className="rec-stat">
                          <div className={`rec-val grade-text g-${p.grade}`}>
                            {p.grade}
                          </div>
                          <div className="rec-lab">{p.score}</div>
                        </div>
                      ) : (
                        <div className="rec-stat">
                          <div className="rec-lab">n/a</div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ))}

          <p className="desc">
            Draft picks and players without enough 2025-26 minutes are listed but
            not scored, so a deal built on picks shows as ungraded. Salary and
            future picks aren't in this data, so a rebuild that banks assets will
            look worse here than it may turn out to be.
          </p>
        </>
      )}
    </>
  );
}
