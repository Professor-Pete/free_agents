# NBA Free Agent Tracker

Five views on the 2026 NBA offseason, all measured against the 2025-26 season. A
leaderboard ranks the available free agents by whichever advanced stat you pick. A
report card grades a team in six categories, shows where its depth chart is thin, and
recommends free agents who fit both. Three more views grade what a team has actually
done this summer: its signings, its trades — both sides of every deal — and a combined
offseason grade with a short written explanation of how it got there.

The grades score fit rather than talent. They answer "did this address what the team
needed," which means a good team with few holes tends to grade lower by construction,
and the same player can grade differently for two teams. Free agents come from NBA.com's
tracker joined to the stats API on real player IDs, trades are recovered from roster
acquisition notes, and it all lands in SQLite. FastAPI runs the joins and the grading,
React renders it.

## Running it

```bash
pip install -r backend/requirements.txt && npm install --prefix frontend
```

```bash
cd backend && uvicorn main:app --reload
```

```bash
npm run dev --prefix frontend
```

Then open http://localhost:5173, or http://localhost:8000/docs for the API. The database
is checked in, so there's nothing to scrape first — `python build_db.py` rebuilds it, and
takes a year argument if you want a different offseason.
