// Ride request page: flight lookup, request form, status and cancellation.
import { api, config, ApiError } from "./api.js";
import { createLocationPicker, haversineKm } from "./map.js";
import { toast, formatRupees, formatPaise, formatTime, el, table, requireUser, renderError, setFieldError } from "./main.js";

const WALK_MIN = 10;
const BAGGAGE_MIN = 20;
const $ = (id) => document.getElementById(id);
const state = { user: null, flight: null, request: null, pollTimer: null, confirmingCancel: false, picker: null };
const fmtTime = formatTime;

function showAlert(type, message) {
  const box = $("form-alert");
  box.replaceChildren();
  if (!message) return;
  const alert = el("div", `alert alert--${type}`);
  alert.setAttribute("role", type === "error" ? "alert" : "status");
  alert.append(el("div", "", message));
  box.append(alert);
}

function setBusy(button, busy) {
  button.disabled = busy;
  button.classList.toggle("is-loading", busy);
  button.textContent = busy ? button.dataset.loadingText : button.dataset.text;
}

// ---------- Summary and flight card ----------
function readyTime() {
  if (!state.flight) return null;
  const bags = Number($("bags").value) || 0;
  const minutes = WALK_MIN + (bags > 0 ? BAGGAGE_MIN : 0);
  return new Date(new Date(state.flight.estimated_arrival).getTime() + minutes * 60000);
}

function updateSummary() {
  const bags = Number($("bags").value) || 0;
  const point = state.picker?.getPoint();
  $("sum-flight").textContent = state.flight ? `${state.flight.flight_no}, terminal ${state.flight.terminal}` : "Look up your flight";
  $("sum-ready").textContent = state.flight ? fmtTime(readyTime()) : "After you look up your flight";
  $("sum-bags").textContent = bags === 0 ? "No checked bags" : `${bags} ${bags === 1 ? "bag" : "bags"}`;
  $("sum-drop").textContent = point ? (point.label || "Looking up the address…") : "Choose a drop-off";
  $("sum-fare").textContent = point && state.flight
    ? `${haversineKm(state.flight.airport, point).toFixed(1)} km`
    : "Choose a drop-off and look up your flight";
}

function renderFlight() {
  const box = $("flight-card");
  box.replaceChildren();
  box.hidden = !state.flight;
  if (!state.flight) return;
  const f = state.flight;
  const head = el("div", "row");
  head.append(el("strong", "", `${f.airline} ${f.flight_no}`));
  head.append(el("span", f.delay_minutes ? "badge badge--warning" : "badge badge--success",
    f.delay_minutes ? `Delayed ${f.delay_minutes} min` : "On time"));
  box.append(head, el("span", "", `Terminal ${f.terminal}`),
    el("span", "", `Estimated landing ${fmtTime(f.estimated_arrival)}` +
      (f.delay_minutes ? ` (scheduled ${fmtTime(f.scheduled_arrival)})` : "")));
}

async function lookupFlight() {
  const input = $("flight-no");
  const button = $("flight-lookup");
  const value = input.value.trim().toUpperCase().replace(/\s/g, "");
  if (!/^[A-Z0-9]{2}\d{1,4}$/.test(value)) {
    setFieldError(input, "Enter a flight number such as AI123.");
    return false;
  }
  setFieldError(input, "");
  button.classList.add("is-loading");
  button.disabled = true;
  try {
    input.value = value;
    state.flight = await api.flights.get(value);
    state.picker?.setAirport(state.flight.airport);
    return true;
  } catch (err) {
    state.flight = null;
    setFieldError(input, err instanceof ApiError ? err.message : "Could not look up the flight. Try again.");
    return false;
  } finally {
    button.classList.remove("is-loading");
    button.disabled = false;
    renderFlight();
    updateSummary();
  }
}

