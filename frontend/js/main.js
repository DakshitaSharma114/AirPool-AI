// Shared behaviour for every page: header, footer, notifications, landing demo.
import { getToken, api } from "./api.js";

const LOGO = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11l18-7-7 18-2-8-9-3z" fill="currentColor"/></svg>`;

// ---------- Header and footer (one source, so navigation is identical everywhere) ----------
function renderHeader() {
  const header = document.getElementById("site-header");
  if (!header) return;
  const loggedIn = Boolean(getToken());
  const account = loggedIn
    ? `<a href="dashboard.html">My rides</a><a href="profile.html">Profile</a><a href="login.html" id="logout-link">Log out</a>`
    : `<a href="login.html">Log in</a><a class="btn btn--primary" href="register.html">Create account</a>`;
  header.innerHTML = `
    <div class="container site-header__bar">
      <a class="brand" href="index.html"><span class="brand__mark">${LOGO}</span>AirPool <span class="brand__ai">AI</span></a>
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav">Menu</button>
      <nav class="site-nav" id="site-nav" aria-label="Main">
        <a href="find-ride.html">Find a ride</a>${account}
      </nav>
    </div>`;

  const here = location.pathname.split("/").pop() || "index.html";
  header.querySelectorAll(".site-nav a:not(.btn)").forEach((a) => {
    if (a.getAttribute("href") === here) a.setAttribute("aria-current", "page");
  });

  const toggle = header.querySelector(".nav-toggle");
  const nav = header.querySelector(".site-nav");
  toggle.addEventListener("click", () => {
    const open = nav.dataset.open !== "true";
    nav.dataset.open = String(open);
    toggle.setAttribute("aria-expanded", String(open));
  });
  header.querySelector("#logout-link")?.addEventListener("click", () => api.auth.logout());
}

function renderFooter() {
  const footer = document.getElementById("site-footer");
  if (!footer) return;
  footer.innerHTML = `
    <div class="container">
      <div class="site-footer__grid">
        <div><h2>AirPool AI</h2><p>Share the cab from the airport, split the fare fairly.</p></div>
        <div><h2>Rides</h2><ul><li><a href="find-ride.html">Find a ride</a></li><li><a href="dashboard.html">My rides</a></li><li><a href="trip-tracking.html">Trip tracking</a></li></ul></div>
        <div><h2>Account</h2><ul><li><a href="login.html">Log in</a></li><li><a href="register.html">Create account</a></li><li><a href="admin.html">Admin (demo)</a></li></ul></div>
      </div>
      <p class="site-footer__note">AirPool AI is a portfolio project. Maps and addresses are real (OpenStreetMap); flights and other riders may be simulated.</p>
    </div>`;
}

// ---------- Notifications ----------
export function toast(message, type = "info", timeout = 5000) {
  let region = document.getElementById("toast-region");
  if (!region) {
    region = document.createElement("div");
    region.id = "toast-region";
    region.className = "toast-region";
    region.setAttribute("aria-live", "polite");
    document.body.append(region);
  }
  const item = document.createElement("div");
  item.className = `toast toast--${type}`;
  item.setAttribute("role", type === "error" ? "alert" : "status");
  const text = document.createElement("span");
  text.textContent = message;
  const close = document.createElement("button");
  close.type = "button";
  close.setAttribute("aria-label", "Dismiss notification");
  close.textContent = "×";
  close.addEventListener("click", () => item.remove());
  item.append(text, close);
  region.append(item);
  if (timeout) setTimeout(() => item.remove(), timeout);
}


// ---------- Accessible field errors (shared by auth.js and ride.js) ----------
export function setFieldError(input, message) {
  const field = input.closest(".field");
  const hintId = document.getElementById(`${input.id}-hint`)?.id;
  let error = field.querySelector(".field__error");
  if (!message) {
    error?.remove();
    input.removeAttribute("aria-invalid");
    hintId ? input.setAttribute("aria-describedby", hintId) : input.removeAttribute("aria-describedby");
    return;
  }
  if (!error) {
    error = document.createElement("span");
    error.className = "field__error";
    error.id = `${input.id}-error`;
    field.append(error);
  }
  error.textContent = message;
  input.setAttribute("aria-invalid", "true");
  input.setAttribute("aria-describedby", [hintId, error.id].filter(Boolean).join(" "));
}

