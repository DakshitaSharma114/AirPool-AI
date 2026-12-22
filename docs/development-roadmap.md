# Development Roadmap and Testing Strategy

Times assume part-time work. Each phase ends with something runnable.

## 1. Phases

| Phase | Build | Done when | Rough time |
|---|---|---|---|
| 0 | Git repo, Docker with PostgreSQL + PostGIS, minimal FastAPI app, CI | `GET /health` works and CI is green | 3-4 days |
| 1 | Pure logic: fare engine, geo helpers, advisor maths, Pytest | All fare properties pass | 1 week |
| 2 | Database and migrations, register and login, ride request API | A user can register and create a request through the API | 1-2 weeks |
| 3a | Real map, address search, share my location, drop-off pin | A rider picks a real destination on a real map | done |
| 3b | Road distances from OpenRouteService in fares | Fares use road distance, with a labelled fallback | done (single trips; multi-stop group routes come with matching) |
| 3c | Real flight lookup from a free-tier API, cached, with manual landing time | A real flight number returns its landing time | 1 week |
| 3 | Frontend v1: login, request form, status page | The browser flow works against the API | done |
| 4 | Matching v1: filters, scoring, OR-Tools, worker | Simulated requests are grouped correctly | 2 weeks |
| 5 | WebSockets: proposals, accept and decline, live updates | Two browsers see live changes | 1 week |
| 6 | Cancellation, regrouping, state machine | All cancellation cases pass tests | 1-2 weeks |
| 7 | Wait-or-go advisor, safety (PIN, contacts, trip share) | Advice updates live; PIN and share link work | 1 week |
| 8 | Simulator, Playwright tests, README polish, demo | Full demo runs from a clean setup | 1 week |
| 9 (optional) | LLM assistant using existing services only | Explains changes without bypassing rules | 1-2 weeks |

## 2. Testing strategy

| Level | Tool | Covers |
|---|---|---|
| Unit | Pytest | Fare, scoring, detour, advisor, state machine, rounding |
| Integration | Pytest + PostGIS test database in Docker | Endpoints, SQL, matching on real data, WebSocket messages |
| End to end | Playwright (Python, `pytest-playwright`) | Real browsers with two passengers |

### Key checks

- Fare shares sum exactly to the total; none negative or above solo.
- Reordering riders does not change shares.
- Women-only, seat and luggage limits are never broken.
- Invalid state transitions are rejected.
- Two simultaneous cancellations do not corrupt a group.
- A flight delay changes ready time and regroups passengers.
- Matching 200 simulated requests is fast and valid.

### Habits

- A `clock` helper replaces real time in tests.
- The simulator generates reproducible test data.
- GitHub Actions runs unit and integration tests on every push, and Playwright on pull requests.
- Aim for very high coverage on pure logic and sensible coverage elsewhere.

## 3. Git workflow

- `main` is always working.
- One branch per feature, merged through a pull request.
- Small commits with clear messages.
- Migrations and documentation changes are committed with the code they belong to.

## 4. Definition of done for any task

- Tests written and passing.
- Documentation updated if behaviour or API changed.
- No business rules in the frontend.
- Code reviewed against the design rules in architecture.md.

## 5. Approved decisions

| Decision | Choice |
|---|---|
| Playwright language | Python (`pytest-playwright`) |
| Redis | Not used; WebSocket state in memory |
| External services | Simulated flights, maps and payments |
| Migrations | Alembic |
| Authentication | Token-based (JWT) |
| LLM assistant | Optional Phase 9 |
