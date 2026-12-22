# Architecture

## 1. Style: modular monolith

One application, one database, one deployment. Inside it, the code is split into modules with clear boundaries. This keeps development and debugging simple for a small team while allowing a later split into services if needed.

## 2. System diagram

```
  Browser (HTML + CSS + vanilla JS)
      |  REST (JSON)              |  WebSocket
      v                           v
  +-------------------------------------------------+
  |            FastAPI application                  |
  |  api layer: routers (receive + validate)        |
  |  modules: auth, passengers, flights, requests,  |
  |     matching, pricing, rides, advisor,          |
  |     realtime, safety, simulator                 |
  |  background worker: matching every ~20 s        |
  +------------------------+------------------------+
                           |
                           v
               PostgreSQL + PostGIS
```

## 3. Components

| Component | Responsibility |
|---|---|
| Frontend | Displays data and sends user actions. Contains no business rules. |
| API layer | Validates input, calls a service, returns JSON. |
| Modules | Business logic. Each module owns its tables. |
| Matching worker | Periodically groups waiting passengers (see matching-algorithm.md). |
| Realtime hub | Tracks connected WebSocket clients and pushes events. |
| Database | Stores all state. PostGIS handles locations and distances. |
| Simulator | Fake flights, delays and passengers for development and demos. |

## 4. Modules

| Module | Owns |
|---|---|
| `auth` | Registration, login, tokens |
| `passengers` | Profile, verification status, trusted contacts |
| `flights` | Simulated flights and delays |
| `requests` | Ride requests and their lifecycle |
| `matching` | Candidate generation, scoring, OR-Tools optimizer, worker |
| `pricing` | Solo fare, Shapley split, fare quotes |
| `rides` | Groups, members, state machine, regrouping |
| `advisor` | Wait-or-go recommendation |
| `realtime` | WebSocket hub and events |
| `safety` | Ride PIN, trip sharing |
| `simulator` | Development-only controls |

Every module has the same files:

- `router.py`: URLs
- `service.py`: rules
- `repository.py`: SQL
- `schemas.py`: data shapes in and out

## 4a. Design rules

1. **One direction of calls:** router -> service -> repository -> database. No layer is skipped.
2. **Modules interact only through service functions**, never through each other's tables.
3. **Pure logic stays pure:** fare maths, scoring and advisor maths are plain functions with no database access.
4. **Money is integer paise.**
5. **Times are stored in UTC.**
6. **The server is authoritative.** The browser never calculates fares or enforces permissions.

## 5. Real-time design

- Clients connect to `/ws` with their login token.
- Events are sent only after the database transaction commits.
- On reconnect, the client fetches current state through REST, so missed events do not matter. `group_events` is the history.
- Connections are held in memory in one process. This is a deliberate limit of the no-Redis decision. Running several servers would need a shared message broker.

## 6. Cross-cutting concerns

| Concern | Decision |
|---|---|
| Authentication | Token-based (JWT), standard password hashing library |
| Authorization | Checked in services: a user may only access their own requests and groups |
| Migrations | Alembic |
| Configuration | Environment variables, read in `config.py` |
| Time | A `clock` helper so tests can control time |
| Errors | One error format across the API (see api-design.md) |
| Concurrency | Row locks and a version number on groups |

## 7. External services

The project uses free services wherever they exist. Each sits behind one small module, so a provider can be replaced by changing one file and one setting.

| Need | Service | Status |
|---|---|---|
| Map tiles | OpenStreetMap tile server (fine for development; use a tile provider for real traffic) | In use |
| Address search and reverse lookup | Photon (photon.komoot.io), shared by all users through our cache and throttle | In use |
| Road distances | OpenRouteService free plan (about 2,000 directions requests per day), with straight-line fallback | In use when `ORS_API_KEY` is set (Phase 3b) |
| Flight status | A free-tier flight API (a few hundred lookups a month), cached, with manual landing time as fallback | Planned (Phase 3c) |
| Payments | Not used | Out of scope |

Every provider has fair-use or quota limits. We cache, throttle per provider and per user, and degrade gracefully (for example, "tap the map instead") rather than fail.

**Privacy:** real locations are personal data. We store only the chosen drop-off point, never a track of where someone has been, and we do not log search text.

## 8. Planned folder structure

```
airpool-ai/
  README.md
  docker-compose.yml
  .gitignore
  .github/workflows/ci.yml
  docs/
  backend/
    pyproject.toml
    alembic/
    app/
      main.py  config.py  db.py
      core/        money.py geo.py clock.py security.py errors.py
      modules/
        auth/ passengers/ flights/ requests/ matching/
        pricing/ rides/ advisor/ realtime/ safety/ simulator/
    tests/
      unit/  integration/  e2e/
  frontend/
    index.html  login.html  request.html  ride.html
    css/  js/ (api.js, ws.js, auth.js, pages/)
```

## 9. Optional later extension

An LLM assistant (roadmap Phase 9) that can explain changes and help regroup riders. It may only call existing service functions. It must never calculate fares itself or move a rider without approval. This is optional and not part of the core design.
