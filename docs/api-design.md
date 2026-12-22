# API Design

Base path: `/api/v1`. All bodies are JSON. Protected endpoints need `Authorization: Bearer <token>`.

## 1. Conventions

**Error format**

```json
{ "error": { "code": "FARE_EXCEEDS_SOLO", "message": "Human readable text" } }
```

**Common status codes:** 200 OK, 201 Created, 400 invalid input, 401 not logged in, 403 not allowed, 404 not found, 409 conflict (state or version), 422 validation error.

**Rules:** all money is in paise. All times are ISO 8601 UTC. Ownership is checked on the server for every resource.

## 2. REST endpoints

| Area | Method and path | Purpose |
|---|---|---|
| Health | `GET /health` | App and database alive |
| Auth | `POST /auth/register` | Create account |
| | `POST /auth/login` | Returns a token |
| | `GET /auth/me` | Current user |
| Profile | `PATCH /passengers/me` | Update name, phone, gender |
| Verification | `POST /passengers/me/verification` | Simulated ID check |
| Contacts | `GET /passengers/me/trusted-contacts` | List |
| | `POST /passengers/me/trusted-contacts` | Add |
| | `DELETE /passengers/me/trusted-contacts/{id}` | Remove |
| Flights | `GET /flights/{flight_no}` | Landing time and terminal (simulated) |
| Requests | `POST /ride-requests` | Ask for a ride |
| | `GET /ride-requests` | List my requests (newest first) |
| | `GET /ride-requests/{id}` | Status |
| | `DELETE /ride-requests/{id}` | Cancel before matching |
| | `GET /ride-requests/{id}/advice` | Wait-or-go advice |
| Groups | `GET /groups/{id}` | Members, route, fare breakdown |
| | `POST /groups/{id}/accept` | Accept proposal or changed fare |
| | `POST /groups/{id}/decline` | Decline |
| | `POST /groups/{id}/members/me/cancel` | Leave group (idempotent) |
| | `POST /groups/{id}/verify-pin` | PIN check |
| | `GET /groups/{id}/trip` | Live trip progress (confirmed groups only) |
| Safety | `POST /groups/{id}/trip-share` | Create live share link |
| | `GET /share/{token}` | Public read-only trip view |
| Simulator | `GET /sim/overview` | Counts and recent requests (dev only) |
| | `POST /sim/flights/{flight_no}/delay` | Delay a flight (dev only) |
| | `POST /sim/requests/bulk` | Create fake requests (dev only) |
| | `POST /sim/tick` | Advance time and run matching (dev only) |

Simulator endpoints are disabled outside development.

## 3. Example: create a ride request

Request:

```json
POST /api/v1/ride-requests
{
  "flight_no": "AI123",
  "drop_label": "Koregaon Park",
  "drop_lat": 18.5362,
  "drop_lng": 73.8939,
  "bags": 1,
  "max_wait_minutes": 20,
  "women_only": false
}
```

Response (201):

```json
{
  "id": "…",
  "status": "pending",
  "ready_at": "2026-12-18T15:40:00Z",
  "solo_fare_paise": 90000
}
```

The server computes `ready_at` and `solo_fare_paise`. The client cannot set them.

## 4. WebSocket

Connect to `/ws?token=<login token>`. Server messages share one shape:

```json
{ "type": "fare_changed", "group_id": "…", "version": 3, "data": { } }
```

| Type | When |
|---|---|
| `group_proposed` | Matching proposes a group |
| `group_updated` | Members or route changed |
| `fare_changed` | A new fare quote exists |
| `approval_needed` | Fare went up; response required |
| `member_cancelled` | Someone left the group |
| `advice_updated` | New wait-or-go advice |
| `group_locked` | Cab dispatched, no more changes |

Clients do not send business actions over the socket. They use REST. After a reconnect, the client reloads state through REST.

## 5. Security notes

- Passwords are hashed, never stored in plain text.
- Ride PINs are stored hashed.
- Trip share tokens are random and expire.
- Women-only and verification rules are enforced on the server.

## 6. Implemented in Phase 2

| Endpoint | Notes |
|---|---|
| `POST /auth/register` | 201 with the user. 409 `EMAIL_TAKEN`. 422 `VALIDATION_ERROR` (password: 8+ characters with a letter and a number; mobile: 10 digits). |
| `POST /auth/login` | Returns `access_token` and `token_type`. Wrong password and unknown email give the same 401 `INVALID_CREDENTIALS`. |
| `GET /auth/me` | The current user. 401 `NOT_LOGGED_IN` without a valid token. |
| `GET /flights/{flight_no}` | Needs login. 404 `FLIGHT_NOT_FOUND`. Returns `delay_minutes`. |
| `POST /ride-requests` | 201. The server computes `ready_at` and `solo_fare_paise`. 403 `WOMEN_ONLY_NOT_ALLOWED`, 409 `DUPLICATE_REQUEST`. |
| `GET /ride-requests` | My requests, newest first. |
| `GET /ride-requests/{id}` | 404 for other people's requests, so their existence is not revealed. |
| `DELETE /ride-requests/{id}` | Cancels a pending request. 409 `NOT_CANCELLABLE` otherwise. Returns the updated request. |

Tokens last 8 hours (`ACCESS_TOKEN_MINUTES`). Refresh tokens, logout on the server and rate limiting on login are not built yet.

Interactive docs while the API runs: http://localhost:8000/docs

## 7. Implemented in Phase 3a: places and map

| Endpoint | Notes |
|---|---|
| `GET /places/search?q=...&lat=...&lng=...` | Needs login. `q` is 3 to 100 characters. `lat` and `lng` are optional and must be given together; they bias results toward that point. Returns `[{label, lat, lng}]`. |
| `GET /places/reverse?lat=...&lng=...` | Needs login. Returns the address of a point. If nothing is known there, the label is `Pinned location (lat, lng)`. |

Errors: 429 `RATE_LIMITED` (30 searches per user per minute), 503 `PLACES_UNAVAILABLE` (the free provider is busy or down; the app tells the user to tap the map instead).

Also changed:

- `GET /flights/{flight_no}` now includes an `airport` object (`code`, `name`, `lat`, `lng`) so the map can centre on it.
- `POST /ride-requests` returns 422 `DROP_TOO_CLOSE` (less than 1 km from the airport) or `DROP_TOO_FAR` (more than 150 km).

Search results come from Photon (photon.komoot.io), a free OpenStreetMap geocoder. Results are cached for 24 hours, all users share one call per second to the provider, and search text is never logged.

## 8. Implemented in Phase 3b: road distances

`POST /ride-requests` now also returns:

| Field | Meaning |
|---|---|
| `drop_distance_km` | Distance from the airport to the drop-off. |
| `distance_source` | `road` when a real route came from OpenRouteService, or `estimate` (straight line x 1.3) when no key is set, the free quota is used up, or the provider failed. |

The fare (`solo_fare_paise`) is based on this distance. The 1 km minimum and 150 km maximum drop-off rules still use the straight-line distance, so invalid requests never spend routing quota.

Protections: routes are cached for a week (same trip within about 10 m), at most 30 provider calls per minute and 1,500 per day (the free plan allows more), and after 3 failures in a row the provider is skipped for 60 seconds. A provider problem never fails a request.
