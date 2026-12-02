/* ARUS Flood Outlook Lovelace Card & Visual Editor */
const CARD_VERSION = "0.1.3";

const ensureLeaflet = (() => {
  let promise = null;
  return () => {
    if (window.L) return Promise.resolve(window.L);
    if (!promise) {
      promise = new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = "/arus/leaflet.js?v=1.9.4";
        script.async = true;
        script.onload = () => resolve(window.L);
        script.onerror = () => reject(new Error("Failed to load bundled Leaflet"));
        document.head.appendChild(script);
      });
    }
    return promise;
  };
})();

const escapeHtml = (str) =>
  String(str ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));

const RISK_STYLES = {
  low: { label: "LOW RISK", bg: "rgba(16,185,129,0.22)", fg: "#d1fae5", border: "rgba(110,231,183,0.45)" },
  moderate: { label: "MODERATE", bg: "rgba(245,158,11,0.28)", fg: "#fef3c7", border: "rgba(252,211,77,0.55)" },
  high: { label: "HIGH RISK", bg: "rgba(249,115,22,0.32)", fg: "#ffedd5", border: "rgba(253,186,116,0.6)" },
  danger: { label: "DANGER", bg: "rgba(244,63,94,0.38)", fg: "#ffe4e6", border: "rgba(253,164,175,0.65)" },
};

function openNativeNav(lat, lon, name) {
  const ua = navigator.userAgent || "";
  const encoded = encodeURIComponent(name || "PPS");
  if (/iPad|iPhone|iPod/.test(ua)) {
    window.open(`maps://?daddr=${lat},${lon}&q=${encoded}`, "_blank");
  } else if (/Android/i.test(ua)) {
    window.open(`geo:${lat},${lon}?q=${lat},${lon}(${encoded})`, "_blank");
  } else {
    window.open(`https://www.google.com/maps/search/?api=1&query=${lat},${lon}`, "_blank", "noopener");
  }
}

class ArusCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {
      title: "ARUS Flood Outlook",
      max_pps: 3,
      show_map: true,
      show_depth_layer: true,
      show_warnings: true,
    };
    this._hass = null;
    this._data = null;
    this._activeEntity = null;
    this._showDepth = true;
    this._showPps = true;
    this._map = null;
    this._layerGroup = null;
    this._depthOverlay = null;
    this._ppsMarkers = new Map();
    this._resizeObserver = null;
    this._lastFetchKey = null;
  }

  static getConfigElement() {
    return document.createElement("arus-card-editor");
  }

  static getStubConfig() {
    return {
      title: "ARUS Flood Outlook",
      max_pps: 3,
      show_map: true,
      show_depth_layer: true,
      show_warnings: true,
    };
  }

  setConfig(config) {
    this._config = {
      title: "ARUS Flood Outlook",
      max_pps: 3,
      show_map: true,
      show_depth_layer: true,
      show_warnings: true,
      ...config,
    };
    this._showDepth = this._config.show_depth_layer !== false;
    this._activeEntity = this._config.entity || null;
    this._renderShell();
    this._fetchData(true);
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      this._renderShell();
      this._fetchData(true);
    } else {
      this._renderPills();
    }
  }

  getCardSize() {
    return this._config.show_map === false ? 4 : 8;
  }

  disconnectedCallback() {
    if (this._resizeObserver) {
      this._resizeObserver.disconnect();
      this._resizeObserver = null;
    }
    if (this._map) {
      this._map.remove();
      this._map = null;
    }
  }

  _getSwitcherEntities() {
    if (!this._hass) return [];
    const list = [];
    const seen = new Set();
    const add = (id, label, icon) => {
      if (!id || seen.has(id) || !this._hass.states[id]) return;
      const st = this._hass.states[id];
      if (st.attributes?.latitude == null || st.attributes?.longitude == null) return;
      seen.add(id);
      list.push({ id, label, icon, lat: Number(st.attributes.latitude), lon: Number(st.attributes.longitude) });
    };

    if (this._config.entity) {
      const st = this._hass.states[this._config.entity];
      add(this._config.entity, st?.attributes?.friendly_name || this._config.entity, "📍");
    }
    add("zone.home", "Home", "🏠");

    const uid = this._hass.user?.id;
    if (uid) {
      for (const [id, st] of Object.entries(this._hass.states)) {
        if (id.startsWith("person.") && st.attributes?.user_id === uid) {
          add(id, st.attributes.friendly_name || id.replace("person.", ""), "🧭");
          break;
        }
      }
    }
    return list;
  }

  _getActiveCoords() {
    const entities = this._getSwitcherEntities();
    const active = entities.find((e) => e.id === this._activeEntity) || entities[0];
    if (active) {
      this._activeEntity = active.id;
      return { lat: active.lat, lon: active.lon, label: active.label };
    }
    return {
      lat: this._hass?.config?.latitude ?? null,
      lon: this._hass?.config?.longitude ?? null,
      label: "Configured",
    };
  }

  async _fetchData(force = false) {
    if (!this._hass) return;
    const coords = this._getActiveCoords();
    const key = `${coords.lat ?? ""},${coords.lon ?? ""}`;
    if (!force && key === this._lastFetchKey && this._data) return;
    this._lastFetchKey = key;

    try {
      const msg = { type: "arus/get_card_data" };
      if (coords.lat != null && coords.lon != null) {
        msg.lat = coords.lat;
        msg.lon = coords.lon;
      }
      const res = await this._hass.callWS(msg);
      this._data = res;
      this._updateView();
    } catch (err) {
      const sub = this.shadowRoot?.getElementById("header-sub");
      if (sub) sub.textContent = "Waiting for ARUS coordinator…";
    }
  }

  _renderShell() {
    if (!this.shadowRoot) return;
    this.shadowRoot.innerHTML = `
      <link rel="stylesheet" href="/arus/leaflet.css?v=1.9.4">
      <style>
        :host { display: block; }
        ha-card { overflow: hidden; border-radius: var(--ha-card-border-radius, 14px); }
        .hdr {
          background: linear-gradient(125deg, #0284c7 0%, #0369a1 55%, #0f4c81 100%);
          color: #fff;
          padding: 12px 14px;
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 10px;
        }
        .hdr-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
        .emblem {
          width: 34px; height: 34px; border-radius: 10px;
          background: rgba(255,255,255,0.16);
          border: 1px solid rgba(255,255,255,0.22);
          display: flex; align-items: center; justify-content: center; flex-shrink: 0;
        }
        .title { font-size: 14px; font-weight: 600; line-height: 1.2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .sub { font-size: 12px; color: rgba(224,242,254,0.92); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 2px; }
        .risk-pill {
          font-size: 11px; font-weight: 700; letter-spacing: 0.04em;
          padding: 4px 10px; border-radius: 999px; border: 1px solid transparent; flex-shrink: 0;
        }
        .body { padding: 10px 12px 12px; display: flex; flex-direction: column; gap: 10px; }
        .bar { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
        .pills { display: flex; align-items: center; gap: 6px; overflow-x: auto; }
        .pill {
          font-size: 12px; font-weight: 500; padding: 4px 10px; border-radius: 999px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.25));
          background: transparent; color: var(--primary-text-color); cursor: pointer; white-space: nowrap;
        }
        .pill.active { background: #0284c7; color: #fff; border-color: #0284c7; }
        .studio-link { font-size: 12px; font-weight: 500; color: #0284c7; text-decoration: none; white-space: nowrap; }
        .metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
        .metric {
          border: 1px solid var(--divider-color, rgba(127,127,127,0.22));
          border-radius: 10px; padding: 7px 8px;
          background: var(--secondary-background-color, rgba(127,127,127,0.06));
        }
        .m-lbl { font-size: 11px; color: var(--secondary-text-color); }
        .m-val { font-size: 13px; font-weight: 600; margin-top: 2px; font-variant-numeric: tabular-nums; }
        .map-wrap {
          position: relative; height: 210px; border-radius: 12px; overflow: hidden;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.25));
        }
        .map-el { width: 100%; height: 100%; }
        .map-controls {
          position: absolute; top: 8px; right: 8px; z-index: 500;
          display: flex; gap: 4px; background: rgba(15,23,42,0.72); padding: 3px; border-radius: 8px;
        }
        .map-btn {
          border: none; border-radius: 6px; padding: 3px 8px; font-size: 11px; font-weight: 600;
          color: rgba(255,255,255,0.75); background: transparent; cursor: pointer;
        }
        .map-btn.on { background: #0284c7; color: #fff; }
        .map-btn:disabled { opacity: 0.4; cursor: default; }
        .map-legend {
          position: absolute; bottom: 8px; left: 8px; z-index: 500;
          background: rgba(15,23,42,0.72); color: #fff; border-radius: 8px;
          padding: 4px 8px; font-size: 11px; display: flex; align-items: center; gap: 6px;
          pointer-events: none;
        }
        .map-grad {
          width: 52px; height: 7px; border-radius: 99px;
          background: linear-gradient(90deg, #38bdf8, #2563eb, #1e1b4b);
        }
        .warn {
          display: flex; align-items: center; justify-content: space-between; gap: 8px;
          padding: 8px 10px; border-radius: 10px;
          background: rgba(245,158,11,0.12); border: 1px solid rgba(245,158,11,0.32); font-size: 12px;
        }
        .warn-txt { min-width: 0; }
        .warn-title { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .warn-sub { font-size: 11px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .list-hdr { display: flex; justify-content: space-between; font-size: 12px; color: var(--secondary-text-color); font-weight: 500; }
        .pps-list {
          border: 1px solid var(--divider-color, rgba(127,127,127,0.22));
          border-radius: 10px; overflow: hidden;
        }
        .pps-row {
          display: flex; align-items: center; justify-content: space-between; gap: 8px;
          padding: 8px 10px; border-bottom: 1px solid var(--divider-color, rgba(127,127,127,0.18));
        }
        .pps-row:last-child { border-bottom: none; }
        .pps-info { min-width: 0; }
        .pps-name { font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .pps-meta { font-size: 11px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .pps-actions { display: flex; align-items: center; gap: 4px; flex-shrink: 0; }
        .act-btn {
          height: 26px; padding: 0 8px; border-radius: 7px; font-size: 11px; font-weight: 600;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.3));
          background: transparent; color: var(--primary-text-color); cursor: pointer; text-decoration: none;
          display: inline-flex; align-items: center; justify-content: center;
        }
        .act-btn.primary { background: #0284c7; border-color: #0284c7; color: #fff; }
        .footer { display: flex; justify-content: space-between; font-size: 11px; color: var(--secondary-text-color); }
        @media (max-width: 420px) { .metrics { grid-template-columns: repeat(2, 1fr); } }
      </style>
      <ha-card>
        <div class="hdr">
          <div class="hdr-left">
            <div class="emblem">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M2 15c2.5-2 4.5-2 7 0s4.5 2 7 0 4.5-2 6 0"/>
                <path d="M2 19c2.5-2 4.5-2 7 0s4.5 2 7 0 4.5-2 6 0"/>
                <path d="M12 3v7m0 0-3-3m3 3 3-3"/>
              </svg>
            </div>
            <div style="min-width:0">
              <div class="title" id="hdr-title">${escapeHtml(this._config.title || "ARUS Flood Outlook")}</div>
              <div class="sub" id="header-sub">Loading…</div>
            </div>
          </div>
          <div class="risk-pill" id="risk-pill">LOW RISK</div>
        </div>
        <div class="body">
          <div class="bar">
            <div class="pills" id="pills"></div>
            <a class="studio-link" id="studio-link" href="https://arus.mata.ngo/" target="_blank" rel="noopener">3D Studio ↗</a>
          </div>
          <div class="metrics">
            <div class="metric"><div class="m-lbl">Local Depth</div><div class="m-val" id="m-local">—</div></div>
            <div class="metric"><div class="m-lbl">Basin Peak</div><div class="m-val" id="m-peak">—</div></div>
            <div class="metric"><div class="m-lbl">Antecedent</div><div class="m-val" id="m-rain">—</div></div>
            <div class="metric"><div class="m-lbl">Open PPS</div><div class="m-val" id="m-pps">—</div></div>
          </div>
          <div class="map-wrap" id="map-wrap" style="display:${this._config.show_map === false ? "none" : "block"}">
            <div class="map-el" id="map-el"></div>
            <div class="map-controls">
              <button class="map-btn ${this._showDepth ? "on" : ""}" id="btn-depth">Depth</button>
              <button class="map-btn ${this._showPps ? "on" : ""}" id="btn-pps">PPS</button>
              <button class="map-btn" id="btn-peak" title="Zoom to basin peak flood cell">Peak</button>
              <button class="map-btn" id="btn-center" title="Center on active location">⌖</button>
            </div>
            <div class="map-legend"><span>0.15m</span><div class="map-grad"></div><span>2.5m+</span></div>
          </div>
          <div id="warn-box"></div>
          <div class="list-hdr">
            <span>Nearest JKM PPS Relief Centers</span>
            <span id="pps-victims"></span>
          </div>
          <div class="pps-list" id="pps-list"></div>
          <div class="footer">
            <span>ARUS · JKM InfoBencana · METMalaysia</span>
            <span id="cycle-lbl">v${CARD_VERSION}</span>
          </div>
        </div>
      </ha-card>
    `;

    this.shadowRoot.getElementById("btn-depth")?.addEventListener("click", () => {
      this._showDepth = !this._showDepth;
      this.shadowRoot.getElementById("btn-depth")?.classList.toggle("on", this._showDepth);
      this._renderMapLayers();
    });
    this.shadowRoot.getElementById("btn-pps")?.addEventListener("click", () => {
      this._showPps = !this._showPps;
      this.shadowRoot.getElementById("btn-pps")?.classList.toggle("on", this._showPps);
      this._renderMapLayers();
    });
    this.shadowRoot.getElementById("btn-peak")?.addEventListener("click", () => {
      this._focusPeakCell();
    });
    this.shadowRoot.getElementById("btn-center")?.addEventListener("click", () => {
      if (this._map && this._data?.lat != null && this._data?.lon != null) {
        this._map.setView([this._data.lat, this._data.lon], 11, { animate: true });
      }
    });

    this._renderPills();
    if (this._data) this._updateView();
  }

  _renderPills() {
    const container = this.shadowRoot?.getElementById("pills");
    if (!container) return;
    const entities = this._getSwitcherEntities();
    container.innerHTML = "";
    for (const ent of entities) {
      const btn = document.createElement("button");
      btn.className = `pill ${ent.id === this._activeEntity ? "active" : ""}`;
      btn.textContent = `${ent.icon} ${ent.label}`;
      btn.addEventListener("click", () => {
        this._activeEntity = ent.id;
        this._renderPills();
        this._fetchData(true);
      });
      container.appendChild(btn);
    }
  }

  _updateView() {
    if (!this._data || !this._data.ready || !this.shadowRoot) return;
    const d = this._data;
    const coords = this._getActiveCoords();

    const sub = this.shadowRoot.getElementById("header-sub");
    if (sub) {
      const basin = d.basin_id ? d.basin_id.replace(/-/g, " ").replace(/\b\w/g, (m) => m.toUpperCase()) : "Malaysia";
      sub.textContent = `${basin} · ${coords.label}`;
    }

    const risk = RISK_STYLES[d.risk_level] || RISK_STYLES.low;
    const pill = this.shadowRoot.getElementById("risk-pill");
    if (pill) {
      pill.textContent = risk.label;
      pill.style.background = risk.bg;
      pill.style.color = risk.fg;
      pill.style.borderColor = risk.border;
    }

    const link = this.shadowRoot.getElementById("studio-link");
    if (link && d.lat != null && d.lon != null) {
      link.href = `https://arus.mata.ngo/?lat=${d.lat.toFixed(4)}&lon=${d.lon.toFixed(4)}&zoom=11`;
    }

    this.shadowRoot.getElementById("m-local").textContent = `${Number(d.local_depth_m || 0).toFixed(2)} m`;
    this.shadowRoot.getElementById("m-peak").textContent = `${Number(d.basin_peak_m || 0).toFixed(2)} m`;
    const peakBtn = this.shadowRoot.getElementById("btn-peak");
    if (peakBtn) peakBtn.disabled = !(Number(d.basin_peak_m || 0) > 0);
    this.shadowRoot.getElementById("m-rain").textContent = d.antecedent_rain_mm != null ? `${Math.round(d.antecedent_rain_mm)} mm` : "—";
    this.shadowRoot.getElementById("m-pps").textContent = String(d.active_flood_pps_count ?? 0);
    this.shadowRoot.getElementById("pps-victims").textContent = `${d.total_flood_victims ?? 0} victims nationwide`;
    this.shadowRoot.getElementById("cycle-lbl").textContent = d.cycle_iso ? `Cycle ${d.cycle_iso.slice(11, 16)} UTC` : `v${CARD_VERSION}`;

    const warnBox = this.shadowRoot.getElementById("warn-box");
    if (warnBox) {
      if (this._config.show_warnings !== false && d.warnings?.length) {
        const w = d.warnings[0];
        warnBox.innerHTML = `
          <div class="warn">
            <div class="warn-txt">
              <div class="warn-title">⚠️ ${escapeHtml(w.title_en || w.title_bm)}</div>
              <div class="warn-sub">METMalaysia · ${d.warnings.length} active warning(s)</div>
            </div>
          </div>
        `;
      } else {
        warnBox.innerHTML = "";
      }
    }

    const listEl = this.shadowRoot.getElementById("pps-list");
    if (listEl) {
      const maxPps = Number(this._config.max_pps || 3);
      const floodOnly = (d.shelters || []).filter((s) => s.disaster_type?.toLowerCase() === "banjir");
      const rows = (floodOnly.length ? floodOnly : (d.shelters || [])).slice(0, maxPps);
      if (!rows.length) {
        listEl.innerHTML = `<div class="pps-row"><div class="pps-meta">No active JKM PPS relief centers reported.</div></div>`;
      } else {
        listEl.innerHTML = rows
          .map(
            (s) => `
          <div class="pps-row">
            <div class="pps-info">
              <div class="pps-name">${escapeHtml(s.name)}</div>
              <div class="pps-meta">${s.distance_km != null ? `${s.distance_km} km · ` : ""}${escapeHtml(s.district || s.state)} · ${s.victims} victims (${s.capacity_pct}%)</div>
            </div>
            <div class="pps-actions">
              <a class="act-btn" href="https://infobencanajkmv2.jkm.gov.my/" target="_blank" rel="noopener" title="JKM InfoBencana">i</a>
              <button class="act-btn" data-map-id="${s.id}">Map</button>
              <button class="act-btn primary" data-nav-id="${s.id}">Navigate</button>
            </div>
          </div>`
          )
          .join("");

        listEl.querySelectorAll("[data-map-id]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const id = Number(btn.getAttribute("data-map-id"));
            const marker = this._ppsMarkers.get(id);
            if (marker && this._map) {
              this._map.setView(marker.getLatLng(), 13, { animate: true });
              marker.openPopup();
            }
          });
        });
        listEl.querySelectorAll("[data-nav-id]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const id = Number(btn.getAttribute("data-nav-id"));
            const s = (d.shelters || []).find((x) => x.id === id);
            if (s) openNativeNav(s.lat, s.lon, s.name);
          });
        });
      }
    }

    if (this._config.show_map !== false) {
      this._initAndRenderMap();
    }
  }

  async _initAndRenderMap() {
    const mapEl = this.shadowRoot?.getElementById("map-el");
    if (!mapEl || !this._data) return;
    const L = await ensureLeaflet();
    const lat = this._data.lat ?? 3.009;
    const lon = this._data.lon ?? 101.787;

    if (!this._map) {
      this._map = L.map(mapEl, { scrollWheelZoom: false, attributionControl: false }).setView([lat, lon], 11);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18,
        referrerPolicy: "strict-origin-when-cross-origin",
      }).addTo(this._map);
      this._layerGroup = L.layerGroup().addTo(this._map);

      this._resizeObserver = new ResizeObserver(() => {
        if (this._map) this._map.invalidateSize({ pan: false });
      });
      this._resizeObserver.observe(mapEl);
      setTimeout(() => this._map && this._map.invalidateSize({ pan: false }), 200);
    } else {
      this._map.setView([lat, lon], 11);
    }

    this._renderMapLayers();
  }

  _focusPeakCell() {
    const grid = this._data?.grid;
    if (!this._map || !grid?.depth_cm?.length || !grid.cols || !grid.rows || !window.L) return;
    let maxCm = 0;
    let maxIdx = -1;
    for (let i = 0; i < grid.depth_cm.length; i++) {
      if (grid.depth_cm[i] > maxCm) {
        maxCm = grid.depth_cm[i];
        maxIdx = i;
      }
    }
    if (maxIdx < 0 || maxCm <= 0) return;
    const row = Math.floor(maxIdx / grid.cols);
    const col = maxIdx % grid.cols;
    const [minLon, minLat, maxLon, maxLat] = grid.bounds;
    const peakLat = maxLat - ((row + 0.5) / grid.rows) * (maxLat - minLat);
    const peakLon = minLon + ((col + 0.5) / grid.cols) * (maxLon - minLon);
    this._map.setView([peakLat, peakLon], 13, { animate: true });
    window.L.popup()
      .setLatLng([peakLat, peakLon])
      .setContent(`<strong>Basin Peak Flood</strong><br/>${(maxCm / 100).toFixed(2)} m`)
      .openOn(this._map);
  }

  _renderMapLayers() {
    if (!this._map || !this._layerGroup || !this._data || !window.L) return;
    const L = window.L;
    this._layerGroup.clearLayers();
    this._ppsMarkers.clear();

    const { lat, lon, grid, shelters } = this._data;

    // On-demand 128x128 flood depth canvas overlay
    if (this._showDepth && grid && grid.depth_cm?.length && grid.cols && grid.rows) {
      const [minLon, minLat, maxLon, maxLat] = grid.bounds;
      const canvas = document.createElement("canvas");
      canvas.width = grid.cols;
      canvas.height = grid.rows;
      const ctx = canvas.getContext("2d");
      const img = ctx.createImageData(grid.cols, grid.rows);
      const thrCm = Math.round((grid.threshold_m || 0.15) * 100);
      for (let i = 0; i < grid.depth_cm.length; i++) {
        const cm = grid.depth_cm[i];
        if (cm < thrCm) continue;
        const p = i * 4;
        const t = Math.min(cm / 200, 1);
        img.data[p] = Math.round(56 - t * 36);
        img.data[p + 1] = Math.round(189 - t * 125);
        img.data[p + 2] = Math.round(248 - t * 70);
        img.data[p + 3] = Math.round(115 + t * 110);
      }
      ctx.putImageData(img, 0, 0);
      L.imageOverlay(canvas.toDataURL(), [[minLat, minLon], [maxLat, maxLon]], {
        interactive: false,
      }).addTo(this._layerGroup);
    }

    // Active home/person marker + dashed 5km ring
    if (lat != null && lon != null) {
      L.circle([lat, lon], {
        radius: 5000,
        color: "#0284c7",
        weight: 1.5,
        dashArray: "5 5",
        fillOpacity: 0.04,
      }).addTo(this._layerGroup);
      L.circleMarker([lat, lon], {
        radius: 7,
        color: "#ffffff",
        weight: 2.5,
        fillColor: "#0284c7",
        fillOpacity: 1,
      }).addTo(this._layerGroup);
    }

    // JKM PPS pins
    if (this._showPps && shelters?.length) {
      for (const s of shelters) {
        if (!s.lat || !s.lon) continue;
        const m = L.circleMarker([s.lat, s.lon], {
          radius: 6,
          color: "#ffffff",
          weight: 1.5,
          fillColor: "#0f766e",
          fillOpacity: 0.95,
        }).bindPopup(
          `<strong>${escapeHtml(s.name)}</strong><br/>${escapeHtml(s.district || s.state)} · ${s.victims} victims (${s.capacity_pct}%)`
        );
        m.addTo(this._layerGroup);
        this._ppsMarkers.set(s.id, m);
      }
    }
  }
}

class ArusCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = {
      title: "ARUS Flood Outlook",
      max_pps: 3,
      show_map: true,
      show_depth_layer: true,
      show_warnings: true,
      ...config,
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) this._form.hass = hass;
  }

  _render() {
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.schema = [
        { name: "title", selector: { text: {} } },
        { name: "entity", selector: { entity: { domain: ["person", "zone"] } } },
        { name: "max_pps", selector: { number: { min: 1, max: 10, mode: "box" } } },
        { name: "show_map", selector: { boolean: {} } },
        { name: "show_depth_layer", selector: { boolean: {} } },
        { name: "show_warnings", selector: { boolean: {} } },
      ];
      this._form.computeLabel = (s) =>
        ({
          title: "Card title",
          entity: "Default person / zone entity",
          max_pps: "Max PPS rows",
          show_map: "Show interactive map",
          show_depth_layer: "Show flood depth overlay by default",
          show_warnings: "Show METMalaysia warning banner",
        }[s.name] || s.name);
      this._form.addEventListener("value-changed", (ev) => {
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: ev.detail.value }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = this._config;
  }
}

customElements.define("arus-card", ArusCard);
customElements.define("arus-card-editor", ArusCardEditor);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "arus-card",
  name: "ARUS Flood Outlook",
  description: "Malaysian flood outlook, depth overlay, METMalaysia warnings, and JKM PPS relief centers.",
  preview: true,
});