// ---------- Submit ----------
async function onSubmit(event) {
  event.preventDefault();
  const form = event.currentTarget;
  showAlert();
  let valid = true;
  if (!state.flight) { setFieldError($("flight-no"), "Look up your flight first."); valid = false; }
  const bags = Number($("bags").value);
  if (!Number.isInteger(bags) || bags < 0 || bags > 4) { setFieldError($("bags"), "Enter a whole number from 0 to 4."); valid = false; }
  else setFieldError($("bags"), "");
  const chosen = state.picker.getPoint();
  if (!chosen) { setFieldError($("place-search"), "Choose a drop-off: search an address, or tap the map."); valid = false; }
  else setFieldError($("place-search"), "");
  if (!valid) {
    showAlert("error", "Fix the highlighted fields to continue.");
    form.querySelector('[aria-invalid="true"]')?.focus();
    return;
  }

  const point = state.picker.getPoint();
  const button = form.querySelector("[type=submit]");
  setBusy(button, true);
  try {
    state.request = await api.rideRequests.create({
      flight_no: state.flight.flight_no, drop_label: (point.label || `Pinned location (${point.lat}, ${point.lng})`).slice(0, 120),
      drop_lat: point.lat, drop_lng: point.lng,
      bags, max_wait_minutes: Number($("max-wait").value), women_only: $("women-only").checked,
    });
    toast("Request sent. We are looking for riders.", "success");
    showStatus();
    startPolling();
  } catch (err) {
    showAlert("error", err instanceof ApiError ? err.message : "Something went wrong. Try again in a moment.");
    setBusy(button, false);
  }
}

// ---------- Status panel ----------
const STATUS_BADGE = {
  pending: ["badge badge--warning", "Looking for a group"],
  matched: ["badge badge--success", "Group found"],
  cancelled: ["badge badge--neutral", "Cancelled"],
};

function showStatus() {
  $("request-view").hidden = true;
  const panel = $("status-panel");
  const r = state.request;
  panel.hidden = false;
  panel.setAttribute("aria-busy", String(r.status === "pending"));
  panel.replaceChildren();

  const [badgeClass, badgeText] = STATUS_BADGE[r.status];
  panel.append(el("span", badgeClass, badgeText));
  const heading = el("h2", "", { pending: "Looking for riders heading your way", matched: "We found your group", cancelled: "Request cancelled" }[r.status]);
  heading.style.margin = ".75rem 0 .25rem";
  panel.append(heading);
  panel.append(el("p", "text-muted", { pending: "This usually takes a few minutes. You can leave this page open.",
    matched: "Review your co-riders and fare, then accept to confirm your seat.", cancelled: "You can make a new request any time." }[r.status]));

  if (r.status === "pending") {
    const bar = el("div", "skeleton");
    bar.style.height = ".6rem";
    panel.append(bar);
  }

  const dl = el("dl");
  [["Flight", `${r.flight_no}, terminal ${r.terminal}`], ["Drop-off", r.drop_label],
   ["Distance", r.distance_source === "road" ? `${r.drop_distance_km} km by road`
     : `about ${r.drop_distance_km} km (estimate)`],
   ["Ready at", fmtTime(r.ready_at)], ["Riding alone", formatPaise(r.solo_fare_paise)]]
    .forEach(([k, v]) => { dl.append(el("dt", "", k), el("dd", "", v)); });
  panel.append(dl);

  const actions = el("div", "row");
  if (r.status === "matched") {
    const link = el("a", "btn btn--primary", "View your group");
    link.href = `ride-group.html?id=${encodeURIComponent(r.group_id)}`;
    actions.append(link);
  }
  if (r.status === "pending" && !state.confirmingCancel) {
    const cancel = el("button", "btn btn--ghost", "Cancel request");
    cancel.type = "button";
    cancel.addEventListener("click", () => { state.confirmingCancel = true; showStatus(); });
    actions.append(cancel);
  }
  if (r.status === "pending" && state.confirmingCancel) {
    const yes = el("button", "btn btn--danger", "Yes, cancel request");
    yes.type = "button";
    yes.addEventListener("click", cancelRequest);
    const no = el("button", "btn btn--ghost", "Keep request");
    no.type = "button";
    no.addEventListener("click", () => { state.confirmingCancel = false; showStatus(); });
    actions.append(yes, no);
  }
  if (r.status === "cancelled") {
    const again = el("button", "btn btn--primary", "Make a new request");
    again.type = "button";
    again.addEventListener("click", resetToForm);
    actions.append(again);
  }
  panel.append(actions);
}

