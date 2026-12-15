// Explorador de miniaturas: static, read-only. Corrections are sent as GitHub issues.
const PER_PAGE = 48;
const PREVIEW = ["model_type", "race_species", "setting"];
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const weekLabel = (w) => (w || "").replace("Semana_", "Semana ");

let ITEMS = [], TAX = null, REPO = "", LABEL = {};
const state = { q: "", page: 1, matchAll: false, sel: {} }; // sel: facetKey -> Set

// Facets: [key, label, group, getter(item) -> array of values]
let FACETS = [];

function buildFacets() {
  const txt = (f) => (i) => (i[f] ? [i[f]] : []);
  FACETS = [
    ["year", "Año", "Fecha", (i) => [i.year]],
    ["week", "Semana", "Fecha", (i) => [i.week]],
    ...TAX.categories.map((c) => [c.key, c.label, "Etiquetas", (i) => i.tags[c.key] || []]),
    ["painter", "Artista", "Autoría", txt("painter")],
    ["brand", "Marca", "Autoría", txt("brand")],
    ["status", "Estado", "Etiquetado", (i) => [i.status]],
  ];
  for (const c of TAX.categories) for (const v of c.values) LABEL[c.key + ":" + v.key] = v.label;
  for (const [k, v] of Object.entries(TAX.status)) LABEL["status:" + k] = v;
}

const valueLabel = (facet, v) => facet === "week" ? weekLabel(v) : (LABEL[facet + ":" + v] || v);

function matchesText(i) {
  if (!state.q) return true;
  const hay = [i.title, i.description, i.subject, i.painter, i.brand].join(" ").toLowerCase();
  return state.q.split(/\s+/).every((w) => hay.includes(w));
}

function matches(i, skipFacet = null) {
  if (!matchesText(i)) return false;
  for (const [key, , , get] of FACETS) {
    if (key === skipFacet) continue;
    const sel = state.sel[key];
    if (!sel || !sel.size) continue;
    const have = new Set(get(i));
    const ok = state.matchAll && !["year", "week", "status"].includes(key)
      ? [...sel].every((v) => have.has(v))
      : [...sel].some((v) => have.has(v));
    if (!ok) return false;
  }
  return true;
}

function renderFacets() {
  const box = $("#facets");
  const open = new Set([...box.querySelectorAll("details[open]")].map((d) => d.dataset.key));
  let html = "", group = "";
  for (const [key, label, grp, get] of FACETS) {
    // counts take every other active filter into account
    const counts = new Map();
    for (const i of ITEMS) if (matches(i, key)) for (const v of get(i)) counts.set(v, (counts.get(v) || 0) + 1);
    let values;
    const cat = TAX.categories.find((c) => c.key === key);
    if (cat) values = cat.values.map((v) => v.key);
    else values = [...new Set(ITEMS.flatMap(get))];
    if (key === "year") values.sort().reverse();
    else if (key === "week") values.sort();
    else values.sort((a, b) => (counts.get(b) || 0) - (counts.get(a) || 0) || String(a).localeCompare(b));
    if (["painter", "brand"].includes(key)) values = values.filter((v) => counts.get(v) || state.sel[key]?.has(v));
    if (!values.length) continue;
    const sel = state.sel[key] || new Set();
    if (grp !== group) { html += `<div class="facet-group">${grp}</div>`; group = grp; }
    html += `<details class="facet" data-key="${key}" ${open.has(key) || sel.size ? "open" : ""}>
      <summary>${esc(label)} <span class="n">${sel.size ? sel.size : ""}</span></summary><div class="opts">` +
      values.map((v) => {
        const n = counts.get(v) || 0;
        return `<label class="${n ? "" : "zero"}"><input type="checkbox" data-f="${key}" value="${esc(v)}" ${sel.has(v) ? "checked" : ""}>
          ${esc(valueLabel(key, v))}<span class="c">${n}</span></label>`;
      }).join("") + `</div></details>`;
  }
  box.innerHTML = html;
}

function card(i) {
  const pills = i.status === "pending"
    ? `<span class="pill pending">sin etiquetar</span>`
    : PREVIEW.flatMap((c) => (i.tags[c] || []).map((v) => `<span class="pill">${esc(LABEL[c + ":" + v] || v)}</span>`)).slice(0, 5).join("");
  return `<article class="card" data-id="${esc(i.id)}">
    <div class="ph"><img loading="lazy" referrerpolicy="no-referrer" src="${esc(i.img)}" alt="${esc(i.title)}"
      onerror="this.style.display='none'"></div>
    <div class="info"><div class="t">${esc(i.subject || i.title)}</div>
      <div class="m">📅 ${esc(i.year)} · ${esc(weekLabel(i.week))}${i.painter ? " · 🎨 " + esc(i.painter) : ""}</div>${pills}</div>
  </article>`;
}

