// Dashboard: the signed-in rider's requests and groups.
import { api, ApiError } from "./api.js";
import { el, formatPaise, formatTime, renderError, requireUser, setFieldError, table, toast } from "./main.js";
import { validators } from "./auth.js";

const STATUS = {
  pending: ["badge badge--warning", "Looking for a group"],
  matched: ["badge badge--success", "Group found"],
  cancelled: ["badge badge--neutral", "Cancelled"],
};

function row(r) {
  const li = el("li", "ride-row");
  const meta = el("div", "ride-row__meta");
  meta.append(el("strong", "", `Flight ${r.flight_no} to ${r.drop_label}`),
    el("span", "text-muted", `Ready at ${formatTime(r.ready_at)}, terminal ${r.terminal}. Riding alone: ${formatPaise(r.solo_fare_paise)}.`));
  const side = el("div", "ride-row__side");
  const [cls, text] = STATUS[r.status] ?? STATUS.cancelled;
  side.append(el("span", cls, text));
  if (r.status === "matched") {
    const link = el("a", "btn btn--secondary", "View group");
    link.href = `ride-group.html?id=${encodeURIComponent(r.group_id)}`;
    side.append(link);
  }
  li.append(meta, side);
  return li;
}

function render(root, requests) {
  if (requests.length === 0) {
    const empty = el("div", "empty");
    const link = el("a", "btn btn--primary", "Find a ride");
    link.href = "find-ride.html";
    empty.append(el("h2", "", "No rides yet"), el("p", "text-muted", "Request a ride and your group will appear here."), link);
    root.replaceChildren(empty);
    return;
  }
  const active = requests.filter((r) => r.status !== "cancelled");
  const sections = [];
  if (active.length) {
    const h = el("h2", "", "Current rides");
    const ul = el("ul", "ride-list");
    active.forEach((r) => ul.append(row(r)));
    sections.push(h, ul);
  }
  const past = requests.filter((r) => r.status === "cancelled");
  if (past.length) {
    const h = el("h2", "", "Cancelled");
    h.style.marginTop = "2rem";
    const ul = el("ul", "ride-list");
    past.forEach((r) => ul.append(row(r)));
    sections.push(h, ul);
  }
  const refresh = el("button", "btn btn--ghost", "Refresh");
  refresh.type = "button";
  refresh.style.marginTop = "1.5rem";
  refresh.addEventListener("click", () => load(root));
  root.replaceChildren(...sections, refresh);
}

async function load(root) {
  const skeleton = el("div", "card");
  skeleton.setAttribute("aria-busy", "true");
  [60, 100, 100].forEach((w, i) => {
    const bar = el("div", "skeleton");
    bar.style.cssText = `height:${i ? 2.5 : 1.3}rem;width:${w}%;margin-top:${i ? 0.75 : 0}rem`;
    skeleton.append(bar);
  });
  root.replaceChildren(skeleton);
  try {
    render(root, await api.rideRequests.list());
  } catch (err) {
    renderError(root, err instanceof ApiError ? err.message : "We could not load your rides.", () => load(root));
  }
}

async function init() {
  const root = document.getElementById("dashboard-root");
  if (!root) return;
  const user = await requireUser();
  if (!user) return;
  document.getElementById("page-loading").hidden = true;
  document.getElementById("dash-title").textContent = `Hello, ${user.full_name.split(" ")[0]}`;
  load(root);
}

// ---------- Profile ----------
const $ = (id) => document.getElementById(id);
const errorText = (err, fallback = "Something went wrong. Try again in a moment.") => (err instanceof ApiError ? err.message : fallback);

function setBusy(button, busy) {
  button.disabled = busy;
  button.classList.toggle("is-loading", busy);
  button.textContent = busy ? button.dataset.loadingText : button.dataset.text;
}

function validateFields(form) {
  return [...form.querySelectorAll("[data-validate]")].filter((input) => {
    const message = validators[input.dataset.validate](input.value, form);
    setFieldError(input, message);
    return Boolean(message);
  });
}

function profileAlert(type, message) {
  const box = $("profile-alert");
  box.replaceChildren();
  if (!message) return;
  const alert = el("div", `alert alert--${type}`);
  alert.setAttribute("role", type === "error" ? "alert" : "status");
  alert.append(el("div", "", message));
  box.append(alert);
}

function renderVerification(user) {
  const body = $("verification-body");
  body.replaceChildren();
  if (user.verification_status === "verified") {
    body.append(el("span", "badge badge--success", "Verified"),
      el("p", "text-muted", "Co-riders see a Verified badge next to your name."));
    return;
  }
  const button = el("button", "btn btn--secondary", "Start verification (demo)");
  button.type = "button";
  button.dataset.text = "Start verification (demo)";
  button.dataset.loadingText = "Verifying…";
  button.addEventListener("click", async () => {
    setBusy(button, true);
    try {
      renderVerification(await api.passengers.verify());
      toast("You are verified.", "success");
    } catch (err) {
      toast(errorText(err), "error");
      setBusy(button, false);
    }
  });
  body.append(el("span", "badge badge--warning", "Not verified"),
    el("p", "text-muted", "Verified riders are trusted more by co-riders. Demo only: no real ID is checked."), button);
}