async function cancelRequest() {
  stopPolling();
  try {
    state.request = await api.rideRequests.cancel(state.request.id);
    toast("Request cancelled.", "success");
  } catch (err) {
    toast(err instanceof ApiError ? err.message : "Could not cancel. Try again.", "error");
    startPolling();
  }
  state.confirmingCancel = false;
  showStatus();
}

function resetToForm() {
  state.request = null;
  $("status-panel").hidden = true;
  $("request-view").hidden = false;
  const button = $("ride-form").querySelector("[type=submit]");
  setBusy(button, false);
}

// ---------- Polling for a match (the real backend will also push WebSocket events) ----------
function stopPolling() { clearInterval(state.pollTimer); }
function startPolling() {
  stopPolling();
  state.pollTimer = setInterval(async () => {
    try {
      const latest = await api.rideRequests.get(state.request.id);
      if (latest.status !== state.request.status) {
        state.request = latest;
        showStatus();
        if (latest.status !== "pending") stopPolling();
      }
    } catch {
      stopPolling();
      toast("Lost connection while checking your request. Reload to see its status.", "error", 8000);
    }
  }, 3000);
}

// ---------- Start ----------
// "Are you at the airport?" check, using the rider's real location.
function showPickupCheck(me) {
  const note = $("pickup-check");
  if (!state.flight) { note.textContent = "Look up your flight to check how far you are from the airport."; return; }
  const km = haversineKm(state.flight.airport, me);
  note.textContent = km <= 3
    ? `You are at ${state.flight.airport.name}. Good.`
    : `You are about ${km.toFixed(1)} km from ${state.flight.airport.name}. Pickup is at the airport.`;
}

async function init() {
  if (!$("ride-form")) return;
  state.user = await requireUser();
  if (!state.user) return;

  $("page-loading").hidden = true;
  $("request-view").hidden = false;
  state.picker = createLocationPicker({
    mapEl: $("map"), searchEl: $("place-search"), listEl: $("place-results"), searchStatusEl: $("place-status"),
    locateButton: $("use-location"), useHereButton: $("use-here"), locateStatusEl: $("locate-status"),
    selectedEl: $("selected-place"),
    onChange: () => { setFieldError($("place-search"), ""); updateSummary(); },
    onLocate: showPickupCheck,
  });

  if (config.useMock) {
    $("demo-banner").innerHTML = '<div class="alert alert--info"><div>Demo mode (made-up data): try flights <strong>AI123</strong>, <strong>6E204</strong> (delayed) or <strong>UK881</strong>. A group is found about 8 seconds after you send a request.</div></div>';
  }
  const canWomenOnly = state.user.gender === "female";
  $("women-only").disabled = !canWomenOnly;
  $("women-only-hint").textContent = canWomenOnly
    ? "Only women riders will be matched with you."
    : "Open to riders whose profile gender is female.";

  $("flight-lookup").addEventListener("click", lookupFlight);
  $("flight-no").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); lookupFlight(); } });
  $("bags").addEventListener("input", updateSummary);
  $("ride-form").addEventListener("submit", onSubmit);
  updateSummary();
}

// ---------- Group page ----------
const GROUP_BADGE = {
  proposed: ["badge badge--info", "Waiting for your response"],
  confirmed: ["badge badge--success", "Confirmed"],
  declined: ["badge badge--neutral", "Declined"],
  left: ["badge badge--neutral", "You left"],
};

function btn(text, className, onClick) {
  const b = el("button", `btn ${className}`, text);
  b.type = "button";
  b.addEventListener("click", onClick);
  return b;
}

function meter(label, used, max) {
  const wrap = el("div", "meter-wrap");
  wrap.append(el("span", "", `${label}: ${used} of ${max}`));
  const bar = el("div", "meter");
  bar.setAttribute("role", "meter");
  bar.setAttribute("aria-label", label);
  bar.setAttribute("aria-valuemin", "0");
  bar.setAttribute("aria-valuemax", String(max));
  bar.setAttribute("aria-valuenow", String(used));
  const fill = el("span");
  fill.style.width = `${Math.min(100, (used / max) * 100)}%`;
  bar.append(fill);
  wrap.append(bar);
  return wrap;
}

