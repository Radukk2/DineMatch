// ---------- Config vizual ----------
const CUISINE_STYLE = {
  "Italian": ["🍝", "#fde2d0", "#f6b58f"],
  "Pizza": ["🍕", "#fee7c7", "#f8b86a"],
  "North Indian": ["🍛", "#fde8c4", "#eaa64a"],
  "South Indian": ["🥘", "#fdecc8", "#e8b25a"],
  "Mughlai": ["🍢", "#fbe1c6", "#e19b5b"],
  "Chinese": ["🥡", "#fbd9d3", "#ee8f7f"],
  "Japanese": ["🍣", "#fde0e4", "#f29aa8"],
  "Sushi": ["🍣", "#fde0e4", "#f29aa8"],
  "Mediterranean": ["🫒", "#e3efd9", "#a9cc8a"],
  "Fast Food": ["🍔", "#fef0c5", "#f5c74f"],
  "Burger": ["🍔", "#fef0c5", "#f5c74f"],
  "Cafe": ["☕", "#efe3d6", "#c9a888"],
  "Desserts": ["🍰", "#fbe3ef", "#eaa1c6"],
  "Bakery": ["🥐", "#f8e6cf", "#ddb27e"],
  "Seafood": ["🦐", "#d9ecf4", "#86bfd8"],
  "Street Food": ["🌮", "#fbe8cc", "#eab36a"],
  "Continental": ["🍽️", "#e6e4f3", "#aba6d8"],
  "French": ["🥖", "#e8e6f5", "#b4acdf"],
  "Thai": ["🍜", "#e2f1de", "#9dcf8f"],
  "Beverages": ["🧃", "#dff2ec", "#8dd0bb"],
  "Ice Cream": ["🍨", "#fbe3ef", "#eaa1c6"],
};
const DEFAULT_STYLE = ["🍽️", "#ece6dd", "#cdbfae"];
const CUISINE_ICON = {
  "Toate": "✨", "Italian": "🍝", "North Indian": "🍛", "Chinese": "🥡", "Japanese": "🍣",
  "Pizza": "🍕", "Mediterranean": "🫒", "Fast Food": "🍔", "Cafe": "☕", "Desserts": "🍰", "Seafood": "🦐",
};
const AVATAR_COLORS = ["#c2410c", "#0f766e", "#7c3aed", "#be123c", "#1d4ed8", "#a16207"];

