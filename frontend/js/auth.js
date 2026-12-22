// Register and login forms: validation, loading, error and success states.
import { api, config, ApiError } from "./api.js";
import { toast, setFieldError } from "./main.js";

export const validators = {
  full_name: (v) => (v.trim().length >= 2 ? "" : "Enter your full name."),
  email: (v) => (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.trim()) ? "" : "Enter an email address such as name@example.com."),
  phone: (v) => (/^(\+91)?[6-9]\d{9}$/.test(v.replace(/[\s-]/g, "")) ? "" : "Enter a 10-digit mobile number."),
  gender: (v) => (v ? "" : "Choose an option. It is only used for women-only groups."),
  password: (v) => (v.length >= 8 && /[A-Za-z]/.test(v) && /\d/.test(v) ? "" : "Use at least 8 characters with a letter and a number."),
  confirm: (v, form) => (v === form.elements.password.value ? "" : "Passwords do not match."),
  required: (v) => (v ? "" : "Enter your password."),
};

function validateInput(input, form) {
  const rule = validators[input.dataset.validate];
  const message = rule ? rule(input.value, form) : "";
  setFieldError(input, message);
  return !message;
}

// ---------- Form-level messages ----------
function showAlert(type, message) {
  const box = document.getElementById("form-alert");
  box.replaceChildren();
  if (!message) return;
  const alert = document.createElement("div");
  alert.className = `alert alert--${type}`;
  alert.setAttribute("role", type === "error" ? "alert" : "status");
  const text = document.createElement("div");
  text.textContent = message;
  alert.append(text);
  box.append(alert);
}

function setBusy(form, busy) {
  const button = form.querySelector("[type=submit]");
  button.disabled = busy;
  button.classList.toggle("is-loading", busy);
  form.setAttribute("aria-busy", String(busy));
  button.textContent = busy ? button.dataset.loadingText : button.dataset.text;
}

function showDemoBanner(kind, form) {
  const banner = document.getElementById("demo-banner");
  if (!banner || !config.useMock) return;
  const alert = document.createElement("div");
  alert.className = "alert alert--info";
  const text = document.createElement("div");
  text.textContent = "Demo mode: accounts are saved only in this browser and passwords are not protected. No real data is used.";
  alert.append(text);
  if (kind === "login") {
    const fill = document.createElement("button");
    fill.type = "button";
    fill.className = "btn btn--ghost";
    fill.textContent = "Use demo account";
    fill.addEventListener("click", () => {
      form.elements.email.value = "demo@airpool.test";
      form.elements.password.value = "Demo@1234";
      form.querySelectorAll("[data-validate]").forEach((i) => setFieldError(i, ""));
    });
    text.append(document.createElement("br"), fill);
  }
  banner.append(alert);
}

// ---------- Submit ----------
function nextPage() {
  const next = new URLSearchParams(location.search).get("next");
  return next && /^[a-z-]+\.html(\?[\w=&-]*)?$/.test(next) ? next : "dashboard.html"; // only our own pages
}

function handleError(err, form) {
  if (err instanceof ApiError && err.code === "EMAIL_TAKEN") {
    setFieldError(form.elements.email, "An account with this email already exists. Log in instead.");
    form.elements.email.focus();
    showAlert("error", "We could not create your account.");
  } else if (err instanceof ApiError && err.code === "INVALID_CREDENTIALS") {
    showAlert("error", "Email or password is incorrect. Check them and try again.");
  } else if (err instanceof ApiError) {
    showAlert("error", err.message);
  } else {
    showAlert("error", "Something went wrong. Try again in a moment.");
  }
}

async function onSubmit(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const kind = form.dataset.auth;
  showAlert();

  const invalid = [...form.querySelectorAll("[data-validate]")].filter((i) => !validateInput(i, form));
  if (invalid.length) {
    showAlert("error", `Fix ${invalid.length} ${invalid.length === 1 ? "field" : "fields"} to continue.`);
    invalid[0].focus();
    return;
  }

  const data = Object.fromEntries(new FormData(form));
  setBusy(form, true);
  try {
    if (kind === "register") {
      delete data.confirm;
      await api.auth.register(data);
      await api.auth.login({ email: data.email, password: data.password });
      showAlert("success", "Account created. Taking you to your rides.");
      toast("Account created.", "success");
    } else {
      await api.auth.login(data);
      showAlert("success", "Logged in. Taking you to your rides.");
      toast("Logged in.", "success");
    }
    setTimeout(() => location.assign(nextPage()), 1200);
  } catch (err) {
    handleError(err, form);
    setBusy(form, false);
  }
}

// ---------- Start ----------
const form = document.querySelector("form[data-auth]");
if (form) {
  showDemoBanner(form.dataset.auth, form);
  form.addEventListener("input", (e) => { if (e.target.matches('[aria-invalid="true"]')) validateInput(e.target, form); });
  form.querySelector("#show-password")?.addEventListener("change", (e) =>
    form.querySelectorAll("[data-password]").forEach((i) => { i.type = e.target.checked ? "text" : "password"; }));
  form.addEventListener("submit", onSubmit);
}