let HITS = [];
function render() {
  HITS = ITEMS.filter((i) => matches(i));
  const pages = Math.max(1, Math.ceil(HITS.length / PER_PAGE));
  state.page = Math.min(state.page, pages);
  const start = (state.page - 1) * PER_PAGE;
  $("#grid").innerHTML = HITS.slice(start, start + PER_PAGE).map(card).join("");
  $("#count").innerHTML = `<b>${HITS.length.toLocaleString("es")}</b> resultados`;
  $("#page").textContent = `Página ${state.page} de ${pages}`;
  $("#prev").disabled = state.page <= 1;
  $("#next").disabled = state.page >= pages;
  renderFacets();
  saveHash();
}

// --- URL hash keeps filters shareable -------------------------------------------------
function saveHash() {
  const p = new URLSearchParams();
  if (state.q) p.set("q", state.q);
  if (state.page > 1) p.set("p", state.page);
  if (state.matchAll) p.set("all", "1");
  for (const [k, s] of Object.entries(state.sel)) if (s.size) p.set(k, [...s].join("|"));
  history.replaceState(null, "", "#" + p.toString());
}
function loadHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  state.q = p.get("q") || "";
  state.page = +p.get("p") || 1;
  state.matchAll = p.get("all") === "1";
  for (const [k] of FACETS) if (p.get(k)) state.sel[k] = new Set(p.get(k).split("|"));
  $("#q").value = state.q;
  $("#match-all").checked = state.matchAll;
}

// --- Detail + correction ----------------------------------------------------------------
let current = null;
function openDetail(id) {
  current = ITEMS.find((i) => i.id === id);
  if (!current) return;
  const i = current;
  $("#d-img").src = i.img;
  $("#d-title").textContent = i.subject || i.title;
  $("#d-meta").textContent = [i.title !== i.subject ? i.title : "", `${i.year} · ${weekLabel(i.week)}`,
    i.painter && "Artista: " + i.painter, i.brand && "Marca: " + i.brand].filter(Boolean).join(" · ");
  $("#d-desc").textContent = i.description || "";
  $("#d-links").innerHTML = [
    i.link && `<a href="${esc(i.link)}" target="_blank" rel="noopener">🌐 Publicación original</a>`,
    i.article && `<a href="${esc(i.article)}" target="_blank" rel="noopener">📰 Artículo en volomir</a>`,
  ].filter(Boolean).join(" · ");
  $("#d-view").innerHTML = TAX.categories.filter((c) => (i.tags[c.key] || []).length).map((c) =>
    `<div class="tagline"><b>${esc(c.label)}</b>${i.tags[c.key].map((v) => `<span class="pill">${esc(LABEL[c.key + ":" + v] || v)}</span>`).join("")}</div>`
  ).join("") + `<p class="muted small">${esc(TAX.status[i.status] || i.status)}${i.edited_by ? " por " + esc(i.edited_by) : ""}${i.model && !i.edited_by ? " · " + esc(i.model) : ""}</p>`;
  setEditMode(false);
  updateNav();
  if (!$("#detail").open) $("#detail").showModal();
}

// Navigate through the current filtered results (crosses page boundaries)
function currentIndex() { return HITS.findIndex((i) => i.id === current?.id); }
function updateNav() {
  const idx = currentIndex();
  $("#d-prev").disabled = idx <= 0;
  $("#d-next").disabled = idx < 0 || idx >= HITS.length - 1;
  $("#d-pos").textContent = idx >= 0 ? `${idx + 1} de ${HITS.length.toLocaleString("es")}` : "";
}
function step(delta) {
  if (!$("#d-edit").hidden) return; // don't lose an unsent correction
  const idx = currentIndex() + delta;
  if (idx < 0 || idx >= HITS.length) return;
  openDetail(HITS[idx].id);
  const page = Math.floor(idx / PER_PAGE) + 1;
  if (page !== state.page) { state.page = page; render(); }
  // preload the next image in the same direction
  const nxt = HITS[idx + delta];
  if (nxt) new Image().src = nxt.img;
}

function setEditMode(on) {
  $("#d-view").hidden = on;
  $("#d-edit").hidden = !on;
  $("#d-edit-btn").hidden = on || !REPO;
  $("#d-send-btn").hidden = !on;
  $("#d-cancel-btn").hidden = !on;
  $("#d-help").hidden = !on;
  $("#d-prev").hidden = $("#d-next").hidden = on;
  if (on) renderEditor();
}

