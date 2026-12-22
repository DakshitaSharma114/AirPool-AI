# Database Design

PostgreSQL with the PostGIS extension. Money is stored as integer paise. Timestamps are `timestamptz` (UTC). IDs are UUIDs.

## 1. ER diagram

```mermaid
erDiagram
  USERS ||--o{ TRUSTED_CONTACTS : has
  USERS ||--o{ RIDE_REQUESTS : makes
  USERS ||--o{ GROUP_MEMBERS : joins
  AIRPORTS ||--o{ FLIGHTS : receives
  FLIGHTS ||--o{ RIDE_REQUESTS : used_by
  RIDE_REQUESTS ||--o| GROUP_MEMBERS : becomes
  RIDE_GROUPS ||--o{ GROUP_MEMBERS : contains
  RIDE_GROUPS ||--o{ FARE_QUOTES : priced_by
  RIDE_GROUPS ||--o{ GROUP_EVENTS : logs
  RIDE_GROUPS ||--o{ TRIP_SHARES : shared_by
```

## 2. Tables

### users
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| email | text, unique | |
| password_hash | text | |
| full_name | text | |
| phone | text | |
| gender | text | female, male, other, undisclosed |
| verification_status | text | unverified, pending, verified |
| created_at | timestamptz | |

### trusted_contacts
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK users | |
| name, phone | text | |

### airports
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| code | text, unique | e.g. PNQ |
| name | text | |
| location | geography(Point, 4326) | |

### flights (simulated)
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| flight_no | text | |
| airport_id | uuid FK airports | |
| terminal | text | |
| scheduled_arrival | timestamptz | |
| estimated_arrival | timestamptz | Changing this simulates a delay |
| status | text | scheduled, delayed, landed |

### ride_requests
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK users | |
| flight_id | uuid FK flights | |
| airport_id | uuid FK airports | |
| terminal | text | |
| drop_location | geography(Point, 4326) | |
| drop_label | text | |
| ready_at | timestamptz | Computed by the server |
| max_wait_minutes | int | |
| bags | int | |
| seats_needed | int | Default 1 |
| women_only | boolean | |
| value_of_time_paise_per_min | int | Used by the advisor |
| status | text | pending, matched, cancelled, expired |
| solo_fare_paise | bigint | |
| created_at | timestamptz | |

### ride_groups
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| airport_id | uuid FK airports | |
| status | text | forming, proposed, confirmed, locked, in_trip, completed, cancelled |
| seats | int | Default 4 |
| boot_slots | int | Default 4 |
| route_order | jsonb | Ordered drop stops |
| total_fare_paise | bigint | |
| pickup_at | timestamptz | |
| version | int | Increases on every change |
| created_at | timestamptz | |

### group_members
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| group_id | uuid FK ride_groups | |
| request_id | uuid FK ride_requests | |
| user_id | uuid FK users | |
| drop_sequence | int | Position in route |
| status | text | invited, accepted, declined, cancelled, no_show, dropped_off |
| pin_hash | text | Ride PIN, stored hashed |
| fare_share_paise | bigint | |
| solo_fare_paise | bigint | Copied for quick safety checks |
| accepted_quote_version | int | Which fare quote the member approved |

### fare_quotes
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| group_id | uuid FK ride_groups | |
| version | int | |
| total_paise | bigint | |
| method | text | e.g. shapley_v1 |
| breakdown | jsonb | Per-rider shares and the calculation shown to users |
| created_at | timestamptz | |

### group_events (audit log)
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| group_id | uuid FK ride_groups | |
| type | text | e.g. member_cancelled, fare_changed |
| actor_user_id | uuid, nullable | Null for system actions |
| payload | jsonb | |
| created_at | timestamptz | |

### trip_shares
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| group_id | uuid FK ride_groups | |
| user_id | uuid FK users | |
| token | text, unique | Secret link token |
| expires_at | timestamptz | |

### arrival_stats (simulated demand)
| Column | Type | Notes |
|---|---|---|
| airport_id | uuid FK airports | |
| day_of_week | int | |
| hour | int | |
| requests_per_minute | numeric | Used by the advisor |

Primary key: (airport_id, day_of_week, hour).

## 3. Constraints

- A ride request can be in at most one active group: a unique index on `group_members(request_id)` where status is invited or accepted.
- A user may have only one pending request per flight (partial unique index).
- Fare shares are non-negative, and `fare_share_paise <= solo_fare_paise` is checked in code and by a database check where practical.
- Allowed status values are enforced with check constraints.
- Group changes require the expected `version`; otherwise the update fails.

## 4. Indexes

- GIST index on `ride_requests.drop_location`.
- B-tree on `ride_requests (status, ready_at)` for the matching worker.
- B-tree on `group_members (group_id)` and `(user_id)`.
- B-tree on `group_events (group_id, created_at)`.

## 5. PostGIS usage

- `ST_DWithin` finds drops within a distance of another drop or the main route.
- `ST_Distance` measures solo and group route distances for fares and detour checks.

## 6. Migrations

Managed with Alembic. Each schema change is a numbered migration file committed to Git.

## 7. Implemented in Phase 2

Migration `0001_initial_schema` creates `users`, `airports`, `flights` and `ride_requests` (file: `backend/alembic/versions/0001_initial_schema.py`). Other tables in this document arrive in later phases.

Differences from the plan above:

- `airports` and `ride_requests` store plain `lat` and `lng` columns. The spatial column (`location`, `drop_location`) is a **generated column**: the database derives it from lat and lng, so it can never disagree with them and still gets a GIST index for PostGIS queries.
- `ride_requests` also stores a `flight_no` snapshot, so a request still shows its flight number without joining another module's table.
- `users.email` is stored in lower case, with a database check, so `A@x.com` and `a@x.com` cannot both exist.
- The one-active-request rule is a partial unique index on `(user_id, flight_id)` where status is `pending` or `matched`. It protects against double clicks and races, not only the code check.
- `group_id` on requests arrives with groups in Phase 4. The API already returns `group_id: null`.

Run the migrations with `alembic upgrade head` from the `backend` folder.

## 8. Migration 0002 (Phase 3b)

Adds `drop_distance_km` (double precision, at least 0) and `distance_source` (`road` or `estimate`) to `ride_requests`. Rows created before this migration keep `0` and `estimate`. Apply with `alembic upgrade head`; undo with `alembic downgrade 0001`.
