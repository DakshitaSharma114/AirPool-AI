// Location picker: a Leaflet map, address search (autocomplete) and "share my location".
// The page decides what to do with the chosen point; this file only manages the picking.
import { api, ApiError, config } from "./api.js";
import { el } from "./main.js";

export function haversineKm(a, b) { // straight-line distance, for previews only
  const rad = (d) => (d * Math.PI) / 180;
  const h = Math.sin(rad(b.lat - a.lat) / 2) ** 2
    + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lng - a.lng) / 2) ** 2;
  return 2 * 6371.0088 * Math.asin(Math.sqrt(h));
}

function debounce(fn, ms) {
  let timer;
  const run = (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
  run.cancel = () => clearTimeout(timer);
  return run;
}

const roundCoord = (n) => Math.round(n * 1e6) / 1e6;
const GEO_ERRORS = {
  1: "Location permission was blocked. Allow it in your browser's site settings, or search for the place instead.",
  2: "Your location is not available right now. Search for the place or tap the map instead.",
  3: "Finding your location took too long. Try again, or search for the place instead.",
};

export function createLocationPicker(o) {
  const L = window.L;
  const map = L && L.map(o.mapEl).setView([config.defaultCenter.lat, config.defaultCenter.lng], config.defaultCenter.zoom);
  if (map) L.tileLayer(config.tileUrl, { maxZoom: 19, attribution: config.tileAttribution }).addTo(map);
  else o.mapEl.textContent = "The map could not load. You can still search for an address.";

  let point = null, me = null, airport = null;
  let marker = null, meMarker = null, airportMarker = null;
  let results = [], active = -1, searchSeq = 0, lookupSeq = 0;

  const say = (node, text, isError = false) => {
    node.textContent = text;
    node.classList.toggle("field__error", isError);
  };

  // ---------- The chosen drop-off point ----------
  function renderSelected(note) {
    o.selectedEl.replaceChildren();
    if (!point) { o.selectedEl.textContent = "No drop-off chosen yet."; return; }
    o.selectedEl.append(el("strong", "", note || point.label),
      el("span", "text-muted", ` (${point.lat.toFixed(4)}, ${point.lng.toFixed(4)})`));
  }

  function setPoint(lat, lng, label, { pan = false, zoom = 15 } = {}) {
    point = { lat: roundCoord(lat), lng: roundCoord(lng), label };
    if (map) {
      if (!marker) {
        marker = L.marker([lat, lng], { draggable: true, title: "Drop-off" }).addTo(map);
        marker.on("dragend", () => { const p = marker.getLatLng(); setPoint(p.lat, p.lng, null); lookup(); });
      } else marker.setLatLng([lat, lng]);
      if (pan) map.setView([lat, lng], Math.max(map.getZoom(), zoom));
    }
    renderSelected(label ? null : "Looking up the address…");
    o.onChange?.(point);
  }

  const lookup = debounce(async () => { // find the address of a dropped or dragged pin
    const mySeq = ++lookupSeq;
    const { lat, lng } = point;
    let label;
    try { label = (await api.places.reverse(lat, lng)).label; }
    catch { label = `Pinned location (${lat.toFixed(4)}, ${lng.toFixed(4)})`; }
    if (mySeq !== lookupSeq || !point || point.lat !== lat) return; // the pin moved again
    point.label = label;
    renderSelected();
    o.onChange?.(point);
  }, 500);

  map?.on("click", (e) => { setPoint(e.latlng.lat, e.latlng.lng, null); lookup(); });

  // ---------- Address search (autocomplete) ----------
  function closeList() {
    o.listEl.hidden = true;
    o.searchEl.setAttribute("aria-expanded", "false");
    o.searchEl.removeAttribute("aria-activedescendant");
    active = -1;
  }

  function renderList() {
    o.listEl.replaceChildren(...results.map((place, i) => {
      const li = el("li", "", place.label);
      li.id = `place-opt-${i}`;
      li.setAttribute("role", "option");
      li.setAttribute("aria-selected", String(i === active));
      li.addEventListener("mousedown", (e) => { e.preventDefault(); choose(i); });
      return li;
    }));
    o.listEl.hidden = results.length === 0;
    o.searchEl.setAttribute("aria-expanded", String(results.length > 0));
    if (active >= 0) o.searchEl.setAttribute("aria-activedescendant", `place-opt-${active}`);
    else o.searchEl.removeAttribute("aria-activedescendant");
  }

  function choose(i) {
    const place = results[i];
    o.searchEl.value = place.label;
    closeList();
    say(o.searchStatusEl, "");
    setPoint(place.lat, place.lng, place.label, { pan: true });
  }

  async function runSearch() {
    const query = o.searchEl.value.trim().replace(/\s+/g, " ");
    if (query.length < 3) { results = []; renderList(); say(o.searchStatusEl, ""); return; }
    const mySeq = ++searchSeq;
    say(o.searchStatusEl, "Searching…");
    try {
      const centre = map?.getCenter();
      const found = await api.places.search(query, centre && { lat: centre.lat, lng: centre.lng });
      if (mySeq !== searchSeq) return; // a newer search has started
      results = found;
      active = -1;
      renderList();
      say(o.searchStatusEl, found.length
        ? `${found.length} ${found.length === 1 ? "result" : "results"}. Use the arrow keys, then Enter.`
        : "No places found. Try different words, or tap the map to place the pin.");
    } catch (err) {
      if (mySeq !== searchSeq) return;
      results = [];
      renderList();
      say(o.searchStatusEl, err instanceof ApiError ? err.message
        : "Search failed. Try again, or tap the map to place the pin.", true);
    }
  }
  const searchSoon = debounce(runSearch, 450);

  o.searchEl.addEventListener("input", searchSoon);
  o.searchEl.addEventListener("blur", closeList);
  o.searchEl.addEventListener("keydown", (e) => {
    if ((e.key === "ArrowDown" || e.key === "ArrowUp") && results.length) {
      e.preventDefault();
      active = (active + (e.key === "ArrowDown" ? 1 : -1) + results.length) % results.length;
      renderList();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (active >= 0) choose(active); else { searchSoon.cancel(); runSearch(); }
    } else if (e.key === "Escape") closeList();
  });

  // ---------- Share my location ----------
  function showMe(position) {
    me = { lat: roundCoord(position.latitude), lng: roundCoord(position.longitude), accuracy: position.accuracy };
    if (map) {
      if (meMarker) meMarker.setLatLng([me.lat, me.lng]);
      else meMarker = L.circleMarker([me.lat, me.lng], { radius: 8, color: "#124fb0", fillColor: "#3b82f6", fillOpacity: 0.9 })
        .bindTooltip("You are here").addTo(map);
      fitAll();
    }
    o.useHereButton.hidden = false;
    o.onLocate?.(me);
  }

  o.locateButton.addEventListener("click", () => {
    say(o.locateStatusEl, "");
    if (!("geolocation" in navigator) || !window.isSecureContext) {
      say(o.locateStatusEl, "Location needs a secure page (https or localhost) and a browser that supports it. Search instead.", true);
      return;
    }
    o.locateButton.disabled = true;
    o.locateButton.classList.add("is-loading");
    say(o.locateStatusEl, "Finding your location…");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        o.locateButton.disabled = false;
        o.locateButton.classList.remove("is-loading");
        showMe(pos.coords);
        say(o.locateStatusEl, pos.coords.accuracy > 200
          ? `Location found, accurate to about ${Math.round(pos.coords.accuracy)} m.` : "Location found.");
      },
      (err) => {
        o.locateButton.disabled = false;
        o.locateButton.classList.remove("is-loading");
        say(o.locateStatusEl, GEO_ERRORS[err.code] || "Could not get your location.", true);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
    );
  });

  o.useHereButton.addEventListener("click", () => {
    if (!me) return;
    setPoint(me.lat, me.lng, null, { pan: true, zoom: 16 });
    lookup();
  });

  // ---------- Showing everything relevant ----------
  function fitAll() {
    if (!map) return;
    const spots = [airport, me, point].filter(Boolean).map((p) => [p.lat, p.lng]);
    if (spots.length > 1) map.fitBounds(spots, { padding: [40, 40], maxZoom: 15 });
    else if (spots.length === 1) map.setView(spots[0], 12);
  }

  renderSelected();
  return {
    getPoint: () => point,
    getMe: () => me,
    setAirport(a) {
      airport = a;
      if (!map) return;
      airportMarker?.remove();
      airportMarker = L.marker([a.lat, a.lng], {
        icon: L.divIcon({ className: "", html: `<span class="airport-pin">${a.code} airport</span>`, iconSize: null }),
        interactive: false, keyboard: false,
      }).addTo(map);
      fitAll();
    },
  };
}