// ---------- Helpers shared by pages ----------
export const formatRupees = (n) => `₹${n.toLocaleString("en-IN")}`;
export const formatPaise = (p) =>
  `₹${(p / 100).toLocaleString("en-IN", { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
export const formatTime = (value) => new Date(value).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });

// Small DOM helper: el("p", "text-muted", "Hello") builds <p class="text-muted">Hello</p> safely.
export function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// Pages that need an account: hides the loading state, shows the log-in gate when logged out.
export async function requireUser() {
  const loading = document.getElementById("page-loading");
  const gate = document.getElementById("auth-gate");
  const fail = () => {
    if (loading) loading.hidden = true;
    if (gate) {
      gate.hidden = false;
      const link = gate.querySelector("[data-login]");
      if (link) link.href = `login.html?next=${encodeURIComponent(location.pathname.split("/").pop() + location.search)}`;
    }
    return null;
  };
  if (!getToken()) return fail();
  try { return await api.auth.me(); } catch { return fail(); }
}

// Accessible table: first column is the row header.
export function table(caption, headers, rows) {
  const wrap = el("div", "table-wrap");
  const t = el("table");
  t.append(el("caption", "visually-hidden", caption));
  const tr = el("tr");
  headers.forEach((h) => { const th = el("th", "", h); th.scope = "col"; tr.append(th); });
  const thead = el("thead");
  thead.append(tr);
  const tbody = el("tbody");
  rows.forEach((cells) => {
    const row = el("tr");
    cells.forEach((c, i) => {
      const cell = el(i === 0 ? "th" : "td", "", c);
      if (i === 0) cell.scope = "row";
      row.append(cell);
    });
    tbody.append(row);
  });
  t.append(thead, tbody);
  wrap.append(t);
  return wrap;
}

// Error state with a retry button.
export function renderError(container, message, retry) {
  const box = el("div", "alert alert--error");
  box.setAttribute("role", "alert");
  const text = el("div", "", message);
  const button = el("button", "btn btn--ghost", "Try again");
  button.type = "button";
  button.addEventListener("click", retry);
  text.append(document.createElement("br"), button);
  box.append(text);
  container.replaceChildren(box);
}

// Each stretch of road is split among the people still in the cab (demo only;
// the real fare engine lives on the server, see docs/fare-allocation.md).
function splitFare(riders, rate) {
  const sorted = [...riders].sort((a, b) => a.km - b.km);
  const shares = {};
  let paid = 0, last = 0;
  sorted.forEach((rider, i) => {
    paid += ((rider.km - last) * rate) / (sorted.length - i);
    last = rider.km;
    shares[rider.name] = Math.round(paid);
  });
  return shares;
}

// ---------- Landing page: the ticket fare demo (demo data) ----------
function initFareDemo() {
  const select = document.getElementById("demo-stop");
  if (!select) return;
  const RATE = 30;
  const stops = { "Near the airport (12 km)": 12, "Mid-route (20 km)": 20, "City centre (30 km)": 30 };
  const others = [{ name: "Asha", km: 30 }, { name: "Ravi", km: 30 }];
  const list = document.getElementById("demo-shares");
  const you = document.getElementById("demo-you");
  const solo = document.getElementById("demo-solo");

  Object.keys(stops).forEach((label) => select.add(new Option(label, label)));
  select.value = "City centre (30 km)";

  function render() {
    const km = stops[select.value];
    const riders = [...others, { name: "You", km }];
    const shares = splitFare(riders, RATE);
    list.replaceChildren(...riders.map((r) => {
      const li = document.createElement("li");
      if (r.name === "You") li.dataset.you = "true";
      const who = document.createElement("span");
      who.textContent = `${r.name}, ${r.km} km`;
      const amount = document.createElement("span");
      amount.className = "num";
      amount.textContent = formatRupees(shares[r.name]);
      li.append(who, amount);
      return li;
    }));
    you.textContent = formatRupees(shares.You);
    solo.textContent = formatRupees(km * RATE);
  }
  select.addEventListener("change", render);
  render();
}

// ---------- Design system preview: open index.html?ds ----------
function initDesignPreview() {
  const section = document.getElementById("ds-preview");
  if (!section || !location.search.includes("ds")) return;
  section.hidden = false;
  section.querySelectorAll("[data-toast]").forEach((btn) =>
    btn.addEventListener("click", () => toast(`This is a ${btn.dataset.toast} notification.`, btn.dataset.toast)));
  const loading = section.querySelector("#ds-loading");
  loading?.addEventListener("click", () => {
    loading.classList.add("is-loading");
    setTimeout(() => loading.classList.remove("is-loading"), 1500);
  });
}

document.addEventListener("DOMContentLoaded", () => {
  renderHeader();
  renderFooter();
  initFareDemo();
  initDesignPreview();
});
