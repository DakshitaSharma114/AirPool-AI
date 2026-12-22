// API client for the future FastAPI backend (see docs/api-design.md).
// Every page talks to the server only through this file.

// Demo mode (no server needed) is OFF by default: the app talks to the real FastAPI backend.
// Open any page with ?mock=1 to switch demo mode on in this browser, and ?mock=0 to switch it off.
function demoModeOn() {
  try {
    const flag = new URLSearchParams(location.search).get("mock");
    if (flag === "1") localStorage.setItem("airpool_mock", "1");
    if (flag === "0") localStorage.removeItem("airpool_mock");
    return localStorage.getItem("airpool_mock") === "1";
  } catch { return false; }
}

export const config = {
  baseUrl: "http://localhost:8000/api/v1",
  timeoutMs: 10000,
  useMock: demoModeOn(),
  // Map. The public OpenStreetMap tile server is fine while developing; for real traffic use a
  // tile provider and put its address here. Attribution must stay visible.
  tileUrl: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
  tileAttribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  defaultCenter: { lat: 20.5937, lng: 78.9629, zoom: 5 }, // India, until we know better
};

const TOKEN_KEY = "airpool_token";

export function getToken() {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}
export function setToken(token) {
  try { localStorage.setItem(TOKEN_KEY, token); } catch { /* storage blocked */ }
}
export function clearToken() {
  try { localStorage.removeItem(TOKEN_KEY); } catch { /* storage blocked */ }
}

// One error type for the whole app: matches the API error format.
export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request(path, { method = "GET", body, auth = true } = {}) {
  if (config.useMock) return mockRequest(path, { method, body });
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), config.timeoutMs);

  let response;
  try {
    response = await fetch(config.baseUrl + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the server. Check your connection and try again.");
  } finally {
    clearTimeout(timer);
  }

  let data = null;
  try { data = await response.json(); } catch { /* empty or non-JSON body */ }

  if (!response.ok) {
    if (response.status === 401) {
      clearToken();
      window.dispatchEvent(new CustomEvent("airpool:unauthorized"));
    }
    throw new ApiError(
      response.status,
      data?.error?.code ?? "HTTP_ERROR",
      data?.error?.message ?? `Request failed (${response.status}).`
    );
  }
  return data;
}

// Endpoint wrappers. Names and paths follow docs/api-design.md.
export const api = {
  auth: {
    register: (payload) => request("/auth/register", { method: "POST", body: payload, auth: false }),
    login: async (payload) => {
      const data = await request("/auth/login", { method: "POST", body: payload, auth: false });
      if (data?.access_token) setToken(data.access_token);
      return data;
    },
    me: () => request("/auth/me"),
    logout: () => clearToken(),
  },
  passengers: {
    update: (payload) => request("/passengers/me", { method: "PATCH", body: payload }),
    verify: () => request("/passengers/me/verification", { method: "POST" }),
    contacts: () => request("/passengers/me/trusted-contacts"),
    addContact: (payload) => request("/passengers/me/trusted-contacts", { method: "POST", body: payload }),
    removeContact: (id) => request(`/passengers/me/trusted-contacts/${id}`, { method: "DELETE" }),
  },
  flights: {
    get: (flightNo) => request(`/flights/${encodeURIComponent(flightNo)}`),
  },
  rideRequests: {
    list: () => request("/ride-requests"),
    create: (payload) => request("/ride-requests", { method: "POST", body: payload }),
    get: (id) => request(`/ride-requests/${id}`),
    cancel: (id) => request(`/ride-requests/${id}`, { method: "DELETE" }),
    advice: (id) => request(`/ride-requests/${id}/advice`),
  },
  places: {
    search: (query, near) => {
      const params = new URLSearchParams({ q: query });
      if (near) { params.set("lat", near.lat.toFixed(4)); params.set("lng", near.lng.toFixed(4)); }
      return request(`/places/search?${params}`);
    },
    reverse: (lat, lng) => request(`/places/reverse?lat=${lat}&lng=${lng}`),
  },
  groups: {
    get: (id) => request(`/groups/${id}`),
    accept: (id) => request(`/groups/${id}/accept`, { method: "POST" }),
    decline: (id) => request(`/groups/${id}/decline`, { method: "POST" }),
    leave: (id) => request(`/groups/${id}/members/me/cancel`, { method: "POST" }),
    verifyPin: (id, pin) => request(`/groups/${id}/verify-pin`, { method: "POST", body: { pin } }),
    tripShare: (id) => request(`/groups/${id}/trip-share`, { method: "POST" }),
    trip: (id) => request(`/groups/${id}/trip`),
  },
  share: {
    get: (token) => request(`/share/${encodeURIComponent(token)}`, { auth: false }),
  },
  sim: { // development only: the real backend disables these outside development
    overview: () => request("/sim/overview"),
    addRequests: (count) => request("/sim/requests/bulk", { method: "POST", body: { count } }),
    delayFlight: (flightNo, minutes) => request(`/sim/flights/${flightNo}/delay`, { method: "POST", body: { minutes } }),
    tick: () => request("/sim/tick", { method: "POST" }),
  },
};

