/* ==========================================================================
   RESCUE360 — Live Web Platform Client (Vanilla JS)
   Connects directly to FastAPI REST + WebSocket APIs
   ========================================================================== */

(() => {
  "use strict";

  const API_BASE = window.location.origin;
  const DEMO_PASS = "RescueDemo!2026";
  const CATEGORIES = [
    "Cardiac",
    "Road Accident",
    "Fire",
    "Medical",
    "Personal Safety",
    "Natural Disaster",
    "Other",
  ];

  const state = {
    accessToken: localStorage.getItem("r360_token") || null,
    refreshToken: localStorage.getItem("r360_refresh") || null,
    user: null,
    tab: null,
    ws: null,
    // Victim state
    selectedCategory: "Cardiac",
    selectedPriority: "Critical",
    gps: { lat: 12.9756, lon: 77.6066, acc: 4.5, source: "gps", label: "MG Road, Bengaluru (Demo GPS)" },
    lastCreatedTrackingToken: null,
    chatMessages: [
      {
        role: "bot",
        urgent: false,
        text: "Ask for emergency first-aid steps (e.g., CPR, severe bleeding, burns, choking, road accident safety, fire evacuation). I retrieve guidance strictly from RESCUE360 approved, versioned documents and always cite sources.",
        citations: [],
      },
    ],
    // Cached lists
    activeEmergencies: [],
    historyEmergencies: [],
    contacts: [],
    analytics: null,
    responders: [],
    users: [],
    auditLogs: [],
    notifications: [],
    firstAidSources: [],
    nearbyResponders: [],
  };

  // --- DOM Helpers ---
  const $ = (sel, root = document) => root.querySelector(sel);
  const esc = (s) =>
    String(s ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");

  function fmtTime(iso) {
    if (!iso) return "—";
    try {
      return new Date(iso).toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return iso;
    }
  }

  function toast(msg, kind = "info") {
    const el = document.createElement("div");
    el.className = `toast ${kind}`;
    el.textContent = msg;
    $("#toast-container").appendChild(el);
    setTimeout(() => el.remove(), 4200);
  }

  function badgeClassForPriority(p) {
    if (p === "Critical") return "badge-critical";
    if (p === "High") return "badge-amber";
    return "badge-neutral";
  }

  function badgeClassForStatus(s) {
    if (s === "Resolved") return "badge-resolved";
    if (s === "Cancelled") return "badge-neutral";
    if (s === "Reported") return "badge-critical";
    return "badge-amber";
  }

  function haversineKm(lat1, lon1, lat2, lon2) {
    const R = 6371;
    const toRad = (d) => (d * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
    return (2 * R * Math.asin(Math.sqrt(a))).toFixed(2);
  }

  // --- API Client ---
  async function api(path, options = {}) {
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (state.accessToken) headers.Authorization = `Bearer ${state.accessToken}`;
    const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
    if (res.status === 401 && state.refreshToken && !options._retried) {
      const ok = await tryRefresh();
      if (ok) return api(path, { ...options, _retried: true });
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || `Request failed (${res.status})`);
    }
    return data;
  }

  async function tryRefresh() {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: state.refreshToken }),
      });
      if (!res.ok) return false;
      const data = await res.json();
      setSession(data);
      return true;
    } catch {
      return false;
    }
  }

  function setSession(data) {
    state.accessToken = data.access_token;
    state.refreshToken = data.refresh_token;
    state.user = data.user;
    localStorage.setItem("r360_token", data.access_token);
    localStorage.setItem("r360_refresh", data.refresh_token);
  }

  function clearSession() {
    state.accessToken = null;
    state.refreshToken = null;
    state.user = null;
    localStorage.removeItem("r360_token");
    localStorage.removeItem("r360_refresh");
    if (state.ws) {
      state.ws.close();
      state.ws = null;
    }
  }

  // --- WebSocket Live Sync ---
  function setWsStatus(label, dotClass) {
    const lbl = $("#ws-label");
    const dot = $("#ws-dot");
    if (lbl) lbl.textContent = label;
    if (dot) dot.className = `dot ${dotClass}`;
  }

  function connectLiveSocket(emergencyId = null) {
    if (state.ws) {
      state.ws.close();
      state.ws = null;
    }
    if (!state.accessToken || !state.user) return;
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    let url = null;
    if (state.user.role === "admin") {
      url = `${proto}//${window.location.host}/ws/admin/feed?token=${encodeURIComponent(state.accessToken)}`;
    } else if (emergencyId) {
      url = `${proto}//${window.location.host}/ws/tracking/${encodeURIComponent(emergencyId)}?token=${encodeURIComponent(state.accessToken)}`;
    } else {
      setWsStatus("Online", "live");
      return;
    }

    try {
      const ws = new WebSocket(url);
      state.ws = ws;
      ws.onopen = () => setWsStatus("Live Sync", "live");
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.event === "pong" || msg.event === "connected" || msg.event === "admin_feed_connected") return;
          if (msg.event === "sos_created") toast(`New SOS received: ${msg.reference_code} (${msg.priority})`, "error");
          if (msg.event === "responder_accepted") toast(`${msg.responder_name} accepted ${msg.reference_code}`, "success");
          if (msg.event === "status_updated") toast(`Status updated: ${msg.status}`, "info");
          refreshCurrentWorkspaceData();
        } catch {
          // ignore malformed
        }
      };
      ws.onclose = () => setWsStatus("Polling", "warn");
      ws.onerror = () => setWsStatus("Offline", "danger");
    } catch {
      setWsStatus("Offline", "danger");
    }
  }

  // --- Modal Helpers ---
  function openModal(html) {
    $("#modal-sheet").innerHTML = html;
    $("#modal-root").classList.remove("hidden");
  }

  function closeModal() {
    $("#modal-root").classList.add("hidden");
    $("#modal-sheet").innerHTML = "";
  }

  $("#modal-root").addEventListener("click", (e) => {
    if (e.target.id === "modal-root") closeModal();
  });

  // --- Tactical SVG Map (Zero external paid API keys!) ---
  function renderTacticalMap(points = [], opts = {}) {
    // Default bounding box around Bengaluru demo coordinates
    const lats = points.map((p) => p.lat).filter((v) => typeof v === "number");
    const lons = points.map((p) => p.lon).filter((v) => typeof v === "number");
    const minLat = lats.length ? Math.min(...lats, 12.93) - 0.012 : 12.92;
    const maxLat = lats.length ? Math.max(...lats, 12.99) + 0.012 : 13.0;
    const minLon = lons.length ? Math.min(...lons, 77.58) - 0.012 : 77.57;
    const maxLon = lons.length ? Math.max(...lons, 77.65) + 0.012 : 77.66;

    const W = 720;
    const H = 360;
    const project = (lat, lon) => ({
      x: ((lon - minLon) / Math.max(maxLon - minLon, 0.001)) * (W - 80) + 40,
      y: H - (((lat - minLat) / Math.max(maxLat - minLat, 0.001)) * (H - 70) + 35),
    });

    const routes = (opts.links || [])
      .map((l) => {
        const a = project(l.from.lat, l.from.lon);
        const b = project(l.to.lat, l.to.lon);
        return `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="#27D3B5" stroke-width="2.5" stroke-dasharray="6 5" opacity="0.85" />`;
      })
      .join("");

    const markers = points
      .map((p) => {
        const { x, y } = project(p.lat, p.lon);
        const color = p.kind === "emergency" ? "#FF3B47" : p.kind === "responder" ? "#27D3B5" : "#FFB547";
        const clickAttr = p.id ? `data-map-emg="${esc(p.id)}" style="cursor:pointer"` : "";
        return `
          <g ${clickAttr}>
            <circle cx="${x}" cy="${y}" r="18" fill="${color}" opacity="0.16" />
            <circle cx="${x}" cy="${y}" r="7.5" fill="${color}" stroke="#07142B" stroke-width="2" />
            <text x="${x + 12}" y="${y + 4}" fill="#F7F9FC" font-size="11.5" font-family="Atkinson Hyperlegible, sans-serif" font-weight="700">${esc(p.label)}</text>
          </g>`;
      })
      .join("");

    // Subtle city road curves for calm spatial depth (no harsh grid lines!)
    return `
      <div class="map-viewport" aria-label="Live tactical coordinate map">
        <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice">
          <path d="M-10,240 Q180,180 360,210 T740,140" fill="none" stroke="#1B3154" stroke-width="3" />
          <path d="M60,-10 Q150,140 240,200 T420,370" fill="none" stroke="#1B3154" stroke-width="2.5" />
          <path d="M-10,95 Q280,130 490,90 T740,115" fill="none" stroke="#162B4A" stroke-width="1.8" />
          <path d="M470,-10 Q450,170 530,270 T590,370" fill="none" stroke="#162B4A" stroke-width="1.8" />
          <circle cx="360" cy="180" r="110" fill="none" stroke="#1B3154" stroke-width="1" stroke-dasharray="3 6" />
          <circle cx="360" cy="180" r="195" fill="none" stroke="#1B3154" stroke-width="1" stroke-dasharray="3 6" />
          ${routes}
          ${markers}
        </svg>
        <div class="map-overlay-legend">
          <span class="map-legend-item"><span class="dot danger"></span>SOS / Emergency</span>
          <span class="map-legend-item"><span class="dot live"></span>Verified Responder</span>
          <span class="map-legend-item">Relative GPS Plot (Offline-Safe)</span>
        </div>
      </div>`;
  }

  // --- Auth Flow ---
  async function enterApp() {
    $("#auth-view").classList.add("hidden");
    $("#app-shell").classList.remove("hidden");
    $("#offline-banner").classList.remove("hidden");
    $("#user-display").textContent = `${state.user.full_name} (${state.user.role})`;
    $("#role-badge").textContent =
      state.user.role === "admin"
        ? "Command Center"
        : state.user.role === "responder"
        ? "Responder Console"
        : "Victim Beacon";

    const defaultTab =
      state.user.role === "admin"
        ? "overview"
        : state.user.role === "responder"
        ? "dispatch"
        : "sos";
    state.tab = defaultTab;

    renderNav();
    await refreshCurrentWorkspaceData();
    connectLiveSocket(state.activeEmergencies[0]?.id || null);
  }

  function exitToAuth() {
    clearSession();
    $("#app-shell").classList.add("hidden");
    $("#auth-view").classList.remove("hidden");
  }

  function renderNav() {
    const nav = $("#workspace-nav");
    let tabs = [];
    if (state.user.role === "victim") {
      tabs = [
        ["sos", "SOS Beacon"],
        ["tracking", "Live Rescue"],
        ["firstaid", "AI First Aid"],
        ["contacts", "Family Contacts"],
        ["history", "History"],
      ];
    } else if (state.user.role === "responder") {
      tabs = [
        ["dispatch", "Dispatch Queue"],
        ["active", "Active Rescue"],
        ["firstaid", "AI First Aid"],
        ["history", "History"],
      ];
    } else {
      tabs = [
        ["overview", "Command Overview"],
        ["incidents", "All Incidents"],
        ["responders", "Responders & Users"],
        ["analytics", "Analytics"],
        ["audit", "Audit Logs"],
        ["firstaid", "First-Aid Library"],
      ];
    }
    nav.innerHTML = tabs
      .map(
        ([id, label]) =>
          `<button class="nav-pill ${state.tab === id ? "active" : ""}" data-tab="${id}" id="nav-${id}" type="button">${esc(label)}</button>`
      )
      .join("");
    nav.querySelectorAll("[data-tab]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        state.tab = btn.dataset.tab;
        renderNav();
        await refreshCurrentWorkspaceData();
      })
    );
  }

  async function refreshCurrentWorkspaceData() {
    if (!state.user) return;
    try {
      if (state.user.role === "victim") {
        const [active, hist, contacts, nearby, sources] = await Promise.all([
          api("/emergencies/active"),
          api("/emergencies/history"),
          api("/family/contacts"),
          api(`/responders/nearby?latitude=${state.gps.lat}&longitude=${state.gps.lon}`),
          api("/ai/first-aid/sources"),
        ]);
        state.activeEmergencies = active;
        state.historyEmergencies = hist;
        state.contacts = contacts;
        state.nearbyResponders = nearby;
        state.firstAidSources = sources;
      } else if (state.user.role === "responder") {
        const [me, active, hist, sources] = await Promise.all([
          api("/auth/me"),
          api("/emergencies/active"),
          api("/emergencies/history"),
          api("/ai/first-aid/sources"),
        ]);
        state.user = me;
        state.activeEmergencies = active;
        state.historyEmergencies = hist;
        state.firstAidSources = sources;
      } else if (state.user.role === "admin") {
        const [analytics, active, hist, responders, users, auditLogs, notifications, sources] =
          await Promise.all([
            api("/admin/analytics"),
            api("/emergencies/active"),
            api("/emergencies/history"),
            api("/admin/responders"),
            api("/admin/users"),
            api("/admin/audit-logs"),
            api("/admin/notifications"),
            api("/ai/first-aid/sources"),
          ]);
        state.analytics = analytics;
        state.activeEmergencies = active;
        state.historyEmergencies = hist;
        state.responders = responders;
        state.users = users;
        state.auditLogs = auditLogs;
        state.notifications = notifications;
        state.firstAidSources = sources;
      }
      renderWorkspace();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function renderWorkspace() {
    const view = $("#workspace-view");
    if (state.tab === "firstaid") {
      view.innerHTML = renderFirstAidView();
      bindFirstAidEvents();
      return;
    }
    if (state.tab === "history") {
      view.innerHTML = renderHistoryView();
      bindIncidentRows();
      return;
    }

    if (state.user.role === "victim") {
      if (state.tab === "sos") {
        view.innerHTML = renderVictimSOS();
        bindVictimSOSEvents();
      } else if (state.tab === "tracking") {
        view.innerHTML = renderVictimTracking();
        bindVictimTrackingEvents();
      } else if (state.tab === "contacts") {
        view.innerHTML = renderContactsView();
        bindContactsEvents();
      }
    } else if (state.user.role === "responder") {
      if (state.tab === "dispatch") {
        view.innerHTML = renderResponderDispatch();
        bindResponderEvents();
      } else if (state.tab === "active") {
        view.innerHTML = renderResponderActive();
        bindResponderEvents();
      }
    } else {
      if (state.tab === "overview") {
        view.innerHTML = renderAdminOverview();
        bindIncidentRows();
        bindMapClicks();
      } else if (state.tab === "incidents") {
        view.innerHTML = renderHistoryView("All Emergencies & Incidents");
        bindIncidentRows();
      } else if (state.tab === "responders") {
        view.innerHTML = renderAdminResponders();
        bindAdminResponderEvents();
      } else if (state.tab === "analytics") {
        view.innerHTML = renderAdminAnalytics();
      } else if (state.tab === "audit") {
        view.innerHTML = renderAdminAudit();
      }
    }
  }

  // ==========================================================================
  // VICTIM VIEWS
  // ==========================================================================
  function renderVictimSOS() {
    const active = state.activeEmergencies[0];
    const cats = CATEGORIES.map(
      (c) =>
        `<button type="button" class="cat-chip ${state.selectedCategory === c ? "selected" : ""}" data-cat="${esc(c)}">${esc(c)}</button>`
    ).join("");

    return `
      <div class="victim-grid">
        <div class="card beacon-card">
          <span class="badge ${active ? "badge-critical" : "badge-teal"}">
            ${active ? `Active Alert · ${esc(active.reference_code)}` : "Beacon Armed · Ready"}
          </span>
          <h2 style="margin-top: 12px;">Press &amp; Hold for SOS</h2>
          <p class="muted-sm" style="max-width: 380px; margin-top: 6px;">
            Hold the beacon for 1.8 seconds to prevent accidental triggers. AI never delays or blocks SOS persistence.
          </p>

          <div class="beacon-stage" id="beacon-stage">
            <div class="beacon-ring r1"></div>
            <div class="beacon-ring r2"></div>
            <div class="beacon-ring r3"></div>
            <svg class="beacon-progress-svg" viewBox="0 0 226 226" aria-hidden="true">
              <circle class="beacon-progress-circle" id="beacon-progress" cx="113" cy="113" r="102"></circle>
            </svg>
            <button class="beacon-button" id="sos-hold-btn" type="button" aria-label="Hold 1.8 seconds to send SOS">
              <span class="beacon-sos-label">SOS</span>
              <span class="beacon-hold-hint" id="beacon-status-text">HOLD 1.8s</span>
            </button>
          </div>

          <div class="category-chips" role="group" aria-label="Emergency category">
            ${cats}
          </div>

          <div class="w-full" style="text-align: left;">
            <div class="field">
              <label for="sos-desc">Optional Brief Details (helps responder prepare)</label>
              <textarea class="textarea" id="sos-desc" placeholder="e.g., Chest pain near metro entrance, breathing fast..."></textarea>
            </div>
            <div class="flex gap-3" style="flex-wrap: wrap; align-items: center; justify-content: space-between;">
              <label class="flex items-center gap-2 muted-sm" style="cursor:pointer;">
                <input type="checkbox" id="sos-consent-loc" checked /> Share GPS (${esc(state.gps.lat.toFixed(4))}, ${esc(state.gps.lon.toFixed(4))} ±${esc(state.gps.acc)}m)
              </label>
              <label class="flex items-center gap-2 muted-sm" style="cursor:pointer;">
                <input type="checkbox" id="sos-notify-fam" checked /> Alert ${state.contacts.length} family contact(s)
              </label>
            </div>
            <div class="flex gap-2" style="margin-top: 12px;">
              <button class="btn btn-ghost btn-sm" id="btn-refresh-gps" type="button">Use Browser GPS</button>
              <a href="tel:112" class="btn btn-danger btn-sm">Open 112 Dialer</a>
            </div>
          </div>
        </div>

        <div class="flex-col gap-4">
          ${
            active
              ? `<div class="card card-elevated" style="border-color: rgba(255,59,71,0.45);">
                  <div class="card-header">
                    <div>
                      <span class="badge badge-critical">LIVE · ${esc(active.status)}</span>
                      <h3 style="margin-top:8px;">${esc(active.category)} · ${esc(active.reference_code)}</h3>
                    </div>
                    <button class="btn btn-primary btn-sm" id="btn-goto-track" type="button">Live Map</button>
                  </div>
                  <p class="muted-sm">${esc(active.description || "Emergency reported")}</p>
                  <p class="muted-sm" style="margin-top: 8px;">
                    Assigned Responder: <strong>${esc(active.active_assignment?.responder_name || "Searching verified responders…")}</strong>
                  </p>
                  ${
                    state.lastCreatedTrackingToken
                      ? `<div class="notice-banner" style="margin-top:12px; margin-bottom:0; background: var(--night-navy); border-color: var(--outline); color: var(--mist);">
                          <span>Tracking Link: <a href="/track/${esc(state.lastCreatedTrackingToken)}" target="_blank">/track/${esc(state.lastCreatedTrackingToken.slice(0, 12))}…</a></span>
                          <button class="btn btn-danger btn-sm" id="btn-revoke-link" data-emg-id="${esc(active.id)}" type="button">Revoke</button>
                        </div>`
                      : ""
                  }
                </div>`
              : `<div class="card">
                  <h3>Quick Safety Readiness</h3>
                  <p class="muted-sm" style="margin-top: 6px;">Location ready: <strong>${esc(state.gps.label)}</strong></p>
                  <p class="muted-sm" style="margin-top: 4px;">Trusted family contacts: <strong>${state.contacts.length} configured</strong></p>
                  <p class="muted-sm" style="margin-top: 4px;">Verified responders online nearby: <strong>${state.nearbyResponders.length}</strong></p>
                </div>`
          }

          <div class="card">
            <div class="card-header">
              <h3>Nearby Verified Responders</h3>
              <span class="badge badge-teal">${state.nearbyResponders.length} Online</span>
            </div>
            ${
              state.nearbyResponders.length
                ? state.nearbyResponders
                    .slice(0, 4)
                    .map(
                      (r) => `
                  <div class="flex justify-between items-center" style="padding: 10px 0; border-bottom: 1px solid var(--outline-variant);">
                    <div>
                      <div style="font-weight:700;">${esc(r.full_name)}</div>
                      <div class="muted-sm">${esc(r.capabilities || "Verified Responder")}</div>
                    </div>
                    <span class="badge badge-teal tabular">${r.distance_km != null ? `${r.distance_km} km` : "Online"}</span>
                  </div>`
                    )
                    .join("")
                : `<div class="empty-state">No verified responders online right now. Call <strong>112</strong> directly for urgent help.</div>`
            }
          </div>
        </div>
      </div>`;
  }

  function bindVictimSOSEvents() {
    document.querySelectorAll("[data-cat]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.selectedCategory = btn.dataset.cat;
        renderWorkspace();
      })
    );

    $("#btn-refresh-gps")?.addEventListener("click", () => {
      if (!navigator.geolocation) {
        toast("Geolocation unavailable — using manual fallback.", "warn");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          state.gps = {
            lat: pos.coords.latitude,
            lon: pos.coords.longitude,
            acc: Math.round(pos.coords.accuracy || 10),
            source: "gps",
            label: "Device GPS Lock",
          };
          toast("GPS coordinates updated.", "success");
          renderWorkspace();
        },
        () => toast("GPS denied — staying on manual fallback location.", "warn")
      );
    });

    $("#btn-goto-track")?.addEventListener("click", () => {
      state.tab = "tracking";
      renderNav();
      refreshCurrentWorkspaceData();
    });

    $("#btn-revoke-link")?.addEventListener("click", async (e) => {
      const id = e.target.dataset.emgId;
      try {
        await api(`/emergencies/${id}/tracking-link/revoke`, { method: "POST" });
        state.lastCreatedTrackingToken = null;
        toast("Tracking link revoked immediately.", "success");
        renderWorkspace();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    // Press-and-hold 1.8s SOS Beacon interaction
    const stage = $("#beacon-stage");
    const btn = $("#sos-hold-btn");
    const circle = $("#beacon-progress");
    const hint = $("#beacon-status-text");
    if (!btn || !stage || !circle) return;

    const CIRC = 2 * Math.PI * 102;
    const HOLD_MS = 1800;
    let rafId = null;
    let startTime = 0;
    let triggered = false;

    const resetHold = () => {
      if (rafId) cancelAnimationFrame(rafId);
      rafId = null;
      if (!triggered) {
        stage.classList.remove("holding");
        circle.style.strokeDashoffset = String(CIRC);
        hint.textContent = "HOLD 1.8s";
      }
    };

    const submitSOS = async () => {
      triggered = true;
      stage.classList.remove("holding");
      stage.classList.add("sending");
      hint.textContent = "SENDING…";

      const description = $("#sos-desc")?.value?.trim() || `${state.selectedCategory} emergency reported via SOS Beacon`;
      const consentLoc = $("#sos-consent-loc")?.checked ?? true;
      const notifyFam = $("#sos-notify-fam")?.checked ?? true;
      const idemKey = `sos-${state.user.id}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

      try {
        const res = await api("/emergencies/sos", {
          method: "POST",
          body: JSON.stringify({
            idempotency_key: idemKey,
            category: state.selectedCategory,
            priority: state.selectedCategory === "Cardiac" ? "Critical" : null,
            description,
            latitude: consentLoc ? state.gps.lat : null,
            longitude: consentLoc ? state.gps.lon : null,
            accuracy_meters: consentLoc ? state.gps.acc : null,
            manual_address: state.gps.label,
            location_source: consentLoc ? state.gps.source : "none",
            share_location_consent: consentLoc,
            notify_family: notifyFam,
          }),
        });
        state.lastCreatedTrackingToken = res.tracking_token || state.lastCreatedTrackingToken;
        toast(`SOS Sent! Reference ${res.reference_code} (${res.priority})`, "success");
        connectLiveSocket(res.id);
        await refreshCurrentWorkspaceData();
      } catch (err) {
        stage.classList.remove("sending");
        hint.textContent = "RETRY";
        triggered = false;
        toast(`SOS failed: ${err.message}. Call 112 directly if urgent.`, "error");
      }
    };

    const startHold = (e) => {
      if (triggered) return;
      e.preventDefault();
      stage.classList.add("holding");
      startTime = performance.now();
      const step = (now) => {
        const elapsed = now - startTime;
        const pct = Math.min(1, elapsed / HOLD_MS);
        circle.style.strokeDashoffset = String(CIRC * (1 - pct));
        hint.textContent = `${((HOLD_MS - elapsed) / 1000).toFixed(1)}s`;
        if (pct >= 1) {
          submitSOS();
        } else {
          rafId = requestAnimationFrame(step);
        }
      };
      rafId = requestAnimationFrame(step);
    };

    btn.addEventListener("pointerdown", startHold);
    btn.addEventListener("pointerup", resetHold);
    btn.addEventListener("pointerleave", resetHold);
    btn.addEventListener("pointercancel", resetHold);
    btn.addEventListener("keydown", (e) => {
      if (e.key === " " || e.key === "Enter") startHold(e);
    });
    btn.addEventListener("keyup", resetHold);
  }

  function renderVictimTracking() {
    const active = state.activeEmergencies[0];
    if (!active) {
      return `<div class="card empty-state"><h2>No Active Emergency</h2><p class="muted" style="margin-top:8px;">When you trigger an SOS beacon, live responder tracking and status timeline appear here.</p></div>`;
    }
    const loc = active.latest_location;
    const pts = [];
    const links = [];
    if (loc?.latitude != null && loc?.longitude != null) {
      pts.push({ lat: loc.latitude, lon: loc.longitude, kind: "emergency", label: `You (${active.reference_code})` });
    }
    state.nearbyResponders.slice(0, 2).forEach((r) => {
      if (r.last_latitude != null && r.last_longitude != null) {
        pts.push({ lat: r.last_latitude, lon: r.last_longitude, kind: "responder", label: r.full_name });
        if (loc?.latitude != null) {
          links.push({ from: { lat: loc.latitude, lon: loc.longitude }, to: { lat: r.last_latitude, lon: r.last_longitude } });
        }
      }
    });

    return `
      <div class="victim-grid">
        <div class="card">
          <div class="card-header">
            <div>
              <span class="badge ${badgeClassForStatus(active.status)}">${esc(active.status)}</span>
              <h2 style="margin-top:8px;">${esc(active.reference_code)} · ${esc(active.category)}</h2>
            </div>
            <button class="btn btn-danger btn-sm" id="btn-cancel-emg" data-id="${esc(active.id)}" type="button">Cancel False Alarm</button>
          </div>
          ${renderTacticalMap(pts, { links })}
          <div class="flex justify-between items-center" style="margin-top:14px;">
            <span class="muted-sm tabular">Coordinates: ${loc?.latitude?.toFixed(5) ?? "Manual"} ${loc?.longitude?.toFixed(5) ?? ""}</span>
            <button class="btn btn-ghost btn-sm" id="btn-open-detail" data-id="${esc(active.id)}" type="button">Full Incident Details</button>
          </div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3>Response Status</h3>
            <span class="badge ${badgeClassForPriority(active.priority)}">${esc(active.priority)}</span>
          </div>
          <p class="muted-sm" style="margin-bottom:16px;">${esc(active.description || "")}</p>
          <div class="divider"></div>
          <p class="muted-sm">Assigned Responder: <strong>${esc(active.active_assignment?.responder_name || "Awaiting verified responder acceptance")}</strong></p>
          <p class="muted-sm" style="margin-top:8px;">Updated: <span class="tabular">${fmtTime(active.updated_at)}</span></p>
          <div class="flex gap-2" style="margin-top:18px;">
            <button class="btn btn-primary" id="btn-refresh-track" type="button">Refresh Live Status</button>
            <a href="tel:112" class="btn-112">CALL 112</a>
          </div>
        </div>
      </div>`;
  }

  function bindVictimTrackingEvents() {
    $("#btn-refresh-track")?.addEventListener("click", refreshCurrentWorkspaceData);
    $("#btn-open-detail")?.addEventListener("click", (e) => showIncidentModal(e.target.dataset.id));
    $("#btn-cancel-emg")?.addEventListener("click", (e) => {
      const id = e.target.dataset.id;
      openModal(`
        <h3>Confirm Cancel False Alarm</h3>
        <p class="muted-sm" style="margin:10px 0 16px;">Only cancel if you are safe. This stops live tracking and logs the cancellation in the audit trail.</p>
        <div class="field"><label for="cancel-reason">Reason</label><input class="input" id="cancel-reason" value="False alarm — I am safe" /></div>
        <div class="flex gap-2" style="justify-content:flex-end;">
          <button class="btn btn-ghost" id="m-close" type="button">Keep Active</button>
          <button class="btn btn-danger" id="m-confirm-cancel" type="button">Confirm Cancel</button>
        </div>
      `);
      $("#m-close").addEventListener("click", closeModal);
      $("#m-confirm-cancel").addEventListener("click", async () => {
        try {
          await api(`/emergencies/${id}/cancel`, {
            method: "POST",
            body: JSON.stringify({ confirmed: true, reason: $("#cancel-reason").value }),
          });
          closeModal();
          toast("Emergency cancelled and tracking link revoked.", "success");
          await refreshCurrentWorkspaceData();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });
  }

  // --- Contacts View ---
  function renderContactsView() {
    return `
      <div class="victim-grid">
        <div class="card">
          <div class="card-header"><h3>Trusted Family Contacts</h3><span class="badge badge-teal">${state.contacts.length} Active</span></div>
          ${
            state.contacts.length
              ? state.contacts
                  .map(
                    (c) => `
                <div class="flex justify-between items-center" style="padding:12px 0; border-bottom:1px solid var(--outline-variant);">
                  <div>
                    <div style="font-weight:700;">${esc(c.contact_name)} <span class="badge badge-neutral">${esc(c.relationship_label)}</span></div>
                    <div class="muted-sm tabular">${esc(c.phone)} · Consent: ${c.notify_consent ? "Yes" : "No"}</div>
                  </div>
                  <button class="btn btn-danger btn-sm" data-del-contact="${esc(c.id)}" type="button">Remove</button>
                </div>`
                  )
                  .join("")
              : `<div class="empty-state">No family contacts yet. Add a trusted person to alert during an SOS.</div>`
          }
        </div>
        <div class="card">
          <h3 style="margin-bottom:14px;">Add Family Contact</h3>
          <form id="contact-form">
            <div class="field"><label for="fc-name">Name</label><input class="input" id="fc-name" required placeholder="Meera Sharma" /></div>
            <div class="field"><label for="fc-phone">Phone</label><input class="input" id="fc-phone" required placeholder="+919800001234" /></div>
            <div class="field"><label for="fc-rel">Relationship</label><input class="input" id="fc-rel" required placeholder="Mother / Father / Friend" /></div>
            <label class="flex items-center gap-2 muted-sm" style="margin-bottom:16px;"><input type="checkbox" id="fc-consent" checked /> Consent to notify on active SOS</label>
            <button class="btn btn-primary w-full" type="submit">Save Contact</button>
          </form>
        </div>
      </div>`;
  }

  function bindContactsEvents() {
    $("#contact-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api("/family/contacts", {
          method: "POST",
          body: JSON.stringify({
            contact_name: $("#fc-name").value,
            phone: $("#fc-phone").value,
            relationship_label: $("#fc-rel").value,
            notify_consent: $("#fc-consent").checked,
          }),
        });
        toast("Family contact saved.", "success");
        await refreshCurrentWorkspaceData();
      } catch (err) {
        toast(err.message, "error");
      }
    });
    document.querySelectorAll("[data-del-contact]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        try {
          await api(`/family/contacts/${btn.dataset.delContact}`, { method: "DELETE" });
          toast("Contact removed.", "success");
          await refreshCurrentWorkspaceData();
        } catch (err) {
          toast(err.message, "error");
        }
      })
    );
  }

  // ==========================================================================
  // RESPONDER VIEWS
  // ==========================================================================
  function renderResponderDispatch() {
    const prof = state.user.responder_profile;
    const isVerified = prof?.verification_status === "verified";
    const openReqs = state.activeEmergencies.filter((e) => e.status === "Reported");

    return `
      <div class="card" style="margin-bottom: 20px;">
        <div class="flex justify-between items-center" style="flex-wrap:wrap; gap:14px;">
          <div>
            <div class="flex items-center gap-2">
              <span class="badge ${isVerified ? "badge-verified" : "badge-pending"}">${esc(prof?.verification_status || "pending")}</span>
              <span class="badge ${prof?.is_available ? "badge-teal" : "badge-neutral"}">${prof?.is_available ? "Online" : "Offline"}</span>
            </div>
            <h2 style="margin-top:8px;">Responder Dispatch Console</h2>
            <p class="muted-sm">${esc(prof?.capabilities || "Community Responder")}</p>
          </div>
          ${
            isVerified
              ? `<button class="btn ${prof?.is_available ? "btn-warning" : "btn-primary"}" id="btn-toggle-avail" data-next="${!prof?.is_available}" type="button">
                  ${prof?.is_available ? "Go Offline" : "Go Online"}
                </button>`
              : `<span class="badge badge-amber">Admin verification required before accepting rescues</span>`
          }
        </div>
      </div>

      ${
        !isVerified
          ? `<div class="card empty-state">
              <h3>Awaiting Administrator Verification</h3>
              <p class="muted-sm" style="margin-top:8px;">Per RESCUE360 safety rules, only admin-verified responders can receive or accept SOS dispatch requests. Switch to the Admin demo account to approve this responder.</p>
            </div>`
          : `<div class="card">
              <div class="card-header"><h3>Open Emergency Requests</h3><span class="badge badge-critical">${openReqs.length} Open</span></div>
              ${
                openReqs.length
                  ? openReqs
                      .map(
                        (e) => `
                    <div class="card-elevated flex justify-between items-center" style="margin-bottom:12px; flex-wrap:wrap; gap:12px;">
                      <div>
                        <div class="flex items-center gap-2">
                          <span class="badge ${badgeClassForPriority(e.priority)}">${esc(e.priority)}</span>
                          <strong>${esc(e.category)}</strong>
                          <span class="muted-sm tabular">${esc(e.reference_code)}</span>
                        </div>
                        <p class="muted-sm" style="margin-top:6px;">${esc(e.description || "SOS Triggered")}</p>
                        <p class="muted-sm" style="margin-top:4px;">Location: ${esc(e.latest_location?.manual_address || "GPS shared")}</p>
                      </div>
                      <div class="flex gap-2">
                        <button class="btn btn-primary" data-accept-emg="${esc(e.id)}" type="button">Accept Rescue</button>
                        <button class="btn btn-ghost" data-reject-emg="${esc(e.id)}" type="button">Decline</button>
                      </div>
                    </div>`
                      )
                      .join("")
                  : `<div class="empty-state">All clear — no open SOS requests awaiting acceptance right now.</div>`
              }
            </div>`
      }`;
  }

  function renderResponderActive() {
    const mine = state.activeEmergencies.filter(
      (e) => e.active_assignment?.responder_user_id === state.user.id
    );
    if (!mine.length) {
      return `<div class="card empty-state"><h3>No Active Assigned Rescue</h3><p class="muted-sm" style="margin-top:6px;">Accept an open SOS request from the Dispatch Queue to begin navigation and live tracking.</p></div>`;
    }
    const emg = mine[0];
    const nextSteps = ["En Route", "Arrived", "Assistance Started", "Resolved"];
    const loc = emg.latest_location;
    const pts = [];
    const links = [];
    if (loc?.latitude != null) {
      pts.push({ lat: loc.latitude, lon: loc.longitude, kind: "emergency", label: `Victim (${emg.reference_code})` });
    }
    pts.push({ lat: 12.9742, lon: 77.602, kind: "responder", label: "You" });
    if (loc?.latitude != null) {
      links.push({ from: { lat: 12.9742, lon: 77.602 }, to: { lat: loc.latitude, lon: loc.longitude } });
    }

    return `
      <div class="victim-grid">
        <div class="card">
          <div class="card-header">
            <div><span class="badge ${badgeClassForStatus(emg.status)}">${esc(emg.status)}</span><h2 style="margin-top:8px;">${esc(emg.reference_code)}</h2></div>
            <button class="btn btn-ghost btn-sm" id="btn-sim-gps" data-emg-id="${esc(emg.id)}" data-lat="${loc?.latitude ?? 12.975}" data-lon="${loc?.longitude ?? 77.605}" type="button">Send Live GPS Ping</button>
          </div>
          ${renderTacticalMap(pts, { links })}
        </div>
        <div class="card">
          <h3>Update Rescue Status</h3>
          <p class="muted-sm" style="margin: 8px 0 16px;">${esc(emg.description || "")}</p>
          <div class="flex-col gap-2">
            ${nextSteps
              .map(
                (st) =>
                  `<button class="btn ${st === "Resolved" ? "btn-primary" : "btn-ghost"} btn-lg w-full" data-status-emg="${esc(emg.id)}" data-new-status="${esc(st)}" type="button">${esc(st)}</button>`
              )
              .join("")}
          </div>
        </div>
      </div>`;
  }

  function bindResponderEvents() {
    $("#btn-toggle-avail")?.addEventListener("click", async (e) => {
      try {
        await api("/responders/availability", {
          method: "POST",
          body: JSON.stringify({
            is_available: e.target.dataset.next === "true",
            latitude: 12.9742,
            longitude: 77.602,
          }),
        });
        toast("Availability updated.", "success");
        await refreshCurrentWorkspaceData();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    document.querySelectorAll("[data-accept-emg]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        try {
          await api(`/responders/accept/${btn.dataset.acceptEmg}`, { method: "POST" });
          toast("Rescue accepted! Atomic lock acquired.", "success");
          state.tab = "active";
          renderNav();
          await refreshCurrentWorkspaceData();
        } catch (err) {
          toast(err.message, "error");
          await refreshCurrentWorkspaceData();
        }
      })
    );

    document.querySelectorAll("[data-reject-emg]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await api(`/responders/reject/${btn.dataset.rejectEmg}`, { method: "POST" });
        toast("Request declined.", "info");
      })
    );

    document.querySelectorAll("[data-status-emg]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        try {
          await api(`/emergencies/${btn.dataset.statusEmg}/status`, {
            method: "PATCH",
            body: JSON.stringify({ status: btn.dataset.newStatus }),
          });
          toast(`Rescue status updated to ${btn.dataset.newStatus}.`, "success");
          await refreshCurrentWorkspaceData();
        } catch (err) {
          toast(err.message, "error");
        }
      })
    );

    $("#btn-sim-gps")?.addEventListener("click", async (e) => {
      const targetLat = parseFloat(e.target.dataset.lat);
      const targetLon = parseFloat(e.target.dataset.lon);
      try {
        await api("/responders/location", {
          method: "POST",
          body: JSON.stringify({
            emergency_id: e.target.dataset.emgId,
            latitude: targetLat - 0.0012,
            longitude: targetLon - 0.0015,
            accuracy_meters: 4.1,
          }),
        });
        toast("Live GPS coordinate broadcast to Victim & Admin.", "success");
      } catch (err) {
        toast(err.message, "error");
      }
    });
  }

  // ==========================================================================
  // ADMIN COMMAND CENTER VIEWS
  // ==========================================================================
  function renderAdminOverview() {
    const a = state.analytics || {};
    const pts = [];
    state.activeEmergencies.forEach((e) => {
      if (e.latest_location?.latitude != null) {
        pts.push({
          id: e.id,
          lat: e.latest_location.latitude,
          lon: e.latest_location.longitude,
          kind: "emergency",
          label: `${e.reference_code} · ${e.category}`,
        });
      }
    });
    state.responders
      .filter((r) => r.verification_status === "verified" && r.is_available)
      .forEach((r, idx) => {
        pts.push({
          lat: 12.976 - idx * 0.014,
          lon: 77.603 + idx * 0.025,
          kind: "responder",
          label: r.full_name,
        });
      });

    return `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Active Emergencies</div>
          <div class="kpi-value" style="color: ${a.active_emergencies ? "var(--rescue-red)" : "var(--safe-teal)"};">${a.active_emergencies ?? 0}</div>
          <div class="kpi-sub">${a.total_emergencies ?? 0} total recorded</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Online Verified</div>
          <div class="kpi-value" style="color: var(--safe-teal);">${a.online_responders ?? 0}</div>
          <div class="kpi-sub">${a.verified_responders ?? 0} verified total</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Avg Resolution</div>
          <div class="kpi-value">${a.avg_resolution_minutes ?? "—"}<span style="font-size:20px; color:var(--mist);">m</span></div>
          <div class="kpi-sub">${a.resolved_emergencies ?? 0} resolved incidents</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Pending Verifications</div>
          <div class="kpi-value" style="color: ${a.pending_responders ? "var(--warning-amber)" : "var(--beacon-white)"};">${a.pending_responders ?? 0}</div>
          <div class="kpi-sub">Responders awaiting approval</div>
        </div>
      </div>

      <div class="admin-grid">
        <div class="card">
          <div class="card-header">
            <h3>Live Tactical Incident Map</h3>
            <span class="badge badge-neutral">Click marker to inspect</span>
          </div>
          ${renderTacticalMap(pts)}
        </div>
        <div class="card">
          <div class="card-header"><h3>Active Queue</h3><span class="badge badge-critical">${state.activeEmergencies.length} Active</span></div>
          ${
            state.activeEmergencies.length
              ? state.activeEmergencies
                  .map(
                    (e) => `
                  <div class="card-elevated" data-emg-row="${esc(e.id)}" style="cursor:pointer; margin-bottom:10px; padding:14px;">
                    <div class="flex justify-between items-center">
                      <strong class="tabular">${esc(e.reference_code)}</strong>
                      <span class="badge ${badgeClassForPriority(e.priority)}">${esc(e.priority)}</span>
                    </div>
                    <div class="muted-sm" style="margin-top:4px;">${esc(e.category)} · ${esc(e.status)}</div>
                    <div class="muted-sm" style="margin-top:4px;">${esc(e.creator_name || "Victim")} · ${fmtTime(e.created_at)}</div>
                  </div>`
                  )
                  .join("")
              : `<div class="empty-state">No active emergencies.</div>`
          }
        </div>
      </div>

      ${renderHistoryView("Recent Incident Log")}`;
  }

  function renderHistoryView(heading = "Emergency History") {
    return `
      <div class="card">
        <div class="card-header">
          <h3>${esc(heading)}</h3>
          <span class="badge badge-neutral">${state.historyEmergencies.length} records</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Reference</th><th>Category</th><th>Priority</th><th>Status</th><th>Responder</th><th>Created</th></tr>
            </thead>
            <tbody>
              ${
                state.historyEmergencies.length
                  ? state.historyEmergencies
                      .map(
                        (e) => `
                    <tr class="clickable" data-emg-row="${esc(e.id)}">
                      <td class="tabular" style="font-weight:700;">${esc(e.reference_code)}</td>
                      <td>${esc(e.category)}</td>
                      <td><span class="badge ${badgeClassForPriority(e.priority)}">${esc(e.priority)}</span></td>
                      <td><span class="badge ${badgeClassForStatus(e.status)}">${esc(e.status)}</span></td>
                      <td class="muted">${esc(e.active_assignment?.responder_name || "—")}</td>
                      <td class="muted tabular">${fmtTime(e.created_at)}</td>
                    </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="6" class="empty-state">No emergencies recorded yet.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>`;
  }

  function bindIncidentRows() {
    document.querySelectorAll("[data-emg-row]").forEach((el) =>
      el.addEventListener("click", () => showIncidentModal(el.dataset.emgRow))
    );
  }

  function bindMapClicks() {
    document.querySelectorAll("[data-map-emg]").forEach((el) =>
      el.addEventListener("click", () => showIncidentModal(el.dataset.mapEmg))
    );
  }

  async function showIncidentModal(id) {
    try {
      const emg = await api(`/emergencies/${id}`);
      const cls = emg.latest_classification;
      const verifiedResponders = state.responders.filter((r) => r.verification_status === "verified");
      openModal(`
        <div class="flex justify-between items-center" style="margin-bottom:14px;">
          <div>
            <span class="badge ${badgeClassForStatus(emg.status)}">${esc(emg.status)}</span>
            <span class="badge ${badgeClassForPriority(emg.priority)}">${esc(emg.priority)}</span>
            <h2 style="margin-top:8px;">${esc(emg.reference_code)} · ${esc(emg.category)}</h2>
          </div>
          <button class="btn btn-ghost btn-sm" id="m-close" type="button">Close</button>
        </div>
        <p class="muted" style="margin-bottom:14px;">${esc(emg.description || "No description provided.")}</p>
        <p class="muted-sm tabular">Reporter: ${esc(emg.creator_name || "—")} · Location: ${esc(emg.latest_location?.manual_address || "GPS")} (${emg.latest_location?.latitude?.toFixed(4) ?? "—"}, ${emg.latest_location?.longitude?.toFixed(4) ?? "—"})</p>

        ${
          cls
            ? `<div class="card-elevated" style="margin-top:16px; padding:16px;">
                <div class="flex justify-between items-center">
                  <h4>AI Rule Classification</h4>
                  <span class="badge badge-neutral">${esc(cls.model_version)} · ${Math.round(cls.confidence * 100)}% conf.</span>
                </div>
                <p class="muted-sm" style="margin-top:8px;">${esc(cls.explanation)}</p>
                ${
                  state.user.role === "admin"
                    ? `<div class="flex gap-2" style="margin-top:12px; flex-wrap:wrap;">
                        <select class="select" id="ov-prio" style="max-width:160px; min-height:38px;">
                          <option value="Critical">Critical</option>
                          <option value="High">High</option>
                          <option value="Medium">Medium</option>
                          <option value="Low">Low</option>
                        </select>
                        <input class="input" id="ov-reason" style="flex:1; min-height:38px;" placeholder="Override reason..." />
                        <button class="btn btn-warning btn-sm" id="btn-ov-cls" data-cls-id="${esc(cls.id)}" type="button">Override Priority</button>
                      </div>`
                    : ""
                }
              </div>`
            : ""
        }

        ${
          state.user.role === "admin" && emg.status !== "Resolved" && emg.status !== "Cancelled"
            ? `<div class="card-elevated" style="margin-top:14px; padding:16px;">
                <h4 style="margin-bottom:10px;">Assign / Reassign Verified Responder</h4>
                <div class="flex gap-2">
                  <select class="select" id="assign-resp-id" style="min-height:40px;">
                    ${verifiedResponders.map((r) => `<option value="${esc(r.id)}">${esc(r.full_name)} (${r.is_available ? "Online" : "Offline"})</option>`).join("")}
                  </select>
                  <button class="btn btn-primary btn-sm" id="btn-admin-assign" type="button">Assign</button>
                </div>
              </div>`
            : ""
        }

        <div class="divider"></div>
        <h4 style="margin-bottom:12px;">Status Timeline</h4>
        <div class="timeline">
          ${emg.status_history
            .map(
              (h) => `
            <div class="timeline-step ${h.new_status === "Reported" ? "alert" : ""}">
              <span class="timeline-dot"></span>
              <div style="font-weight:700;">${esc(h.new_status)}</div>
              <div class="muted-sm">${esc(h.reason || "")} · <span class="tabular">${fmtTime(h.created_at)}</span></div>
            </div>`
            )
            .join("")}
        </div>
      `);
      $("#m-close").addEventListener("click", closeModal);
      $("#btn-ov-cls")?.addEventListener("click", async (ev) => {
        try {
          await api(`/ai/classify/${ev.target.dataset.clsId}/override`, {
            method: "POST",
            body: JSON.stringify({
              priority: $("#ov-prio").value,
              reason: $("#ov-reason").value || "Admin triage review",
            }),
          });
          toast("Priority overridden and locked.", "success");
          closeModal();
          await refreshCurrentWorkspaceData();
        } catch (err) {
          toast(err.message, "error");
        }
      });
      $("#btn-admin-assign")?.addEventListener("click", async () => {
        try {
          await api(`/admin/emergencies/${emg.id}/assign`, {
            method: "POST",
            body: JSON.stringify({ responder_user_id: $("#assign-resp-id").value }),
          });
          toast("Responder assigned.", "success");
          closeModal();
          await refreshCurrentWorkspaceData();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function renderAdminResponders() {
    return `
      <div class="card" style="margin-bottom:22px;">
        <div class="card-header"><h3>Responder Verification Queue</h3><span class="badge badge-neutral">${state.responders.length} responders</span></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Name</th><th>Email</th><th>Skills</th><th>Verification</th><th>Availability</th><th>Actions</th></tr></thead>
            <tbody>
              ${state.responders
                .map(
                  (r) => `
                <tr>
                  <td style="font-weight:700;">${esc(r.full_name)}</td>
                  <td class="muted">${esc(r.email)}</td>
                  <td class="muted-sm">${esc(r.capabilities || "—")}</td>
                  <td><span class="badge ${r.verification_status === "verified" ? "badge-verified" : r.verification_status === "pending" ? "badge-pending" : "badge-red"}">${esc(r.verification_status)}</span></td>
                  <td>${r.is_available ? '<span class="badge badge-teal">Online</span>' : '<span class="badge badge-neutral">Offline</span>'}</td>
                  <td>
                    <div class="flex gap-2">
                      ${r.verification_status !== "verified" ? `<button class="btn btn-primary btn-sm" data-verify-id="${esc(r.id)}" data-v="verified" type="button">Approve</button>` : ""}
                      ${r.verification_status !== "suspended" ? `<button class="btn btn-danger btn-sm" data-verify-id="${esc(r.id)}" data-v="suspended" type="button">Suspend</button>` : ""}
                    </div>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3>All Registered Users</h3><span class="badge badge-neutral">${state.users.length} accounts</span></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Joined</th></tr></thead>
            <tbody>
              ${state.users
                .map(
                  (u) => `
                <tr>
                  <td style="font-weight:700;">${esc(u.full_name)}</td>
                  <td class="muted">${esc(u.email)}</td>
                  <td><span class="badge badge-neutral">${esc(u.role)}</span></td>
                  <td>${esc(u.account_status)}</td>
                  <td class="muted tabular">${fmtTime(u.created_at)}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>`;
  }

  function bindAdminResponderEvents() {
    document.querySelectorAll("[data-verify-id]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        try {
          await api(`/admin/responders/${btn.dataset.verifyId}/verify`, {
            method: "PATCH",
            body: JSON.stringify({ verification_status: btn.dataset.v, notes: "Admin dashboard review" }),
          });
          toast(`Responder updated to ${btn.dataset.v}.`, "success");
          await refreshCurrentWorkspaceData();
        } catch (err) {
          toast(err.message, "error");
        }
      })
    );
  }

  function renderBars(mapObj, cls = "") {
    const entries = Object.entries(mapObj || {});
    if (!entries.length) return `<p class="muted-sm">No data yet.</p>`;
    const max = Math.max(...entries.map(([, v]) => v), 1);
    return entries
      .sort((a, b) => b[1] - a[1])
      .map(
        ([k, v]) => `
        <div class="bar-row">
          <div class="bar-label-line"><span>${esc(k)}</span><strong class="tabular">${v}</strong></div>
          <div class="bar-track"><div class="bar-fill ${cls}" style="width: ${Math.round((v / max) * 100)}%"></div></div>
        </div>`
      )
      .join("");
  }

  function renderAdminAnalytics() {
    const a = state.analytics || {};
    return `
      <div class="analytics-grid">
        <div class="card"><div class="card-header"><h3>Incidents by Category</h3></div>${renderBars(a.by_category)}</div>
        <div class="card"><div class="card-header"><h3>Incidents by Priority</h3></div>${renderBars(a.by_priority, "red")}</div>
        <div class="card"><div class="card-header"><h3>Incidents by Status</h3></div>${renderBars(a.by_status, "amber")}</div>
        <div class="card">
          <div class="card-header"><h3>Notification Delivery Log</h3><span class="badge badge-amber">Honest Provider State</span></div>
          ${renderBars(a.notifications_by_status, "amber")}
          <p class="muted-sm" style="margin-top:12px;">SMS/FCM notifications show <code>skipped</code> when external provider keys are not configured in local demo mode.</p>
        </div>
      </div>`;
  }

  function renderAdminAudit() {
    return `
      <div class="card">
        <div class="card-header"><h3>System Audit Log</h3><span class="badge badge-neutral">${state.auditLogs.length} events</span></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Timestamp (UTC)</th><th>Action</th><th>Target</th><th>Metadata</th></tr></thead>
            <tbody>
              ${state.auditLogs
                .map(
                  (l) => `
                <tr>
                  <td class="tabular muted">${fmtTime(l.created_at)}</td>
                  <td><span class="badge badge-neutral">${esc(l.action)}</span></td>
                  <td class="muted-sm">${esc(l.target_type)}</td>
                  <td class="muted-sm" style="max-width:340px; word-break:break-word;">${esc(l.metadata_json || "—")}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>`;
  }

  // ==========================================================================
  // SHARED GROUNDED AI FIRST-AID VIEW
  // ==========================================================================
  function renderFirstAidView() {
    const quick = ["CPR / not breathing", "Severe bleeding", "Thermal burn", "Choking", "Road accident", "Building fire"];
    return `
      <div class="victim-grid">
        <div class="card">
          <div class="card-header">
            <div><h3>Grounded First-Aid Assistant</h3><p class="muted-sm">Retrieves strictly from approved, versioned docs in <code>/docs/first_aid</code>.</p></div>
            <a href="tel:112" class="btn-112">CALL 112</a>
          </div>
          <div class="flex gap-2" style="flex-wrap:wrap; margin-bottom:12px;">
            ${quick.map((q) => `<button class="cat-chip" data-fa-q="${esc(q)}" type="button">${esc(q)}</button>`).join("")}
          </div>
          <div class="chat-box" id="fa-chat">
            ${state.chatMessages
              .map(
                (m) => `
              <div class="chat-msg ${m.role} ${m.urgent ? "urgent" : ""}">
                <div>${esc(m.text).replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")}</div>
                ${
                  m.citations?.length
                    ? `<div class="citation-list">${m.citations
                        .map((c) => `<span class="citation-chip">${esc(c.title)} v${esc(c.version)} · ${esc(c.section)}</span>`)
                        .join("")}</div>`
                    : ""
                }
              </div>`
              )
              .join("")}
          </div>
          <form id="fa-form" class="flex gap-2">
            <input class="input" id="fa-input" placeholder="Describe the emergency (e.g., How to cool a hot water burn?)" required />
            <button class="btn btn-primary" type="submit">Ask</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3>Approved Knowledge Sources</h3><span class="badge badge-teal">${state.firstAidSources.length} Verified</span></div>
          ${state.firstAidSources
            .map(
              (s) => `
            <div style="padding:12px 0; border-bottom:1px solid var(--outline-variant);">
              <div style="font-weight:700;">${esc(s.title)}</div>
              <div class="muted-sm">v${esc(s.version)} · ${esc(s.document_ref)}</div>
            </div>`
            )
            .join("")}
        </div>
      </div>`;
  }

  function bindFirstAidEvents() {
    const ask = async (question) => {
      state.chatMessages.push({ role: "user", text: question, citations: [] });
      renderWorkspace();
      try {
        const res = await api("/ai/first-aid", {
          method: "POST",
          body: JSON.stringify({ question }),
        });
        state.chatMessages.push({
          role: "bot",
          urgent: res.urgent_call_112,
          text: `${res.answer}\n\n${res.disclaimer}`,
          citations: res.citations,
        });
      } catch (err) {
        state.chatMessages.push({
          role: "bot",
          urgent: true,
          text: `Assistant unavailable (${err.message}). Please call 112 immediately for emergencies.`,
          citations: [],
        });
      }
      renderWorkspace();
      const box = $("#fa-chat");
      if (box) box.scrollTop = box.scrollHeight;
    };

    document.querySelectorAll("[data-fa-q]").forEach((btn) =>
      btn.addEventListener("click", () => ask(btn.dataset.faQ))
    );
    $("#fa-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = $("#fa-input").value.trim();
      if (q) ask(q);
    });
  }

  // ==========================================================================
  // AUTH SCREEN WIRING
  // ==========================================================================
  $("#tab-login").addEventListener("click", () => {
    $("#tab-login").classList.add("active");
    $("#tab-register").classList.remove("active");
    $("#login-form").classList.remove("hidden");
    $("#register-form").classList.add("hidden");
  });

  $("#tab-register").addEventListener("click", () => {
    $("#tab-register").classList.add("active");
    $("#tab-login").classList.remove("active");
    $("#register-form").classList.remove("hidden");
    $("#login-form").classList.add("hidden");
  });

  $("#reg-role").addEventListener("change", (e) => {
    $("#reg-cap-wrap").classList.toggle("hidden", e.target.value !== "responder");
  });

  $("#login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("#auth-error").classList.add("hidden");
    try {
      const data = await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: $("#login-email").value.trim(),
          password: $("#login-password").value,
        }),
      });
      setSession(data);
      await enterApp();
    } catch (err) {
      $("#auth-error").textContent = err.message;
      $("#auth-error").classList.remove("hidden");
    }
  });

  $("#register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("#auth-error").classList.add("hidden");
    try {
      const data = await api("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: $("#reg-name").value.trim(),
          email: $("#reg-email").value.trim(),
          phone: $("#reg-phone").value.trim() || null,
          password: $("#reg-password").value,
          role: $("#reg-role").value,
          capabilities: $("#reg-cap").value.trim() || null,
        }),
      });
      setSession(data);
      toast("Account created!", "success");
      await enterApp();
    } catch (err) {
      $("#auth-error").textContent = err.message;
      $("#auth-error").classList.remove("hidden");
    }
  });

  document.querySelectorAll("[data-demo-email]").forEach((btn) =>
    btn.addEventListener("click", async () => {
      $("#auth-error").classList.add("hidden");
      try {
        const data = await api("/auth/login", {
          method: "POST",
          body: JSON.stringify({ email: btn.dataset.demoEmail, password: DEMO_PASS }),
        });
        setSession(data);
        toast(`Signed in as ${data.user.full_name} (${data.user.role})`, "success");
        await enterApp();
      } catch (err) {
        $("#auth-error").textContent = `Demo login failed: ${err.message}`;
        $("#auth-error").classList.remove("hidden");
      }
    })
  );

  $("#btn-logout").addEventListener("click", () => {
    exitToAuth();
    toast("Signed out securely.", "info");
  });

  // Boot check
  (async () => {
    if (state.accessToken) {
      try {
        state.user = await api("/auth/me");
        await enterApp();
      } catch {
        clearSession();
      }
    }
  })();
})();