function errorMessage(err) {
  return err instanceof ApiError ? err.message : "Something went wrong. Try again in a moment.";
}

async function act(button, task, successMessage, reload) {
  button.disabled = true;
  button.classList.add("is-loading");
  try {
    await task();
    toast(successMessage, "success");
    await reload();
  } catch (err) {
    toast(errorMessage(err), "error");
    button.disabled = false;
    button.classList.remove("is-loading");
  }
}

function renderGroup(g, root, reload, confirmingLeave = false) {
  root.replaceChildren();
  const you = g.members.find((m) => m.is_you);
  const [badgeClass, badgeText] = GROUP_BADGE[g.status];

  const head = el("div", "page-head");
  const title = el("h1", "", "Your ride group");
  title.style.margin = ".5rem 0 .25rem";
  head.append(el("span", badgeClass, badgeText), title,
    el("p", "text-muted", `Flight ${g.flight_no}, pickup around ${formatTime(g.pickup_at)} at ${g.pickup_point}.`));
  root.append(head);

  const notes = {
    proposed: ["info", "Review your co-riders and fare. Accept to confirm your seat."],
    declined: ["info", "You declined this group. We are looking for another one."],
    left: ["warning", "You left this group. The remaining riders’ fares will be recalculated and they will be asked to approve any increase."],
  }[g.status];
  if (notes) {
    const alert = el("div", `alert alert--${notes[0]}`);
    alert.setAttribute("role", "status");
    alert.append(el("div", "", notes[1]));
    root.append(alert);
  }

  const layout = el("div", "ride-layout");

  // Left: co-riders, map placeholder, capacity
  const left = el("div");
  const people = el("section", "card");
  people.style.marginBottom = "1.5rem";
  people.append(el("h2", "", "Co-riders"));
  const list = el("ul", "member-list");
  [...g.members].sort((a, b) => a.km - b.km).forEach((m) => {
    const li = el("li");
    li.append(el("span", "avatar", m.name[0]));
    const info = el("div");
    info.append(el("strong", "", m.name),
      el("div", "text-muted", `Gets down at ${m.drop_label}, ${m.km} km. ${m.bags} ${m.bags === 1 ? "bag" : "bags"}.`));
    li.append(info, el("span", "badge badge--success", m.verified ? "Verified" : "Unverified"));
    list.append(li);
  });
  people.append(list);
  if (g.women_only) people.append(el("p", "badge badge--info", "Women-only group"));

  const map = el("div", "map-placeholder");
  map.setAttribute("role", "img");
  map.setAttribute("aria-label", "Map placeholder showing the drop-off order");
  map.append(el("span", "map-placeholder__label",
    `Map placeholder. Drop-off order: ${[...g.members].sort((a, b) => a.km - b.km).map((m) => m.name).join(", ")}`));

  const capacity = el("section", "card");
  capacity.style.marginTop = "1.5rem";
  capacity.append(el("h2", "", "Space in the cab"), meter("Seats", g.members.length, g.seats), meter("Boot slots", g.bags_total, g.boot_slots));
  left.append(people, map, capacity);

  // Right: your fare, actions, PIN
  const side = el("aside", "card summary");
  side.append(el("h2", "", "Your fare"));
  const big = el("div", "ticket__big num", formatPaise(you.share_paise));
  const saved = you.solo_paise - you.share_paise;
  side.append(big, el("p", "text-muted", `Riding alone would cost ${formatPaise(you.solo_paise)}. You save ${formatPaise(saved)}.`));
  const calc = el("a", "", "See how this is calculated");
  calc.href = `fare-breakdown.html?id=${encodeURIComponent(g.id)}`;
  side.append(calc);

  const actions = el("div", "stack");
  actions.style.marginTop = "1.25rem";
  actions.style.display = "grid";
  actions.style.gap = ".6rem";
  if (g.status === "proposed") {
    const accept = btn("Accept and confirm", "btn--primary btn--block", () =>
      act(accept, () => api.groups.accept(g.id), "Seat confirmed.", reload));
    const decline = btn("Decline this group", "btn--ghost btn--block", () =>
      act(decline, () => api.groups.decline(g.id), "Group declined. We will keep looking.", reload));
    actions.append(accept, decline);
  }
  if (g.status === "confirmed") {
    const pin = el("div", "pin");
    pin.append(el("span", "text-muted", "Your ride PIN (demo)"), el("strong", "num", g.pin));
    const track = el("a", "btn btn--secondary btn--block", "Track this trip");
    track.href = `trip-tracking.html?id=${encodeURIComponent(g.id)}`;
    actions.append(pin, track);
    if (!confirmingLeave) {
      actions.append(btn("Leave group", "btn--ghost btn--block", () => renderGroup(g, root, reload, true)));
    } else {
      actions.append(el("p", "text-muted", "Leaving changes the fare for the other riders. Leave this group?"));
      const yes = btn("Yes, leave group", "btn--danger btn--block", () =>
        act(yes, () => api.groups.leave(g.id), "You left the group.", reload));
      actions.append(yes, btn("Stay in group", "btn--ghost btn--block", () => renderGroup(g, root, reload)));
    }
  }
  if (g.status === "declined" || g.status === "left") {
    const again = el("a", "btn btn--primary btn--block", "Find another ride");
    again.href = "find-ride.html";
    actions.append(again);
  }
  side.append(actions);
  layout.append(left, side);
  root.append(layout);
}