// ---------- Demo mode (DEMO DATA ONLY) ----------
// Pretends to be the backend so pages can be built and tested without a server.
// Accounts live in this browser's localStorage and passwords are NOT protected.
const DEMO_USERS_KEY = "airpool_demo_users";
const DEMO_USER = {
  id: "demo-1", email: "demo@airpool.test", password: "Demo@1234",
  full_name: "Demo Rider", phone: "9876543210", gender: "female", verification_status: "verified",
};
const wait = (ms = 700) => new Promise((resolve) => setTimeout(resolve, ms));

function demoUsers() {
  try {
    const saved = JSON.parse(localStorage.getItem(DEMO_USERS_KEY));
    if (Array.isArray(saved) && saved.length) return saved;
  } catch { /* fall through to the seed user */ }
  return [DEMO_USER];
}
function saveDemoUsers(users) {
  try { localStorage.setItem(DEMO_USERS_KEY, JSON.stringify(users)); } catch { /* storage blocked */ }
}
const publicUser = ({ password, ...rest }) => rest;


// Demo flights and ride requests (DEMO DATA ONLY)
const DEMO_FLIGHTS = {
  AI123: { airline: "Demo Air", terminal: "T1", offsetMin: 40, delayMin: 0 },
  "6E204": { airline: "Demo Jet", terminal: "T2", offsetMin: 30, delayMin: 25 },
  UK881: { airline: "Demo Wings", terminal: "T1", offsetMin: 55, delayMin: 0 },
};
const DEMO_ZONE_KM = { "Zone A, near the airport": 12, "Zone B, mid-route": 20, "Zone C, city centre": 30 };
const DEMO_REQUESTS_KEY = "airpool_demo_requests";

function demoFlight(flightNo) {
  const f = DEMO_FLIGHTS[flightNo];
  if (!f) return null;
  const now = new Date();
  now.setSeconds(0, 0);
  const delayMin = f.delayMin + (demoDelays()[flightNo] || 0);
  const scheduled = new Date(now.getTime() + f.offsetMin * 60000);
  const estimated = new Date(scheduled.getTime() + delayMin * 60000);
  return {
    flight_no: flightNo, airline: f.airline, terminal: f.terminal,
    scheduled_arrival: scheduled.toISOString(), estimated_arrival: estimated.toISOString(),
    status: delayMin ? "delayed" : "scheduled", delay_minutes: delayMin, airport: DEMO_AIRPORT,
  };
}
function demoRequests() {
  try { return JSON.parse(localStorage.getItem(DEMO_REQUESTS_KEY)) || []; } catch { return []; }
}
function saveDemoRequests(list) {
  try { localStorage.setItem(DEMO_REQUESTS_KEY, JSON.stringify(list)); } catch { /* storage blocked */ }
}
function demoCurrentUser(users) {
  const id = (getToken() || "").replace("demo-token:", "");
  const user = users.find((u) => u.id === id);
  if (!user) throw new ApiError(401, "NOT_LOGGED_IN", "Please log in again.");
  return user;
}
const publicRequest = (r) => ({ ...r, created_at: new Date(r.created_at).toISOString() });


// Demo groups: built from the rider's own request plus two made-up co-riders (DEMO DATA).
const DEMO_GROUPS_KEY = "airpool_demo_groups";
const kmToZone = (km) => Object.keys(DEMO_ZONE_KM).find((k) => DEMO_ZONE_KM[k] === km) ?? "Zone C, city centre";
function groupStates() {
  try { return JSON.parse(localStorage.getItem(DEMO_GROUPS_KEY)) || {}; } catch { return {}; }
}
function saveGroupStates(states) {
  try { localStorage.setItem(DEMO_GROUPS_KEY, JSON.stringify(states)); } catch { /* storage blocked */ }
}

