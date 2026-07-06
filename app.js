const KOKUBUNJI_CENTER = [35.7101, 139.4623];

const state = {
  stores: [],
  filtered: [],
  map: null,
  markerLayer: null,
  markers: new Map(),
  activeStoreId: null,
  showMissingOnly: false,
};

const els = {
  query: document.querySelector("#query"),
  category: document.querySelector("#category"),
  storeCount: document.querySelector("#store-count"),
  pinCount: document.querySelector("#pin-count"),
  storeList: document.querySelector("#store-list"),
  statusText: document.querySelector("#status-text"),
  progressBar: document.querySelector("#progress-bar"),
  fitVisible: document.querySelector("#fit-visible"),
  showMissing: document.querySelector("#show-missing"),
  placeholder: document.querySelector("#map-placeholder"),
};

init();

async function init() {
  setupMap();
  await loadStores();
  bindEvents();
  applyFilters();
  [600, 1500, 3000].forEach((delay) => {
    setTimeout(() => {
      state.map.invalidateSize();
      fitVisibleMarkers();
    }, delay);
  });
}

function setupMap() {
  state.map = L.map("map", {
    zoomControl: true,
    preferCanvas: true,
  }).setView(KOKUBUNJI_CENTER, 14);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(state.map);

  state.markerLayer = L.layerGroup().addTo(state.map);
  window.__debugMap = state.map;
  els.placeholder.classList.add("hidden");
}

async function loadStores() {
  const geocoded = await fetchJson("./stores_geocoded.json");
  const fallback = geocoded || (await fetchJson("./stores.json")) || [];
  state.stores = fallback.map((store) => ({
    ...store,
    lat: numericOrNull(store.lat),
    lng: numericOrNull(store.lng),
  }));
  state.filtered = [...state.stores];
  renderCategoryOptions();
  updateStatus(buildStatusText());
  setProgress(100);
}

async function fetchJson(url) {
  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) return null;
    return response.json();
  } catch {
    return null;
  }
}

function bindEvents() {
  els.query.addEventListener("input", applyFilters);
  els.category.addEventListener("change", applyFilters);
  els.fitVisible.addEventListener("click", fitVisibleMarkers);
  els.showMissing.addEventListener("click", () => {
    state.showMissingOnly = !state.showMissingOnly;
    els.showMissing.classList.toggle("active", state.showMissingOnly);
    els.showMissing.textContent = state.showMissingOnly ? "全店舗に戻す" : "位置未取得のみ";
    applyFilters();
  });
}

function applyFilters() {
  const query = normalizeSearch(els.query.value);
  const category = els.category.value;

  state.filtered = state.stores.filter((store) => {
    const text = normalizeSearch(`${store.name} ${store.localAddress} ${store.category}`);
    const hasPosition = hasLatLng(store);
    return (
      (!query || text.includes(query)) &&
      (!category || store.category === category) &&
      (!state.showMissingOnly || !hasPosition)
    );
  });

  renderMarkers();
  renderList();
  updateCounts();
  updateStatus(buildStatusText());
}

function renderMarkers() {
  state.markerLayer.clearLayers();
  state.markers.clear();

  for (const store of state.filtered) {
    if (!hasLatLng(store)) continue;
    const marker = L.marker([store.lat, store.lng], { title: store.name });
    marker.bindPopup(popupHtml(store));
    marker.on("click", () => {
      state.activeStoreId = store.id;
      renderList();
    });
    marker.addTo(state.markerLayer);
    state.markers.set(store.id, marker);
  }
  window.__debugMarkerCount = state.markers.size;
}

function renderCategoryOptions() {
  const categories = [...new Set(state.stores.map((store) => store.category))].sort((a, b) => a.localeCompare(b, "ja"));
  for (const category of categories) {
    const option = document.createElement("option");
    option.value = category;
    option.textContent = category;
    els.category.appendChild(option);
  }
}

function renderList() {
  const fragment = document.createDocumentFragment();
  const visibleStores = state.filtered.slice(0, 220);
  for (const store of visibleStores) {
    const button = document.createElement("button");
    const hasPosition = hasLatLng(store);
    button.type = "button";
    button.className = `store-card${state.activeStoreId === store.id ? " active" : ""}${!hasPosition ? " missing" : ""}`;
    button.innerHTML = `
      <h2>${escapeHtml(store.name)}</h2>
      <p>${escapeHtml(store.localAddress)}</p>
      <p class="category">${escapeHtml(hasPosition ? store.category : `${store.category} / 位置未取得`)}</p>
    `;
    button.addEventListener("click", () => openStore(store));
    fragment.appendChild(button);
  }

  if (state.filtered.length > visibleStores.length) {
    const note = document.createElement("div");
    note.className = "store-card";
    note.innerHTML = `<p>一覧表示は先頭${visibleStores.length}件までです。検索で絞り込んでください。</p>`;
    fragment.appendChild(note);
  }

  els.storeList.replaceChildren(fragment);
}

function openStore(store) {
  state.activeStoreId = store.id;
  renderList();

  const marker = state.markers.get(store.id);
  if (!marker) return;
  marker.openPopup();
  state.map.setView(marker.getLatLng(), Math.max(state.map.getZoom(), 17), { animate: true });
}

function popupHtml(store) {
  const mapsUrl = `https://www.openstreetmap.org/?mlat=${store.lat}&mlon=${store.lng}#map=18/${store.lat}/${store.lng}`;
  return `
    <div class="info">
      <h2>${escapeHtml(store.name)}</h2>
      <p>${escapeHtml(store.localAddress)}</p>
      <p>${escapeHtml(store.category)}</p>
      <a href="${mapsUrl}" target="_blank" rel="noopener">OpenStreetMapで開く</a>
    </div>
  `;
}

function fitVisibleMarkers() {
  const markers = [...state.markers.values()];
  if (!markers.length) {
    state.map.setView(KOKUBUNJI_CENTER, 14);
    return;
  }
  const group = L.featureGroup(markers);
  window.__debugBounds = group.getBounds().toBBoxString();
  state.map.fitBounds(group.getBounds().pad(0.12), { maxZoom: 17 });
}

function updateCounts() {
  els.storeCount.textContent = `${state.filtered.length}店舗`;
  els.pinCount.textContent = `${state.markers.size}ピン`;
}

function buildStatusText() {
  const geocoded = state.stores.filter(hasLatLng).length;
  const missing = state.stores.length - geocoded;
  return `位置取得済み ${geocoded}/${state.stores.length} 件。${missing ? `未取得 ${missing} 件。` : "全店舗を地図表示できます。"}`;
}

function updateStatus(message) {
  els.statusText.textContent = message;
}

function setProgress(value) {
  els.progressBar.style.width = `${Math.max(0, Math.min(100, value))}%`;
}

function hasLatLng(store) {
  return Number.isFinite(store.lat) && Number.isFinite(store.lng);
}

function numericOrNull(value) {
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function normalizeSearch(value) {
  return value.toLowerCase().replace(/\s+/g, "");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