// ---------- Stare ----------
const state = {
  meta: null,
  users: {},
  user: "user_1",
  filters: { city: "New Delhi", cuisine: "Toate", price: 2, booking: false, delivery: false, discovery: false },
  scenario: null,
  mode: "hybrid",
  alpha: null,
  prev: null,   // instantaneu înainte de o apreciere, pentru comparația înainte/după
  recommId: null,
  items: [],
  liked: new Set(),
  reqSeq: 0,
};

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, body) {
  const res = await fetch(path, body ? {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  } : undefined);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Eroare ${res.status}`);
  return data;
}

function toast(msg, isErr = false) {
  const el = document.createElement("div");
  el.className = "toast" + (isErr ? " err" : "");
  el.innerHTML = `<span>${isErr ? "⚠️" : "✓"}</span><span>${esc(msg)}</span>`;
  $("#toasts").appendChild(el);
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 300); }, 3200);
}

function styleFor(cuisines) {
  for (const c of cuisines || []) if (CUISINE_STYLE[c]) return CUISINE_STYLE[c];
  return DEFAULT_STYLE;
}
function coverHTML(item, extra = "") {
  const [emoji, c1, c2] = styleFor(item.cuisines);
  return `<div class="cover" style="background:linear-gradient(135deg, ${c1}, ${c2})" ${extra}>
    <span class="cover-emoji">${emoji}</span></div>`;
}
function priceHTML(p) {
  const n = Math.max(0, Math.min(4, +p || 0));
  if (!n) return "N/A";
  return `<span class="price">${"$".repeat(n)}<span class="dim">${"$".repeat(4 - n)}</span></span>`;
}
function ratingHTML(r) {
  if (!r) return `<span class="rating new">Nou</span>`;
  const cls = r >= 4 ? "" : r >= 3.5 ? "mid" : "low";
  return `<span class="rating ${cls}">★ ${r.toFixed(1)}</span>`;
}
function avatarColor(id) {
  let h = 0; for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return AVATAR_COLORS[h % AVATAR_COLORS.length];
}
const fmt = (n) => Number(n || 0).toLocaleString("ro-RO");

// ---------- Utilizatori ----------
function renderUser() {
  const u = state.users[state.user] || { name: state.user, tagline: "" };
  $("#userName").textContent = u.name;
  $("#userTag").textContent = u.tagline;
  const av = $("#userAvatar");
  av.textContent = (u.name || "?").trim()[0].toUpperCase();
  av.style.background = avatarColor(state.user);
  const first = (u.name || "").split(" ")[0];
  $("#greeting").innerHTML = state.user === "user_cold_start"
    ? `Bun venit! <em>Hai să te cunoaștem.</em>`
    : `Bună, ${esc(first)}! <em>Unde mâncăm azi?</em>`;

  $("#userMenu").innerHTML = Object.entries(state.users).map(([id, x]) => `
    <button class="menu-item ${id === state.user ? "active" : ""}" data-user="${esc(id)}">
      <span class="avatar" style="background:${avatarColor(id)}">${esc((x.name || "?")[0].toUpperCase())}</span>
      <span class="user-meta"><span class="user-name">${esc(x.name)}</span><span class="user-tag">${esc(x.tagline)}</span></span>
      ${id === state.user ? '<span class="check">✓</span>' : ""}
    </button>`).join("");
}

function setUser(id, applyPreset = true) {
  hideEvo();
  state.user = id;
  state.liked.clear();
  const u = state.users[id];
  if (applyPreset && u) {
    state.filters = { city: u.city, price: u.price, booking: u.booking, delivery: u.delivery, cuisine: "Toate", discovery: state.filters.discovery };
  }
  renderUser();
  renderFilters();
  load();
}

// ---------- Filtre ----------
function segmentedHTML(value) {
  return [1, 2, 3, 4].map((n) =>
    `<button type="button" data-v="${n}" class="${n === value ? "on" : ""}">${"$".repeat(n)}</button>`).join("");
}

function renderFilters() {
  const f = state.filters;
  const cities = ["Toate orașele", ...state.meta.cities];
  $("#citySelect").innerHTML = cities.map((c) => `<option ${c === f.city ? "selected" : ""}>${esc(c)}</option>`).join("");
  $("#priceSeg").innerHTML = segmentedHTML(f.price);
  $("#bookingToggle").setAttribute("aria-pressed", f.booking);
  $("#deliveryToggle").setAttribute("aria-pressed", f.delivery);
  $("#discoveryToggle").setAttribute("aria-pressed", Boolean(f.discovery));
  document.querySelectorAll("#modeSeg [data-m]").forEach((b) => b.classList.toggle("on", b.dataset.m === state.mode));
  $("#cuisineRow").innerHTML = ["Toate", ...state.meta.cuisines].map((c) =>
    `<button class="chip ${c === f.cuisine ? "on" : ""}" data-c="${esc(c)}">${CUISINE_ICON[c] || "🍽️"} ${esc(c)}</button>`).join("");
  document.querySelectorAll(".scenario").forEach((el) => el.classList.toggle("active", el.dataset.id === state.scenario));
}

function changeFilter(patch) {
  hideEvo();
  Object.assign(state.filters, patch);
  state.scenario = null;
  renderFilters();
  load();
}

function renderScenarios() {
  $("#scenarioList").innerHTML = state.meta.scenarios.map((s, i) => `
    <button class="scenario" data-id="${s.id}">
      <span class="scenario-num">${i + 1}</span>
      <span><span class="scenario-title">${esc(s.title)}</span><span class="scenario-sub">${esc(s.subtitle)}</span></span>
    </button>`).join("");
}

// ---------- Recomandări ----------
function renderSkeleton() {
  $("#grid").innerHTML = Array.from({ length: 6 }, () => `
    <article class="card skeleton">
      <div class="cover"></div>
      <div class="card-body">
        <div class="bar" style="width:70%;height:18px"></div>
        <div class="bar" style="width:45%"></div>
        <div class="bar" style="width:85%"></div>
        <div class="bar" style="width:100%;height:40px;margin-top:8px"></div>
      </div>
    </article>`).join("");
  $("#resultCount").textContent = "";
}

const SOURCE_LABEL = {
  cf: ["👥", "Colaborativ"],
  cbf: ["🧩", "Conținut"],
  both: ["⚡", "Hibrid"],
};
function sourceHTML(src) {
  const s = SOURCE_LABEL[src];
  return s ? `<span class="source source-${src}">${s[0]} ${s[1]}</span>` : "";
}
function scoreBar(label, v, cls) {
  const pct = Math.round((Number(v) || 0) * 100);
  return `<div class="score-row"><span>${label}</span><div class="score-track"><div class="score-fill ${cls}" style="width:${pct}%"></div></div><b>${pct}</b></div>`;
}

// ---------- Evoluție (înainte / după) ----------
function hideEvo() {
  state.prev = null;
  const b = $("#evoBanner");
  if (b) b.hidden = true;
}

function showEvolution(prev, data) {
  let fresh = 0, up = 0;
  state.items.forEach((x, i) => {
    if (!prev.ranks.has(x.id)) { x.delta = "new"; fresh++; }
    else {
      const d = prev.ranks.get(x.id) - i;
      x.delta = d;
      if (d > 0) up++;
    }
  });
  const gone = [...prev.ranks.keys()].filter((id) => !state.items.some((x) => x.id === id)).length;
  const alphaTxt = data.mode === "hybrid" && prev.alpha !== null && prev.alpha !== data.alpha
    ? `<span class="evo-pill">α ${prev.alpha} → ${data.alpha}</span>` : "";
  const b = $("#evoBanner");
  b.innerHTML = `
    <div class="evo-icon">📈</div>
    <div>
      <b>Ce s-a schimbat după ce ai apreciat „${esc(prev.liked.name)}”</b>
      <div class="evo-stats">
        <span class="evo-pill new">${fresh} noi în listă</span>
        <span class="evo-pill up">${up} au urcat</span>
        <span class="evo-pill">${gone} au ieșit</span>
        ${alphaTxt}
      </div>
    </div>`;
  b.hidden = false;
}

function deltaHTML(d) {
  if (d === undefined || d === 0) return "";
  if (d === "new") return `<span class="delta new">NOU</span>`;
  return d > 0 ? `<span class="delta up">▲${d}</span>` : `<span class="delta down">▼${-d}</span>`;
}

function cardHTML(it, i) {
  const tags = it.cuisines.slice(0, 3).map((c) => `<span class="tag">${esc(c)}</span>`).join("")
    + (it.booking ? `<span class="tag green">Rezervare</span>` : "")
    + (it.delivery ? `<span class="tag amber">Livrare</span>` : "");
  const loc = [it.locality, it.city].filter(Boolean).join(", ");
  return `
  <article class="card" style="animation-delay:${i * 50}ms">
    <div style="position:relative">
      ${coverHTML(it, `data-open="${esc(it.id)}"`)}
      <span class="rank">#${i + 1}${deltaHTML(it.delta)}</span>
      ${sourceHTML(it.source)}
      ${ratingHTML(it.rating)}
    </div>
    <div class="card-body">
      <h3 class="card-title" data-open="${esc(it.id)}">${esc(it.name)}</h3>
      <div class="loc">📍 ${esc(loc || "—")}</div>
      <div class="tags">${tags || '<span class="tag">Specific variat</span>'}</div>
      <p class="reason">${esc((it.reasons || [])[0] || "")}</p>
      <div class="facts">
        <span>${priceHTML(it.price_range)}</span>
        <span><b>${fmt(it.avg_cost)}</b> ${esc(it.currency)} / 2 pers.</span>
        <span><b>${fmt(it.votes)}</b> recenzii</span>
      </div>
      <div class="card-actions">
        <button class="btn btn-ghost" data-open="${esc(it.id)}">Vezi detalii</button>
        <button class="like-btn ${state.liked.has(it.id) ? "liked" : ""}" data-like="${esc(it.id)}" title="Îmi place — recomandă-mi similare" aria-label="Îmi place">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M12 21s-7.5-4.6-9.6-9.3C.9 8.2 3 4.5 6.6 4.5c2 0 3.4 1.1 4.4 2.5 1-1.4 2.4-2.5 4.4-2.5 3.6 0 5.7 3.7 4.2 7.2C19.5 16.4 12 21 12 21z"/></svg>
        </button>
      </div>
    </div>
  </article>`;
}

function renderResults() {
  const grid = $("#grid");
  $("#resultCount").textContent = state.items.length ? `· ${state.items.length}` : "";
  if (!state.items.length) {
    grid.innerHTML = `<div class="empty">
      <div class="empty-emoji">🔍</div>
      <h3>Niciun restaurant nu bifează toate filtrele</h3>
      <p>Încearcă un buget mai mare, alt oraș sau renunță la rezervare / livrare.</p>
      <button class="btn btn-dark" id="relaxBtn">Relaxează filtrele</button>
    </div>`;
    return;
  }
  grid.innerHTML = state.items.map(cardHTML).join("");
}

async function load() {
  const seq = ++state.reqSeq;
  renderSkeleton();
  $("#techUser").textContent = state.user;
  try {
    const data = await api("/api/recommend", { user: state.user, filters: state.filters, count: 9, discovery: state.filters.discovery, mode: state.mode });
    if (seq !== state.reqSeq) return;
    state.items = (data.items || []).map((it) => ({
      ...it,
      cuisines: Array.isArray(it.cuisines) ? it.cuisines
        : typeof it.cuisines === "string" ? it.cuisines.split(",").map((c) => c.trim()).filter(Boolean)
        : [],
      rating: Number(it.rating) || 0,
    }));
    state.recommId = data.recommId;
    const prev = state.prev;
    state.prev = null;
    if (prev) showEvolution(prev, data);
    state.alpha = data.alpha;
    $("#techReql").textContent = data.reql;
    $("#techDiscovery").textContent = data.discovery ? "activ (diversity 0.7 · rotation 0.8)" : "inactiv";
    $("#techRecomm").textContent = data.recommId || "—";
    const modeName = { hybrid: "hibrid ponderat", cf: "colaborativ (Recombee · recombee:personal)", cbf: "content-based (local, TF-IDF pe bucătării)" }[data.mode];
    $("#techMode").textContent = data.mode === "hybrid"
      ? `${modeName} · α = ${data.alpha} (CF) / ${(1 - data.alpha).toFixed(2)} (conținut) · ${data.interactions} interacțiuni${data.alpha === 0 ? " → cold start, doar conținut" : ""}`
      : modeName;
    renderResults();
  } catch (e) {
    if (seq !== state.reqSeq) return;
    $("#grid").innerHTML = `<div class="empty"><div class="empty-emoji">⚠️</div>
      <h3>Nu s-au putut încărca recomandările</h3><p>${esc(e.message)}</p>
      <button class="btn btn-dark" id="retryBtn">Încearcă din nou</button></div>`;
  }
}

// ---------- Detalii ----------
function openDrawer(id) {
  const it = state.items.find((x) => x.id === id);
  if (!it) return;
  const loc = [it.locality, it.city].filter(Boolean).join(", ");
  $("#drawerBody").innerHTML = `
    <div style="position:relative">${coverHTML(it)}${ratingHTML(it.rating)}</div>
    <div class="drawer-content">
      <div>
        <p class="eyebrow">${esc(it.cuisines.join(" · ") || "Specific variat")}</p>
        <h2>${esc(it.name)}</h2>
      </div>
      <div class="stats">
        <div class="stat"><div class="stat-v">${it.rating ? it.rating.toFixed(1) : "—"}</div><div class="stat-l">rating</div></div>
        <div class="stat"><div class="stat-v">${fmt(it.votes)}</div><div class="stat-l">recenzii</div></div>
        <div class="stat"><div class="stat-v">${priceHTML(it.price_range)}</div><div class="stat-l">nivel preț</div></div>
      </div>
      <div class="why">
        <p class="why-title">De ce ți-l recomandăm</p>
        ${(it.reasons || []).map((r) => `<p class="why-reason">• ${esc(r)}</p>`).join("")}
        ${it.scores ? scoreBar("Colaborativ", it.scores.cf, "cf") + scoreBar("Conținut", it.scores.cbf, "cbf") + scoreBar("Hibrid", it.scores.hybrid, "hy") : ""}
      </div>
      <div class="info-row"><span class="ic">📍</span><div>${esc(it.address || "Adresă indisponibilă")}<small>${esc(loc)}</small></div></div>
      <div class="info-row"><span class="ic">💳</span><div>${fmt(it.avg_cost)} ${esc(it.currency)}<small>cost estimat pentru 2 persoane</small></div></div>
      <div class="info-row"><span class="ic">📅</span><div>${it.booking ? "Acceptă rezervări" : "Fără rezervări"}<small>rezervare masă</small></div></div>
      <div class="info-row"><span class="ic">🛵</span><div>${it.delivery ? "Livrează online" : "Fără livrare online"}<small>livrare</small></div></div>
      <button class="btn btn-accent btn-block" data-like="${esc(it.id)}">
        ${state.liked.has(it.id) ? "❤️ Salvat în preferințe" : "❤️ Îmi place — recomandă-mi similare"}
      </button>
    </div>`;
  $("#overlay").hidden = false;
  $("#drawer").classList.add("open");
  $("#drawer").setAttribute("aria-hidden", "false");

  api("/api/view", { user: state.user, item: id, recommId: it.recommId })
    .then(() => toast(`Vizualizare înregistrată: ${it.name}`))
    .catch((e) => toast(e.message, true));
}

function closeDrawer() {
  $("#drawer").classList.remove("open");
  $("#drawer").setAttribute("aria-hidden", "true");
  $("#overlay").hidden = true;
}

async function like(id) {
  const it = state.items.find((x) => x.id === id);
  if (!it || state.liked.has(id)) return;
  state.liked.add(id);
  document.querySelectorAll(`[data-like="${CSS.escape(id)}"]`).forEach((b) => b.classList.add("liked"));
  try {
    await api("/api/like", { user: state.user, item: id, recommId: it.recommId });
    toast(`Preferință salvată pentru ${it.name}. Actualizăm lista…`);
    closeDrawer();
    state.prev = {
      ranks: new Map(state.items.map((x, i) => [x.id, i])),
      alpha: state.alpha,
      liked: it,
    };
    setTimeout(load, 700);
  } catch (e) {
    state.liked.delete(id);
    toast(e.message, true);
    renderResults();
  }
}

// ---------- Onboarding ----------
const ob = { price: 2, cuisines: new Set(["Italian"]) };

function openModal() {
  $("#obCity").innerHTML = state.meta.cities.map((c) => `<option>${esc(c)}</option>`).join("");
  $("#obPrice").innerHTML = segmentedHTML(ob.price);
  $("#obCuisines").innerHTML = state.meta.cuisines.map((c) =>
    `<button type="button" class="chip ${ob.cuisines.has(c) ? "on" : ""}" data-c="${esc(c)}">${CUISINE_ICON[c] || "🍽️"} ${esc(c)}</button>`).join("");
  $("#obError").hidden = true;
  $("#modal").hidden = false;
  setTimeout(() => $("#obName").focus(), 50);
}
const closeModal = () => { $("#modal").hidden = true; };

// ---------- Evenimente ----------
function bind() {
  $("#userBtn").addEventListener("click", (e) => { e.stopPropagation(); $("#userSwitch").classList.toggle("open"); });
  document.addEventListener("click", () => $("#userSwitch").classList.remove("open"));
  $("#userMenu").addEventListener("click", (e) => {
    const b = e.target.closest("[data-user]");
    if (b) { state.scenario = null; setUser(b.dataset.user); }
  });

  $("#scenarioList").addEventListener("click", (e) => {
    const b = e.target.closest(".scenario");
    if (!b) return;
    const s = state.meta.scenarios.find((x) => x.id === b.dataset.id);
    state.filters = { ...s.filters };
    state.scenario = s.id;
    setUser(s.user, false);
    toast(`Scenariu aplicat: ${s.title}`);
  });

  $("#citySelect").addEventListener("change", (e) => changeFilter({ city: e.target.value }));
  $("#priceSeg").addEventListener("click", (e) => {
    const b = e.target.closest("[data-v]"); if (b) changeFilter({ price: +b.dataset.v });
  });
  $("#bookingToggle").addEventListener("click", () => changeFilter({ booking: !state.filters.booking }));
  $("#deliveryToggle").addEventListener("click", () => changeFilter({ delivery: !state.filters.delivery }));
  $("#discoveryToggle").addEventListener("click", () => changeFilter({ discovery: !state.filters.discovery }));
  $("#modeSeg").addEventListener("click", (e) => {
    const b = e.target.closest("[data-m]");
    if (!b || b.dataset.m === state.mode) return;
    state.mode = b.dataset.m;
    renderFilters();
    load();
  });
  $("#cuisineRow").addEventListener("click", (e) => {
    const b = e.target.closest("[data-c]"); if (b) changeFilter({ cuisine: b.dataset.c });
  });

  $("#resetBtn").addEventListener("click", async () => {
    const u = state.users[state.user];
    const btn = $("#resetBtn");
    btn.disabled = true;
    try {
      const r = await api(`/api/users/${encodeURIComponent(state.user)}/reset`, {});
      state.liked.clear();
      hideEvo();
      toast(`Istoricul lui ${u ? u.name : state.user} a fost resetat (${r.interactions} interacțiuni inițiale)`);
      load();
    } catch (e) {
      toast(e.message, true);
    } finally {
      btn.disabled = false;
    }
  });
  $("#techToggle").addEventListener("click", () => { $("#techPanel").hidden = !$("#techPanel").hidden; });

  $("#grid").addEventListener("click", (e) => {
    const lk = e.target.closest("[data-like]"); if (lk) return like(lk.dataset.like);
    const op = e.target.closest("[data-open]"); if (op) return openDrawer(op.dataset.open);
    if (e.target.closest("#relaxBtn")) return changeFilter({ price: 4, booking: false, delivery: false, cuisine: "Toate" });
    if (e.target.closest("#retryBtn")) return load();
  });
  $("#drawer").addEventListener("click", (e) => { const lk = e.target.closest("[data-like]"); if (lk) like(lk.dataset.like); });
  $("#drawerClose").addEventListener("click", closeDrawer);
  $("#overlay").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeDrawer(); closeModal(); } });

  $("#newUserBtn").addEventListener("click", openModal);
  $("#modalClose").addEventListener("click", closeModal);
  $("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") closeModal(); });
  $("#obPrice").addEventListener("click", (e) => {
    const b = e.target.closest("[data-v]"); if (!b) return;
    ob.price = +b.dataset.v; $("#obPrice").innerHTML = segmentedHTML(ob.price);
  });
  $("#obCuisines").addEventListener("click", (e) => {
    const b = e.target.closest("[data-c]"); if (!b) return;
    const c = b.dataset.c;
    ob.cuisines.has(c) ? ob.cuisines.delete(c) : ob.cuisines.add(c);
    b.classList.toggle("on");
  });
  $("#onboardForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = $("#obSubmit");
    btn.disabled = true; btn.textContent = "Se creează…";
    try {
      const name = $("#obName").value.trim();
      const res = await api("/api/users", { name, city: $("#obCity").value, price: ob.price, cuisines: [...ob.cuisines] });
      state.users[res.id] = res.user;
      closeModal();
      $("#obName").value = "";
      state.scenario = null;
      setUser(res.id);
      toast(`Contul „${name}” a fost creat!`);
    } catch (err) {
      $("#obError").textContent = err.message; $("#obError").hidden = false;
    } finally {
      btn.disabled = false; btn.textContent = "Creează contul";
    }
  });
}

// ---------- Start ----------
(async function init() {
  bind();
  renderSkeleton();
  try {
    state.meta = await api("/api/meta");
    state.users = state.meta.users;
    renderScenarios();
    setUser("user_1");
  } catch (e) {
    $("#grid").innerHTML = `<div class="empty"><div class="empty-emoji">⚠️</div><h3>Serverul nu răspunde</h3><p>${esc(e.message)}</p></div>`;
  }
})();