// Each stretch of road is split among the riders still in the cab (in whole paise).
function demoFare(riders) {
  const sorted = [...riders].sort((a, b) => a.km - b.km);
  const shares = Object.fromEntries(riders.map((r) => [r.name, 0]));
  const segments = [];
  let last = 0;
  sorted.forEach((rider, i) => {
    if (rider.km === last) return;
    const onBoard = sorted.slice(i);
    const cost = (rider.km - last) * 3000;
    const base = Math.floor(cost / onBoard.length);
    let extra = cost - base * onBoard.length; // leftover paise go to the first riders
    onBoard.forEach((o) => { shares[o.name] += base + (extra-- > 0 ? 1 : 0); });
    segments.push({ from_km: last, to_km: rider.km, riders: onBoard.map((o) => o.name), cost_paise: cost, each_paise: base });
    last = rider.km;
  });
  return { shares, segments, total: last * 3000 };
}

function buildDemoGroup(request, status) {
  const myKm = request.drop_km ?? DEMO_ZONE_KM[request.drop_label] ?? 30;
  const others = request.women_only
    ? [{ name: "Asha", km: 30, bags: 1 }, { name: "Meena", km: 20, bags: 1 }]
    : [{ name: "Asha", km: 30, bags: 1 }, { name: "Ravi", km: 30, bags: 1 }];
  const riders = [{ name: "You", km: myKm, bags: request.bags, is_you: true }, ...others];
  const fare = demoFare(riders);
  const group = {
    id: `grp-${request.id}`, status, flight_no: request.flight_no, terminal: request.terminal,
    pickup_at: new Date(new Date(request.ready_at).getTime() + 5 * 60000).toISOString(),
    pickup_point: `Terminal ${request.terminal}, bay 3 (demo)`, women_only: request.women_only,
    seats: 4, boot_slots: 4, bags_total: riders.reduce((n, r) => n + r.bags, 0),
    total_fare_paise: fare.total, quote_version: 1, segments: fare.segments,
    members: riders.map((r) => ({
      name: r.name, is_you: Boolean(r.is_you), verified: true, bags: r.bags, km: r.km,
      drop_label: r.is_you ? request.drop_label : kmToZone(r.km),
      status: r.is_you ? (status === "proposed" ? "invited" : status === "confirmed" ? "accepted" : status) : "accepted",
      share_paise: fare.shares[r.name], solo_paise: r.km * 3000,
    })),
  };
  if (status === "confirmed") group.pin = String(request.id.replace(/\D/g, "")).slice(-4).padStart(4, "0");
  return group;
}

function mockGroups(path, method, users, body) {
  const me = demoCurrentUser(users);
  const match = path.match(/^\/groups\/([^/]+)(\/accept|\/decline|\/members\/me\/cancel|\/trip|\/trip-share|\/verify-pin)?$/);
  const requests = demoRequests();
  const request = match && requests.find((r) => `grp-${r.id}` === match[1] && r.user_id === me.id);
  if (!request) throw new ApiError(404, "GROUP_NOT_FOUND", "We could not find that group.");
  const states = groupStates();
  const status = states[match[1]] || "proposed";
  const action = match[2];
  if (!action) return buildDemoGroup(request, status);
  if (["/trip", "/trip-share", "/verify-pin"].includes(action)) {
    if (status !== "confirmed") throw new ApiError(409, "NOT_CONFIRMED", "This opens once your group is confirmed.");
    const group = buildDemoGroup(request, status);
    if (action === "/trip") return demoTrip(group);
    if (action === "/verify-pin") {
      if (body?.pin !== group.pin) throw new ApiError(422, "WRONG_PIN", "That PIN does not match this ride.");
      return { verified: true };
    }
    const token = `share-${Math.random().toString(36).slice(2, 10)}`;
    const shares = demoShares();
    shares[token] = group.id;
    saveDemoShares(shares);
    return { token, path: `trip-tracking.html?share=${token}`, expires_at: new Date(Date.now() + 6 * 3600000).toISOString() };
  }
  if (method !== "POST") throw new ApiError(405, "METHOD_NOT_ALLOWED", "Not allowed.");

  if (action === "/members/me/cancel") {
    if (status !== "confirmed") throw new ApiError(409, "INVALID_STATE", "You can only leave a confirmed group.");
    states[match[1]] = "left";
  } else {
    if (status !== "proposed") throw new ApiError(409, "INVALID_STATE", "This group has already been answered.");
    if (action === "/accept") states[match[1]] = "confirmed";
    if (action === "/decline") { // back to matching: the group can be proposed again
      delete states[match[1]];
      request.status = "pending";
      request.created_at = Date.now();
      delete request.group_id;
      saveDemoRequests(requests);
      saveGroupStates(states);
      return buildDemoGroup(request, "declined");
    }
  }
  saveGroupStates(states);
  return buildDemoGroup(request, states[match[1]]);
}