async function loadContacts() {
  const box = $("contacts-list");
  try {
    const contacts = await api.passengers.contacts();
    if (contacts.length === 0) {
      box.replaceChildren(el("p", "text-muted", "No trusted contacts yet."));
      return;
    }
    const list = el("ul", "chip-list");
    contacts.forEach((c) => {
      const li = el("li");
      li.append(el("span", "", `${c.name}, ${c.phone}`));
      const remove = el("button", "btn btn--ghost", "Remove");
      remove.type = "button";
      remove.setAttribute("aria-label", `Remove ${c.name}`);
      remove.addEventListener("click", async () => {
        remove.disabled = true;
        remove.classList.add("is-loading");
        try { await api.passengers.removeContact(c.id); toast("Contact removed.", "success"); await loadContacts(); }
        catch (err) { toast(errorText(err), "error"); remove.disabled = false; remove.classList.remove("is-loading"); }
      });
      li.append(remove);
      list.append(li);
    });
    box.replaceChildren(list);
  } catch (err) {
    renderError(box, errorText(err, "We could not load your contacts."), loadContacts);
  }
}

async function initProfile() {
  const root = $("profile-root");
  if (!root) return;
  const user = await requireUser();
  if (!user) return;
  $("page-loading").hidden = true;
  root.hidden = false;

  const form = $("profile-form");
  form.elements.full_name.value = user.full_name;
  form.elements.email.value = user.email;
  form.elements.phone.value = user.phone;
  form.elements.gender.value = user.gender;
  renderVerification(user);
  loadContacts();

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    profileAlert();
    const invalid = validateFields(form);
    if (invalid.length) {
      profileAlert("error", `Fix ${invalid.length} ${invalid.length === 1 ? "field" : "fields"} to continue.`);
      invalid[0].focus();
      return;
    }
    const button = form.querySelector("[type=submit]");
    setBusy(button, true);
    try {
      await api.passengers.update({ full_name: form.elements.full_name.value.trim(), phone: form.elements.phone.value.trim(), gender: form.elements.gender.value });
      profileAlert("success", "Your details were saved.");
      toast("Profile saved.", "success");
    } catch (err) {
      profileAlert("error", errorText(err));
    }
    setBusy(button, false);
  });
  // Errors appear on submit and clear as you type (validating on blur would shift the button under your cursor).
  const clearWhenFixed = (formEl) => formEl.addEventListener("input", (e) => {
    if (e.target.matches('[aria-invalid="true"]')) setFieldError(e.target, validators[e.target.dataset.validate](e.target.value, formEl));
  });
  clearWhenFixed(form);

  const contactForm = $("contact-form");
  clearWhenFixed(contactForm);
  contactForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (validateFields(contactForm).length) { contactForm.querySelector('[aria-invalid="true"]').focus(); return; }
    const button = contactForm.querySelector("[type=submit]");
    setBusy(button, true);
    try {
      await api.passengers.addContact({ name: contactForm.elements.name.value.trim(), phone: contactForm.elements.phone.value.trim() });
      contactForm.reset();
      toast("Contact added.", "success");
      await loadContacts();
    } catch (err) {
      toast(errorText(err), "error");
    }
    setBusy(button, false);
  });
}

// ---------- Admin (demo) ----------
async function refreshAdmin() {
  const overview = await api.sim.overview();
  const stats = $("admin-stats");
  stats.replaceChildren();
  [["Waiting for a group", overview.counts.pending], ["Matched", overview.counts.matched],
   ["Cancelled", overview.counts.cancelled], ["Confirmed groups", overview.counts.groups_confirmed]]
    .forEach(([label, value]) => { const d = el("div"); d.append(el("dt", "text-muted", label), el("dd", "num", String(value))); stats.append(d); });
  const rows = overview.requests.map((r) => [r.id.slice(-8), r.rider, r.flight_no, r.drop_label, r.status]);
  $("admin-table").replaceChildren(rows.length
    ? table("Most recent ride requests", ["Request", "Rider", "Flight", "Drop-off", "Status"], rows)
    : el("p", "text-muted", "No requests yet. Add some demo requests above."));
}

async function initAdmin() {
  const root = $("admin-root");
  if (!root) return;
  if (!(await requireUser())) return;
  $("page-loading").hidden = true;
  root.hidden = false;
  const show = async () => {
    try { await refreshAdmin(); }
    catch (err) { renderError($("admin-table"), errorText(err, "We could not load the overview."), show); }
  };
  const run = (id, task, message) => {
    const button = $(id);
    button.addEventListener("click", async () => {
      setBusy(button, true);
      try { await task(); toast(message, "success"); await show(); }
      catch (err) { toast(errorText(err), "error"); }
      setBusy(button, false);
    });
  };
  run("sim-add", () => api.sim.addRequests(5), "Added 5 demo requests.");
  run("sim-delay", () => api.sim.delayFlight("6E204", 10), "Flight 6E204 delayed by 10 minutes.");
  run("sim-tick", () => api.sim.tick(), "Matching ran. Waiting requests now have groups.");
  show();
}

init();
initProfile();
initAdmin();
