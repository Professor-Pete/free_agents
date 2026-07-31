import { useState, useEffect } from "react";

const API = "http://localhost:8000";

export default function Leaderboard() {
  // List of stats for the dropdown, loaded once on mount.
  const [stats, setStats] = useState([]);
  // The current leaderboard from the API.
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  // Filter state -- every change refetches.
  const [stat, setStat] = useState("ts_pct");
  const [limit, setLimit] = useState(10);
  const [faType, setFaType] = useState("all");
  const [signed, setSigned] = useState("all");

  useEffect(() => {
    fetch(`${API}/api/stats`)
      .then((r) => r.json())
      .then(setStats);
  }, []);

  useEffect(() => {
    setLoading(true);
    fetch(
      `${API}/api/leaders?stat=${stat}&limit=${limit}&fa_type=${faType}&signed=${signed}`
    )
      .then((r) => r.json())
      .then((d) => {
        setData(d);
        setLoading(false);
      });
  }, [stat, limit, faType, signed]);

  const players = data ? data.players : [];
  const values = players.map((p) => p.value);
  const min = Math.min(...values);
  const max = Math.max(...values);

  return (
    <>
      <div className="controls">
        <label>
          Stat
          {/* Grouped by the team need each stat indicates, so it lines up with
              the six categories on the Team Needs tab. */}
          <select value={stat} onChange={(e) => setStat(e.target.value)}>
            {[...new Set(stats.map((s) => s.need))].map((need) => (
              <optgroup key={need} label={need}>
                {stats
                  .filter((s) => s.need === need)
                  .map((s) => (
                    <option key={s.key} value={s.key}>
                      {s.label}
                    </option>
                  ))}
              </optgroup>
            ))}
          </select>
        </label>

        <label>
          Type
          <select value={faType} onChange={(e) => setFaType(e.target.value)}>
            <option value="all">All</option>
            <option value="UFA">Unrestricted</option>
            <option value="RFA">Restricted</option>
          </select>
        </label>

        <label>
          Status
          <select value={signed} onChange={(e) => setSigned(e.target.value)}>
            <option value="all">All</option>
            <option value="unsigned">Still unsigned</option>
            <option value="signed">Signed</option>
          </select>
        </label>

        <label>
          Show
          <select value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
            <option value={10}>Top 10</option>
            <option value={25}>Top 25</option>
            <option value={50}>Top 50</option>
          </select>
        </label>
      </div>

      {data && <p className="desc">{data.stat.desc}</p>}

      {loading && <p className="empty">Loading...</p>}

      {!loading && players.length === 0 && (
        <p className="empty">No free agents match these filters.</p>
      )}

      {!loading && players.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th className="rank">#</th>
                <th colSpan={2}>Player</th>
                <th>Pos</th>
                <th>Age</th>
                <th>GP</th>
                <th>MPG</th>
                <th className="num">{data.stat.label}</th>
                <th className="bar-col"></th>
              </tr>
            </thead>
            <tbody>
              {players.map((p, i) => {
                // Scale the bar across the visible range. For "lower is better"
                // stats the scale flips so the leader still gets the longest bar.
                const span = max - min || 1;
                const share = data.stat.higher_is_better
                  ? (p.value - min) / span
                  : (max - p.value) / span;

                return (
                  <tr key={p.player_id}>
                    <td className="rank">{i + 1}</td>
                    <td className="shot">
                      <img
                        src={`https://cdn.nba.com/headshots/nba/latest/1040x760/${p.player_id}.png`}
                        alt=""
                      />
                    </td>
                    <td className="name">
                      <strong>{p.player_name}</strong>
                      {p.all_star === 1 && <span className="tag star">All-Star</span>}
                      <span className={`tag ${p.fa_type.toLowerCase()}`}>
                        {p.fa_type}
                      </span>
                      <div className="meta">
                        {p.is_signed ? `Signed with ${p.new_team}` : "Unsigned"}
                        {" · "}
                        {p.ppg} pts / {p.rpg} reb / {p.apg} ast
                      </div>
                    </td>
                    <td>{p.position}</td>
                    <td>{p.age}</td>
                    <td>{p.gp}</td>
                    <td>{p.min}</td>
                    <td className="num value">
                      {p.value}
                      {data.stat.unit}
                    </td>
                    <td className="bar-col">
                      <div className="bar" style={{ width: `${15 + share * 85}%` }} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