// Demo account, trips, sharing and simulator (DEMO DATA ONLY)
const TRIP_SECONDS = 60; // a demo trip lasts one minute
const store = (key, fallback) => { try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; } };
const put = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage blocked */ } };
const demoDelays = () => store("airpool_demo_delays", {});
const demoShares = () => store("airpool_demo_shares", {});
const saveDemoShares = (v) => put("airpool_demo_shares", v);

function demoTrip(group) {
  const starts = store("airpool_demo_trips", {});
  if (!starts[group.id]) { starts[group.id] = Date.now(); put("airpool_demo_trips", starts); }
  const progress = Math.min(1, (Date.now() - starts[group.id]) / (TRIP_SECONDS * 1000));
  const routeKm = Math.max(...group.members.map((m) => m.km));
  const doneKm = progress * routeKm;
  const stops = [...group.members].sort((a, b) => a.km - b.km).map((m) => ({
    name: m.name, is_you: m.is_you, drop_label: m.drop_label, km: m.km, status: doneKm >= m.km ? "dropped_off" : "upcoming",
  }));
  const next = stops.find((s) => s.status === "upcoming");
  if (next) next.status = "next";
  return {
    group_id: group.id, flight_no: group.flight_no, status: progress >= 1 ? "completed" : "in_trip", progress,
    route_km: routeKm, remaining_km: Math.round(routeKm - doneKm), eta_seconds: Math.round(TRIP_SECONDS * (1 - progress)), stops,
  };
}

function mockAccount(path, method, body, users) {
  if (!path.startsWith("/passengers/me")) return undefined;
  const me = demoCurrentUser(users);
  if (path === "/passengers/me" && method === "PATCH") {
    ["full_name", "phone", "gender"].forEach((k) => { if (body[k] !== undefined) me[k] = body[k]; });
    saveDemoUsers(users);
    return publicUser(me);
  }
  if (path === "/passengers/me/verification" && method === "POST") {
    if (me.verification_status === "verified") throw new ApiError(409, "ALREADY_VERIFIED", "You are already verified.");
    me.verification_status = "verified";
    saveDemoUsers(users);
    return publicUser(me);
  }
  me.contacts = me.contacts || [];
  if (path === "/passengers/me/trusted-contacts" && method === "GET") return me.contacts;
  if (path === "/passengers/me/trusted-contacts" && method === "POST") {
    if (me.contacts.length >= 3) throw new ApiError(409, "TOO_MANY_CONTACTS", "You can add up to 3 trusted contacts. Remove one first.");
    const contact = { id: `c-${Date.now()}`, name: body.name, phone: body.phone };
    me.contacts.push(contact);
    saveDemoUsers(users);
    return contact;
  }
  const one = path.match(/^\/passengers\/me\/trusted-contacts\/([^/]+)$/);
  if (one && method === "DELETE") {
    me.contacts = me.contacts.filter((c) => c.id !== one[1]);
    saveDemoUsers(users);
    return { deleted: true };
  }
  return undefined;
}

