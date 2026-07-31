import { useState } from "react";
import Leaderboard from "./Leaderboard";
import TeamReport from "./TeamReport";
import TeamOffseason from "./TeamOffseason";
import TeamSignings from "./TeamSignings";
import TeamTrades from "./TeamTrades";
import "./App.css";

export default function App() {
  // Which of the four views is showing.
  const [view, setView] = useState("leaders");

  return (
    <div className="page">
      <header>
        <h1>Best Available</h1>
        <p className="sub">
          2026 NBA free agents, measured against the 2025-26 season.
        </p>
      </header>

      <nav className="tabs">
        <button
          className={view === "leaders" ? "on" : ""}
          onClick={() => setView("leaders")}
        >
          Leaderboard
        </button>
        <button
          className={view === "needs" ? "on" : ""}
          onClick={() => setView("needs")}
        >
          Team Needs
        </button>
        <button
          className={view === "signings" ? "on" : ""}
          onClick={() => setView("signings")}
        >
          Team Signings
        </button>
        <button
          className={view === "trades" ? "on" : ""}
          onClick={() => setView("trades")}
        >
          Team Trades
        </button>
        <button
          className={view === "offseason" ? "on" : ""}
          onClick={() => setView("offseason")}
        >
          Offseason Grade
        </button>
      </nav>

      {view === "leaders" && <Leaderboard />}
      {view === "needs" && <TeamReport />}
      {view === "signings" && <TeamSignings />}
      {view === "trades" && <TeamTrades />}
      {view === "offseason" && <TeamOffseason />}

      <footer>
        Free agents: NBA.com tracker &middot; Stats: NBA Stats API (2025-26
        regular season) &middot; Minimum 20 games and 10 minutes per game.
      </footer>
    </div>
  );
}