async function loadGroup(root, render) {
  const loading = $("page-loading");
  const id = new URLSearchParams(location.search).get("id");
  if (!id) return renderError(root, "No group was selected. Open a group from My rides.", () => location.assign("dashboard.html"));
  loading.hidden = false;
  root.replaceChildren();
  const reload = () => loadGroup(root, render);
  try {
    const group = await api.groups.get(id);
    loading.hidden = true;
    render(group, root, reload);
  } catch (err) {
    loading.hidden = true;
    renderError(root, errorMessage(err), reload);
  }
}

async function initGroup() {
  const root = $("group-root");
  if (!root || !(await requireUser())) return;
  loadGroup(root, renderGroup);
}

// ---------- Fare breakdown page ----------
function renderFare(g, root) {
  root.replaceChildren();
  const you = g.members.find((m) => m.is_you);
  const head = el("div", "page-head");
  const back = el("a", "", "Back to your group");
  back.href = `ride-group.html?id=${encodeURIComponent(g.id)}`;
  const title = el("h1", "", "How your fare is calculated");
  title.style.margin = ".5rem 0 .25rem";
  head.append(back, title, el("p", "text-muted", `Quote version ${g.quote_version}. Demo data.`));
  root.append(head);

  const summary = el("section", "card");
  const dl = el("dl", "fare-summary");
  [["Cab total", formatPaise(g.total_fare_paise)], ["Your share", formatPaise(you.share_paise)],
   ["Riding alone", formatPaise(you.solo_paise)], ["You save", formatPaise(you.solo_paise - you.share_paise)]]
    .forEach(([k, v]) => { const d = el("div"); d.append(el("dt", "text-muted", k), el("dd", "num", v)); dl.append(d); });
  summary.append(dl);
  const check = el("p", "badge badge--success", "Nobody pays more than riding alone");
  summary.append(check);
  root.append(summary);

  const how = el("section", "card");
  how.style.marginTop = "1.5rem";
  how.append(el("h2", "", "How the split works"),
    el("p", "", "The cab’s route is split into stretches. Each stretch costs the same whoever is riding, and its cost is shared equally by everyone still in the cab. Someone who gets down early stops paying for the later stretches."),
    el("p", "text-muted", "For riders on one route this gives the same result as the Shapley method the full system will use. Rates and distances here are demo values."));
  how.append(table("Cost of each stretch of the route", ["Stretch", "Riders in the cab", "Stretch cost", "Each pays"],
    g.segments.map((s) => [`${s.from_km} to ${s.to_km} km`, s.riders.join(", "), formatPaise(s.cost_paise), formatPaise(s.each_paise)])));
  root.append(how);

  const riders = el("section", "card");
  riders.style.marginTop = "1.5rem";
  riders.append(el("h2", "", "Each rider’s share"),
    table("Fare share for each rider", ["Rider", "Gets down at", "Share", "Alone", "Saves"],
      g.members.map((m) => [m.is_you ? "You" : m.name, `${m.drop_label}, ${m.km} km`, formatPaise(m.share_paise), formatPaise(m.solo_paise), formatPaise(m.solo_paise - m.share_paise)])));
  root.append(riders);
}