function mockExtras(path, method, body) {
  const shared = path.match(/^\/share\/(.+)$/); // public: no login needed
  if (shared) {
    const groupId = demoShares()[decodeURIComponent(shared[1])];
    const request = groupId && demoRequests().find((r) => `grp-${r.id}` === groupId);
    if (!request) throw new ApiError(404, "SHARE_NOT_FOUND", "This share link is invalid or has expired.");
    const trip = demoTrip(buildDemoGroup(request, "confirmed"));
    return { ...trip, group_id: undefined, stops: trip.stops.map((s) => ({ ...s, is_you: false })) };
  }
  if (!path.startsWith("/sim/")) return undefined;
  const list = demoRequests();
  if (path === "/sim/overview") {
    const count = (s) => list.filter((r) => r.status === s).length;
    return {
      counts: { pending: count("pending"), matched: count("matched"), cancelled: count("cancelled"),
        groups_confirmed: Object.values(groupStates()).filter((v) => v === "confirmed").length },
      delays: demoDelays(),
      requests: [...list].reverse().slice(0, 10).map((r) => ({
        id: r.id, rider: r.user_id.startsWith("sim-") ? "Simulated rider" : "Demo account",
        flight_no: r.flight_no, drop_label: r.drop_label, status: r.status,
      })),
    };
  }
  if (path === "/sim/requests/bulk" && method === "POST") {
    const zones = Object.keys(DEMO_ZONE_KM);
    const flights = Object.keys(DEMO_FLIGHTS);
    const count = Math.max(1, Math.min(20, Number(body.count) || 5));
    for (let i = 0; i < count; i++) {
      list.push({ id: `req-sim-${Date.now()}-${i}`, user_id: `sim-${i}`, flight_no: flights[i % 3], terminal: "T1",
        drop_label: zones[i % 3], bags: i % 3, women_only: false, max_wait_minutes: 20,
        ready_at: new Date(Date.now() + 30 * 60000).toISOString(), solo_fare_paise: DEMO_ZONE_KM[zones[i % 3]] * 3000,
        status: "pending", created_at: Date.now() });
    }
    saveDemoRequests(list);
    return { created: count };
  }
  const delay = path.match(/^\/sim\/flights\/([^/]+)\/delay$/);
  if (delay && method === "POST") {
    const no = decodeURIComponent(delay[1]).toUpperCase();
    if (!DEMO_FLIGHTS[no]) throw new ApiError(404, "FLIGHT_NOT_FOUND", "Unknown demo flight.");
    const delays = demoDelays();
    delays[no] = (delays[no] || 0) + (Number(body.minutes) || 10);
    put("airpool_demo_delays", delays);
    return demoFlight(no);
  }
  if (path === "/sim/tick" && method === "POST") {
    let matched = 0;
    list.forEach((r) => { if (r.status === "pending") { r.status = "matched"; r.group_id = `grp-${r.id}`; matched++; } });
    saveDemoRequests(list);
    return { matched };
  }
  return undefined;
}

// Demo places: a few made-up spots near the demo airport (DEMO DATA ONLY)
const DEMO_AIRPORT = { code: "DEMO", name: "Demo Airport", lat: 18.5822, lng: 73.9197 };
const DEMO_PLACES = [
  { label: "Demo Park, Demo City (demo place)", lat: 18.5362, lng: 73.8939 },
  { label: "Demo Station Road, Demo City (demo place)", lat: 18.5285, lng: 73.8744 },
  { label: "Demo Tech Hub, Demo City (demo place)", lat: 18.5593, lng: 73.7868 },
];
function demoKm(lat, lng) {
  const rad = (d) => (d * Math.PI) / 180;
  const h = Math.sin(rad(lat - DEMO_AIRPORT.lat) / 2) ** 2 + Math.cos(rad(DEMO_AIRPORT.lat)) * Math.cos(rad(lat))
    * Math.sin(rad(lng - DEMO_AIRPORT.lng) / 2) ** 2;
  return Math.max(1, Math.round(2 * 6371 * Math.asin(Math.sqrt(h))));
}
function mockPlaces(path) {
  const url = new URL(path, "http://demo.local");
  if (url.pathname === "/places/search") {
    const q = (url.searchParams.get("q") || "").toLowerCase();
    return DEMO_PLACES.filter((p) => p.label.toLowerCase().includes(q) || q.length < 3);
  }
  const lat = Number(url.searchParams.get("lat")), lng = Number(url.searchParams.get("lng"));
  return { label: `Pinned location (demo) ${lat.toFixed(4)}, ${lng.toFixed(4)}`, lat, lng };
}

