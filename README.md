# AirPool AI

AirPool AI matches passengers who land at the same airport and are travelling in similar directions, puts them in one cab, and splits the fare fairly.

> **Status:** Phases 0 to 3b complete: project setup, fare engine and advisor maths, database with migrations, register and login, ride requests, a real map with address search and location sharing, and road distances. Next: real flight data, then matching. See [docs/development-roadmap.md](docs/development-roadmap.md).

## The problem

A solo airport cab costs, for example, ₹900. Other passengers from the same flight wave are often going the same way, but there is no easy way to find them, agree on timing, or split the bill fairly. AirPool AI automates that.

## Main features

- **Ready-time matching:** groups passengers by when they will actually be at the pickup point (flight delay, walking time, baggage wait), not by booking time.
- **Fair fare split:** Shapley-value allocation. Nobody pays more than riding solo. The calculation is shown to every passenger.
- **Wait-or-go advice:** a probability-based recommendation on whether waiting for another rider is worth it.
- **Fit check:** seats and luggage are both counted.
- **Cancellation and regrouping:** if someone cancels or is late, the group is recalculated and affected riders approve any fare increase.
- **Safety:** verified users, women-only option, ride PIN, trusted contacts and live trip sharing.
- **Real-time updates** over WebSockets.

## Technology (fixed)

| Area | Choice |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript only |
| Backend | Python, FastAPI |
| Database | PostgreSQL with PostGIS |
| Real time | WebSockets |
| Optimization | Google OR-Tools (CP-SAT) |
| Testing | Pytest, Playwright (Python) |
| Version control | Git, GitHub |

**Not used:** React, Vue, Angular, TypeScript, Bootstrap, Tailwind, Redis.

## Architecture in one paragraph

A **modular monolith**: one FastAPI application and one PostgreSQL database, with the code split into modules (auth, passengers, flights, requests, matching, pricing, rides, advisor, realtime, safety, simulator). A background worker inside the app runs matching about every 20 seconds. Flights, maps and payments are simulated, so no paid APIs are needed.

## Documentation

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | System design, modules, rules, folder structure |
| [docs/database-design.md](docs/database-design.md) | ER diagram, tables, constraints |
| [docs/api-design.md](docs/api-design.md) | REST endpoints, WebSocket events |
| [docs/matching-algorithm.md](docs/matching-algorithm.md) | How passengers are grouped |
| [docs/fare-allocation.md](docs/fare-allocation.md) | How the fare is split, plus wait-or-go and regrouping fare rules |
| [docs/development-roadmap.md](docs/development-roadmap.md) | Phases, deliverables, testing strategy |

## Planned folder structure

```
airpool-ai/
  README.md
  docker-compose.yml
  .github/workflows/ci.yml
  docs/
  backend/
    app/ (main.py, config.py, db.py, core/, modules/)
    alembic/
    tests/ (unit/, integration/, e2e/)
  frontend/ (html pages, css/, js/)
```

## Getting started

You need Git, Python 3.11 or newer, and Docker Desktop.

**1. Start the database** (PostgreSQL with PostGIS)

```
docker compose up -d db
```

**2. Install and test the backend**

```
cd backend
python -m venv .venv
```

Activate the environment: on Windows PowerShell run `.venv\Scripts\Activate.ps1`; on macOS or Linux run `source .venv/bin/activate`. Then:

```
pip install -e ".[dev]"
pytest
ruff check .
```

Tests that need the database are skipped if it is not running.

**3. Create the tables and demo data**

Still in `backend`, with the virtual environment active:

```
alembic upgrade head
python scripts/seed_demo.py
```

The first command builds the database tables. The second adds a demo airport and three flights (`AI123`, `6E204`, `UK881`) landing soon. Run the seed script again any time to refresh their times.

**4. Run the API**

```
uvicorn app.main:app --reload
```

Open http://localhost:8000/api/v1/health. You should see `"status": "ok"` with a PostGIS version. Interactive API docs are at http://localhost:8000/docs.

**5. Run the frontend**

In a second terminal:

```
cd frontend
python -m http.server 8080
```

Open http://localhost:8080. The frontend now talks to the real API by default, so keep the backend running and register a new account. To try the old offline demo data instead, add `?mock=1` to any page address (for example `http://localhost:8080/login.html?mock=1`), and `?mock=0` to switch back.

Location sharing needs `localhost` or https, and your browser will ask permission. Address search uses the free Photon server, which needs internet.

**Try the fare engine:** from `backend`, run `python scripts/fare_demo.py`.

**Road distances (optional, free):** create an account at https://account.heigit.org, make an API key, and add `ORS_API_KEY=your-key` to `backend/.env`. Then run `python scripts/check_routing.py` to test it with one real request. Without a key the app still works and says "estimate" instead of "by road".

**Configuration:** copy `.env.example` to `backend/.env` to change settings. Never commit `.env`.

## Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) starts a PostGIS database, then runs `ruff` and `pytest` on every push and pull request.