async function initFare() {
  const root = $("fare-root");
  if (!root || !(await requireUser())) return;
  loadGroup(root, renderFare);
}

// ---------- Trip tracking ----------
const STOP_BADGE = {
  dropped_off: ["badge badge--success", "Dropped off"],
  next: ["badge badge--info", "Next stop"],
  upcoming: ["badge badge--neutral", "Upcoming"],
};
const SVG_NS = "http://www.w3.org/2000/svg";

function routeSvg(trip) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 400 90");
  svg.setAttribute("class", "route-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Route progress: ${Math.round(trip.progress * 100)} percent complete.`);
  const add = (tag, attrs, text) => {
    const node = document.createElementNS(SVG_NS, tag);
    Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    if (text) node.textContent = text;
    svg.append(node);
  };
  const x = (km) => 20 + 360 * (km / trip.route_km);
  add("line", { x1: 20, y1: 40, x2: 380, y2: 40, class: "track" });
  add("line", { x1: 20, y1: 40, x2: x(trip.progress * trip.route_km), y2: 40, class: "done" });
  add("circle", { cx: 20, cy: 40, r: 8, class: "start" });
  const byKm = new Map(); // riders getting down at the same place share one label
  trip.stops.forEach((st) => byKm.set(st.km, [...(byKm.get(st.km) || []), st.is_you ? "You" : st.name]));
  byKm.forEach((names, km) => {
    const done = trip.stops.find((st) => st.km === km).status === "dropped_off";
    add("circle", { cx: x(km), cy: 40, r: 7, class: done ? "stop stop--done" : "stop" });
    add("text", { x: Math.min(x(km), 360), y: 72, class: "label" }, names.join(", "));
  });
  add("circle", { cx: x(trip.progress * trip.route_km), cy: 40, r: 10, class: "car" });
  return svg;
}

function renderTripLive(box, trip, shared) {
  box.replaceChildren();
  const done = trip.status === "completed";
  const head = el("div", "page-head");
  const title = el("h1", "", shared ? "Shared trip" : "Trip tracking");
  title.style.margin = ".5rem 0 .25rem";
  head.append(el("span", done ? "badge badge--success" : "badge badge--info", done ? "Arrived" : "On the way"), title,
    el("p", "text-muted", shared
      ? `Flight ${trip.flight_no}. You are viewing a read-only link. Demo data.`
      : `Flight ${trip.flight_no}. Position is simulated, and a demo trip lasts about a minute.`));

  const card = el("section", "card");
  card.append(el("h2", "", done ? "Everyone has arrived" : `About ${trip.eta_seconds} seconds left (demo)`), routeSvg(trip));
  const bar = el("progress");
  bar.max = 100;
  bar.value = Math.round(trip.progress * 100);
  bar.setAttribute("aria-label", "Trip progress");
  card.append(bar, el("p", "text-muted", `${trip.remaining_km} km remaining of ${trip.route_km} km.`));

  const stops = el("section", "card");
  stops.append(el("h2", "", "Drop-off order"));
  const list = el("ul", "chip-list");
  trip.stops.forEach((st) => {
    const li = el("li");
    li.append(el("span", "", `${st.is_you ? "You" : st.name}: ${st.drop_label}`));
    const [cls, text] = STOP_BADGE[st.status];
    li.append(el("span", cls, text));
    list.append(li);
  });
  stops.append(list);
  box.append(head, card, stops);
}