function mockFlightsAndRequests(path, method, body, users) {
  if (path.startsWith("/places/")) return mockPlaces(path);
  const flight = path.match(/^\/flights\/(.+)$/);
  if (flight && method === "GET") {
    const found = demoFlight(decodeURIComponent(flight[1]).toUpperCase());
    if (!found) throw new ApiError(404, "FLIGHT_NOT_FOUND", "We could not find that flight. In demo mode, try AI123, 6E204 or UK881.");
    return found;
  }
  if (path.startsWith("/groups/")) return mockGroups(path, method, users, body);
  if (!path.startsWith("/ride-requests")) return undefined;

  const me = demoCurrentUser(users);
  const list = demoRequests();
  const one = path.match(/^\/ride-requests\/([^/]+)$/);

  if (path === "/ride-requests" && method === "POST") {
    const f = demoFlight(body.flight_no);
    if (!f) throw new ApiError(404, "FLIGHT_NOT_FOUND", "We could not find that flight.");
    if (list.some((r) => r.user_id === me.id && r.flight_no === body.flight_no && ["pending", "matched"].includes(r.status))) {
      throw new ApiError(409, "DUPLICATE_REQUEST", "You already have an active request for this flight. Cancel it first to make a new one.");
    }
    if (body.women_only && me.gender !== "female") {
      throw new ApiError(403, "WOMEN_ONLY_NOT_ALLOWED", "Women-only groups are open to riders whose profile gender is female.");
    }
    const readyMs = new Date(f.estimated_arrival).getTime() + (10 + (body.bags > 0 ? 20 : 0)) * 60000;
    const km = DEMO_ZONE_KM[body.drop_label] ?? demoKm(body.drop_lat, body.drop_lng);
    const request = {
      id: `req-${Date.now()}`, user_id: me.id, flight_no: f.flight_no, terminal: f.terminal,
      drop_label: body.drop_label, bags: body.bags, women_only: body.women_only,
      max_wait_minutes: body.max_wait_minutes, ready_at: new Date(readyMs).toISOString(),
      solo_fare_paise: km * 3000, drop_km: km, drop_distance_km: km, distance_source: "estimate", status: "pending", created_at: Date.now(),
    };
    saveDemoRequests([...list, request]);
    return publicRequest(request);
  }
  if (path === "/ride-requests" && method === "GET") {
    const mine = list.filter((r) => r.user_id === me.id);
    mine.forEach((r) => {
      if (r.status === "pending" && Date.now() - r.created_at > 8000) { r.status = "matched"; r.group_id = `grp-${r.id}`; }
    });
    saveDemoRequests(list);
    return mine.map(publicRequest).reverse();
  }
  const request = one && list.find((r) => r.id === one[1] && r.user_id === me.id);
  if (one && !request) throw new ApiError(404, "REQUEST_NOT_FOUND", "We could not find that request.");
  if (one && method === "GET") {
    if (request.status === "pending" && Date.now() - request.created_at > 8000) { // demo: matched after 8 s
      request.status = "matched";
      request.group_id = `grp-${request.id}`;
      saveDemoRequests(list);
    }
    return publicRequest(request);
  }
  if (one && method === "DELETE") {
    if (request.status !== "pending") throw new ApiError(409, "NOT_CANCELLABLE", "This request can no longer be cancelled here.");
    request.status = "cancelled";
    saveDemoRequests(list);
    return publicRequest(request);
  }
  return undefined;
}

async function mockRequest(path, { method, body }) {
  await wait();
  const users = demoUsers();

  if (path === "/auth/register" && method === "POST") {
    if (users.some((u) => u.email.toLowerCase() === body.email.toLowerCase())) {
      throw new ApiError(409, "EMAIL_TAKEN", "An account with this email already exists.");
    }
    const user = { id: `demo-${Date.now()}`, verification_status: "unverified", ...body };
    saveDemoUsers([...users, user]);
    return publicUser(user);
  }
  if (path === "/auth/login" && method === "POST") {
    const user = users.find((u) => u.email.toLowerCase() === body.email.toLowerCase() && u.password === body.password);
    if (!user) throw new ApiError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.");
    return { access_token: `demo-token:${user.id}`, token_type: "bearer" };
  }
  if (path === "/auth/me") {
    const id = (getToken() || "").replace("demo-token:", "");
    const user = users.find((u) => u.id === id);
    if (!user) { clearToken(); throw new ApiError(401, "NOT_LOGGED_IN", "Please log in again."); }
    return publicUser(user);
  }
  const result = mockAccount(path, method, body, users) ?? mockExtras(path, method, body) ?? mockFlightsAndRequests(path, method, body, users);
  if (result !== undefined) return result;
  throw new ApiError(501, "DEMO_NOT_AVAILABLE", "This feature is not available in demo mode yet.");
}