function renderEditor() {
  const i = current;
  const text = (f, l) => `<label class="edit-field"><span>${l}</span><input type="text" data-text="${f}" value="${esc(i[f])}"></label>`;
  $("#d-edit").innerHTML = text("subject", "Tema") + text("painter", "Artista") + text("brand", "Marca") +
    TAX.categories.map((c) => `<div class="edit-field"><span>${esc(c.label)}${c.single ? " (una)" : ""}</span><div class="chips">` +
      c.values.map((v) => `<label><input type="${c.single ? "radio" : "checkbox"}" name="e_${c.key}" data-cat="${c.key}" value="${v.key}"
        ${(i.tags[c.key] || []).includes(v.key) ? "checked" : ""}>${esc(v.label)}</label>`).join("") + `</div></div>`).join("") +
    `<label class="edit-field"><span>Descripción</span><textarea data-text="description" rows="3">${esc(i.description)}</textarea></label>`;
  // radios: allow unselecting by clicking again
  $("#d-edit").querySelectorAll("input[type=radio]").forEach((r) => r.addEventListener("mousedown", () => { r.dataset.was = r.checked; }));
  $("#d-edit").querySelectorAll("input[type=radio]").forEach((r) => r.addEventListener("click", () => { if (r.dataset.was === "true") r.checked = false; }));
}

function sendCorrection() {
  const edit = { id: current.id, tags: {} };
  $("#d-edit").querySelectorAll("[data-text]").forEach((el) => (edit[el.dataset.text] = el.value.trim()));
  for (const c of TAX.categories)
    edit.tags[c.key] = [...$("#d-edit").querySelectorAll(`input[data-cat="${c.key}"]:checked`)].map((x) => x.value);
  const title = `[corrección] ${current.subject || current.title}`.slice(0, 120);
  const body = "Corrección propuesta desde la web. No edites el bloque JSON.\n\n```json\n" + JSON.stringify(edit, null, 1) + "\n```\n";
  const url = `https://github.com/${REPO}/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`;
  window.open(url, "_blank", "noopener");
  setEditMode(false);
}

// --- Wiring -----------------------------------------------------------------------------
async function init() {
  const [data, tax] = await Promise.all([fetch("data/miniatures.json").then((r) => r.json()),
                                         fetch("data/taxonomy.json").then((r) => r.json())]);
  ITEMS = data.items; REPO = data.repo; TAX = tax;
  buildFacets();
  loadHash();
  const tagged = ITEMS.filter((i) => i.status !== "pending").length;
  $("#stats").textContent = `${ITEMS.length.toLocaleString("es")} miniaturas · ${tagged.toLocaleString("es")} etiquetadas`;
  render();

  $("#facets").addEventListener("change", (e) => {
    const f = e.target.dataset.f;
    if (!f) return;
    (state.sel[f] ||= new Set())[e.target.checked ? "add" : "delete"](e.target.value);
    state.page = 1; render();
  });
  let t;
  $("#q").addEventListener("input", (e) => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value.toLowerCase().trim(); state.page = 1; render(); }, 200); });
  $("#match-all").addEventListener("change", (e) => { state.matchAll = e.target.checked; state.page = 1; render(); });
  $("#clear").addEventListener("click", () => { state.sel = {}; state.q = ""; $("#q").value = ""; state.page = 1; render(); });
  $("#prev").addEventListener("click", () => { state.page--; render(); scrollTo(0, 0); });
  $("#next").addEventListener("click", () => { state.page++; render(); scrollTo(0, 0); });
  $("#grid").addEventListener("click", (e) => { const c = e.target.closest(".card"); if (c) openDetail(c.dataset.id); });
  $("#d-prev").addEventListener("click", () => step(-1));
  $("#d-next").addEventListener("click", () => step(1));
  document.addEventListener("keydown", (e) => {
    if (!$("#detail").open || e.target.matches?.("input[type=text], textarea")) return;
    if (e.key === "ArrowLeft") { e.preventDefault(); step(-1); }
    if (e.key === "ArrowRight") { e.preventDefault(); step(1); }
  });
  $("#d-edit-btn").addEventListener("click", () => setEditMode(true));
  $("#d-cancel-btn").addEventListener("click", () => setEditMode(false));
  $("#d-send-btn").addEventListener("click", sendCorrection);
  $("#toggle-filters").addEventListener("click", () => $("#filters").classList.toggle("open"));
}

init().catch((e) => { $("#grid").innerHTML = `<p>No se pudieron cargar los datos: ${esc(e.message)}</p>`; });