function buildSafety(group) {
  const side = el("aside", "stack");

  const pin = el("section", "card");
  pin.append(el("h2", "", "Ride PIN"));
  const code = el("div", "pin");
  code.append(el("span", "text-muted", "Your PIN (demo)"), el("strong", "num", group.pin));
  const field = el("div", "field");
  field.style.marginTop = "1rem";
  const label = el("label", "", "Check the PIN the cab shows you");
  label.htmlFor = "pin-check";
  const input = el("input", "input");
  Object.assign(input, { id: "pin-check", type: "text", inputMode: "numeric", maxLength: 4, autocomplete: "off" });
  field.append(label, input);
  const verify = btn("Check PIN", "btn--secondary", async () => {
    setFieldError(input, "");
    if (!/^\d{4}$/.test(input.value)) return setFieldError(input, "Enter the 4-digit PIN.");
    verify.disabled = true;
    verify.classList.add("is-loading");
    try {
      await api.groups.verifyPin(group.id, input.value);
      toast("PIN matches. This is your cab.", "success");
    } catch (err) {
      setFieldError(input, errorMessage(err));
    } finally {
      verify.disabled = false;
      verify.classList.remove("is-loading");
    }
  });
  pin.append(code, field, verify);

  const share = el("section", "card");
  share.append(el("h2", "", "Share your trip"), el("p", "text-muted", "Anyone with the link can see your trip progress, not your PIN or fare."));
  const out = el("div");
  const create = btn("Create share link", "btn--secondary", async () => {
    create.disabled = true;
    create.classList.add("is-loading");
    try {
      const link = await api.groups.tripShare(group.id);
      const url = new URL(link.path, location.href).href;
      const row = el("div", "copy-row field");
      const box = el("input", "input");
      Object.assign(box, { id: "share-url", value: url, readOnly: true });
      box.setAttribute("aria-label", "Trip share link");
      const copy = btn("Copy", "btn--ghost", async () => {
        try { await navigator.clipboard.writeText(url); toast("Link copied.", "success"); }
        catch { box.select(); toast("Press Ctrl+C to copy the selected link.", "info"); }
      });
      row.append(box, copy);
      out.replaceChildren(row);
      create.remove();
    } catch (err) {
      toast(errorMessage(err), "error");
      create.disabled = false;
      create.classList.remove("is-loading");
    }
  });
  share.append(create, out);

  const help = el("section", "card");
  const call = el("a", "btn btn--danger", "Call 112");
  call.href = "tel:112";
  help.append(el("h2", "", "Need help?"), el("p", "text-muted", "In an emergency, call 112 (India)."), call);
  side.append(pin, share, help);
  return side;
}

async function initTrip() {
  const root = $("trip-root");
  if (!root) return;
  const params = new URLSearchParams(location.search);
  const shareToken = params.get("share");
  const id = params.get("id");
  const loading = $("page-loading");
  let group = null;

  if (!shareToken) {
    if (!(await requireUser())) return;
    if (!id) { loading.hidden = true; return renderError(root, "No trip was selected. Open it from your group page.", () => location.assign("dashboard.html")); }
    try { group = await api.groups.get(id); }
    catch (err) { loading.hidden = true; return renderError(root, errorMessage(err), () => location.reload()); }
    if (group.status !== "confirmed") {
      loading.hidden = true;
      return renderError(root, "Trip tracking opens once your group is confirmed.", () => location.assign(`ride-group.html?id=${encodeURIComponent(id)}`));
    }
  }

  const live = el("div", "stack");
  const layout = el("div", shareToken ? "" : "two-col");
  layout.append(live);
  if (group) layout.append(buildSafety(group));
  let timer = null;

  async function refresh() {
    try {
      const trip = await (shareToken ? api.share.get(shareToken) : api.groups.trip(id));
      loading.hidden = true;
      if (!layout.isConnected) root.replaceChildren(layout);
      renderTripLive(live, trip, Boolean(shareToken));
      if (trip.status === "completed") clearInterval(timer);
    } catch (err) {
      clearInterval(timer);
      loading.hidden = true;
      renderError(root, errorMessage(err), () => { root.replaceChildren(); loading.hidden = false; refresh(); timer = setInterval(refresh, 2000); });
    }
  }
  await refresh();
  if (live.isConnected && !timer) timer = setInterval(refresh, 2000);
}

init();
initGroup();
initFare();
initTrip();
