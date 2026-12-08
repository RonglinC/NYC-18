/* Mission Street Track 3 (Anchor Closure) — 2-View HITL Dashboard */

const state = {
  stores: [],
  weights: {
    w_footfall: 30,
    w_supply: 35,
    w_sba: 15,
    w_equity: 20,
    equity_carveout: true,
  },
  currentSubgraph: null,
  selectedNodeId: null,
};

const fmtMoney = (n) =>
  n && n > 0 ? `$${Number(n).toLocaleString("en-US")}` : "$0";

const archetypeBadge = (archetype) => {
  switch (archetype) {
    case "hidden_upstream_supplier":
      return `<span class="badge badge-keystone">Hidden Upstream (&lt;-[:Supplies]-)</span>`;
    case "direct_footfall_storefront":
      return `<span class="badge badge-hop1">Direct Footfall Hit</span>`;
    case "robust_giant_hub":
      return `<span class="badge badge-trap">Centrality Trap (Substitutable)</span>`;
    case "public_facing_leaf":
      return `<span class="badge badge-leaf">0-Edge Service Leaf (BEA Bias)</span>`;
    case "hidden_hop2_upstream":
      return `<span class="badge badge-hop2">Hop-2 Hidden Upstream</span>`;
    case "anchor_employer":
      return `<span class="badge badge-emp">Closing Anchor (1,650 Jobs)</span>`;
    default:
      return `<span class="badge badge-neutral">Corridor Node</span>`;
  }
};

function showView(viewId) {
  document.querySelectorAll(".view").forEach((el) => el.classList.remove("active"));
  document.getElementById(viewId).classList.add("active");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function getWeightsQuery() {
  const w = state.weights;
  return new URLSearchParams({
    w_footfall: String(w.w_footfall),
    w_supply: String(w.w_supply),
    w_sba: String(w.w_sba),
    w_equity: String(w.w_equity),
    equity_carveout: String(w.equity_carveout),
  }).toString();
}

function syncSliderLabels() {
  const w = state.weights;
  const sum = Math.max(1, w.w_footfall + w.w_supply + w.w_sba + w.w_equity);
  document.getElementById("valFootfall").textContent = `${Math.round((w.w_footfall / sum) * 100)}%`;
  document.getElementById("valSupply").textContent = `${Math.round((w.w_supply / sum) * 100)}%`;
  document.getElementById("valSba").textContent = `${Math.round((w.w_sba / sum) * 100)}%`;
  document.getElementById("valEquity").textContent = `${Math.round((w.w_equity / sum) * 100)}%`;
}

/* ==================== VIEW 1: STORE TABLE + HITL ==================== */
async function loadStores() {
  syncSliderLabels();
  try {
    const res = await fetch(`/api/stores?${getWeightsQuery()}`);
    const data = await res.json();
    state.stores = data.stores || [];
    document.getElementById("kpiBudget").textContent = fmtMoney(data.budget_allocated_usd);
    document.getElementById("kpiRemaining").textContent = `${fmtMoney(
      data.budget_remaining_usd
    )} remaining of ${fmtMoney(data.scenario?.relief_budget_usd || 50000)} pool`;
    renderStoreTable();
  } catch (err) {
    document.getElementById(
      "storeTableBody"
    ).innerHTML = `<tr><td colspan="4" class="loading-cell">Failed to load stores: ${err.message}</td></tr>`;
  }
}

function renderStoreTable() {
  const tbody = document.getElementById("storeTableBody");
  if (!state.stores.length) {
    tbody.innerHTML = `<tr><td colspan="4" class="loading-cell">No stores found.</td></tr>`;
    return;
  }

  tbody.innerHTML = state.stores
    .map((store) => {
      const grantBadge =
        store.recommended_grant_usd > 0
          ? `<span class="badge badge-keystone">Grant: ${fmtMoney(store.recommended_grant_usd)}</span>`
          : store.funding_status === "DO_NOT_FUND"
          ? `<span class="badge badge-trap">Do Not Fund</span>`
          : `<span class="badge badge-neutral">Waitlist</span>`;

      return `
      <tr class="store-row" data-store-id="${store.business_id}">
        <td>
          <span class="store-name-link"><span class="rank-chip">${store.rank}</span> ${store.name} →</span>
          <div class="store-address">${store.address}</div>
          <div style="margin-top:6px;">${archetypeBadge(store.node_archetype)}</div>
        </td>
        <td>
          <span class="industry-code">NAICS ${store.naics4}</span>
          <div>${store.industry_label}</div>
          <div class="score-bar-wrap">
            <div class="score-bar-label"><span>HITL Score</span><span>${store.priority_score}</span></div>
            <div class="score-bar-track"><div class="score-bar-fill" style="width:${Math.min(100, store.priority_score)}%"></div></div>
          </div>
        </td>
        <td>
          <div class="money-cell-val">Needs ${fmtMoney(store.money_needed_usd)}</div>
          <div style="margin-top:6px;">${grantBadge}</div>
        </td>
        <td>
          <div class="reason-text">${store.agent_reason}</div>
        </td>
      </tr>`;
    })
    .join("");

  document.querySelectorAll(".store-row").forEach((row) => {
    row.addEventListener("click", () => openStoreDetail(row.dataset.storeId));
  });
}

/* ==================== VIEW 2: STORE DETAIL + TRACK 3 GRAPH ==================== */
async function openStoreDetail(storeId) {
  showView("view-detail");
  document.getElementById("agentReplyBox").classList.add("hidden");
  document.getElementById("agentReplyBox").textContent = "";

  const res = await fetch(`/api/stores/${encodeURIComponent(storeId)}`);
  const subgraph = await res.json();
  if (subgraph.error) {
    alert(subgraph.error);
    showView("view-table");
    return;
  }

  state.currentSubgraph = subgraph;
  state.selectedNodeId = subgraph.seed_id;

  renderStoreHero(subgraph);
  renderCascadeGraph(subgraph);
  renderNodeInspector(subgraph.seed_id);
}

function renderStoreHero(subgraph) {
  const s = subgraph.seed_store;
  const ranked = state.stores.find((x) => x.business_id === s.business_id);
  const povertyPct = s.tract_info?.poverty_rate
    ? `${Math.round(s.tract_info.poverty_rate * 100)}%`
    : "N/A";
  const reasonText = ranked?.agent_reason || s.hidden_business_case;

  document.getElementById("storeHero").innerHTML = `
    <div class="hero-main">
      ${archetypeBadge(s.node_archetype)}
      <h2>${s.name}</h2>
      <p class="muted">${s.address} · NAICS ${s.naics4} (${s.industry_label})</p>
      <div class="hero-reason"><strong>Layer 2 ADK Assessment:</strong> ${reasonText}</div>
    </div>
    <div class="hero-stats">
      <div class="hero-stat">
        <span>Money Needed</span>
        <strong>${fmtMoney(s.money_needed_usd)}</strong>
      </div>
      <div class="hero-stat">
        <span>HITL Priority Score</span>
        <strong>${ranked ? ranked.priority_score : "—"}</strong>
      </div>
      <div class="hero-stat">
        <span>Connected Exposure</span>
        <strong>${fmtMoney(subgraph.total_downstream_money_exposed_usd)}</strong>
      </div>
      <div class="hero-stat">
        <span>Tract Poverty (ACS)</span>
        <strong>${povertyPct}</strong>
      </div>
    </div>
  `;

  document.getElementById("gqlCode").textContent = subgraph.gql_query;
}

function renderCascadeGraph(subgraph) {
  const svg = document.getElementById("cascadeSvg");
  svg.innerHTML = "";

  const nodes = subgraph.nodes;
  const edges = subgraph.edges;

  const columnsOrder = [-1, 0, 1, 2].filter((h) => nodes.some((n) => n.hop === h));
  const colCount = columnsOrder.length;
  const width = 860;
  const height = 500;
  const nodeW = 194;
  const nodeH = 74;

  const colSpacing = colCount > 1 ? (width - nodeW - 40) / (colCount - 1) : 0;
  const pos = {};

  columnsOrder.forEach((hopVal, colIdx) => {
    const colNodes = nodes.filter((n) => n.hop === hopVal);
    const x = colCount === 1 ? (width - nodeW) / 2 : 20 + colIdx * colSpacing;
    const totalH = colNodes.length * nodeH + (colNodes.length - 1) * 28;
    const startY = Math.max(44, (height - totalH) / 2);
    colNodes.forEach((n, idx) => {
      pos[n.business_id] = {
        x,
        y: startY + idx * (nodeH + 28),
        cx: x + nodeW / 2,
        cy: startY + idx * (nodeH + 28) + nodeH / 2,
      };
    });
  });

  const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
  defs.innerHTML = `
    <marker id="arrow-supply" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#94a3b8" />
    </marker>
    <marker id="arrow-footfall" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#fb7185" />
    </marker>
  `;
  svg.appendChild(defs);

  const colTitles = {
    "-1": "CLOSING ANCHOR (1,650 JOBS)",
    "0": "SELECTED STORE",
    "1": "HOP 1 · CONNECTED NODES",
    "2": "HOP 2 · HIDDEN UPSTREAM",
  };
  columnsOrder.forEach((hopVal, colIdx) => {
    const x = colCount === 1 ? width / 2 : 20 + colIdx * colSpacing + nodeW / 2;
    const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
    label.setAttribute("x", x);
    label.setAttribute("y", 22);
    label.setAttribute("text-anchor", "middle");
    label.setAttribute("fill", "#94a3b8");
    label.setAttribute("font-size", "10.5");
    label.setAttribute("font-weight", "700");
    label.textContent = colTitles[String(hopVal)] || `HOP ${hopVal}`;
    svg.appendChild(label);
  });

  // Draw edges (source -> target)
  edges.forEach((e) => {
    const p1 = pos[e.source];
    const p2 = pos[e.target];
    if (!p1 || !p2) return;

    const isFootfall = e.edge_type === "DrawsFootfall";
    const leftToRight = p1.x <= p2.x;
    const x1 = leftToRight ? p1.x + nodeW : p1.x;
    const y1 = p1.cy;
    const x2 = leftToRight ? p2.x : p2.x + nodeW;
    const y2 = p2.cy;
    const midX = (x1 + x2) / 2;

    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`);
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", isFootfall ? "#fb7185" : "#94a3b8");
    path.setAttribute("stroke-width", "2.1");
    path.setAttribute("stroke-dasharray", "6 4");
    path.setAttribute("marker-end", isFootfall ? "url(#arrow-footfall)" : "url(#arrow-supply)");
    svg.appendChild(path);

    const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
    txt.setAttribute("x", midX);
    txt.setAttribute("y", (y1 + y2) / 2 - 6);
    txt.setAttribute("text-anchor", "middle");
    txt.setAttribute("fill", isFootfall ? "#fda4af" : "#cbd5e1");
    txt.setAttribute("font-size", "9.8");
    txt.setAttribute("font-weight", "600");
    txt.textContent = isFootfall
      ? `DrawsFootfall (${e.intensity}w · ${e.metres}m)`
      : `Supplies (${Math.round(e.intensity * 1000) / 10}% · ${e.metres}m)`;
    svg.appendChild(txt);
  });

  // Draw glowing dark-studio nodes (each shows Store Name + Money Needed)
  nodes.forEach((n) => {
    const p = pos[n.business_id];
    const isSelected = n.business_id === state.selectedNodeId;

    let stroke = "#38bdf8";
    let headerBg = "rgba(56, 189, 248, 0.22)";
    let headerText = "#7dd3fc";
    let tag = "HOP 1";

    if (n.hop === 0) {
      stroke = "#3b82f6";
      headerBg = "rgba(59, 130, 246, 0.28)";
      headerText = "#93c5fd";
      tag = "SELECTED STORE";
    } else if (n.hop === 2) {
      stroke = "#f59e0b";
      headerBg = "rgba(245, 158, 11, 0.24)";
      headerText = "#fcd34d";
      tag = "HOP 2 HIDDEN";
    } else if (n.hop === -1) {
      stroke = "#f43f5e";
      headerBg = "rgba(244, 63, 94, 0.25)";
      headerText = "#fda4af";
      tag = "CLOSING ANCHOR";
    }

    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.setAttribute("class", "svg-node");
    g.addEventListener("click", () => {
      state.selectedNodeId = n.business_id;
      renderCascadeGraph(subgraph);
      renderNodeInspector(n.business_id);
    });

    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("class", "node-box");
    rect.setAttribute("x", p.x);
    rect.setAttribute("y", p.y);
    rect.setAttribute("width", nodeW);
    rect.setAttribute("height", nodeH);
    rect.setAttribute("rx", "11");
    rect.setAttribute("fill", "#1e293b");
    rect.setAttribute("stroke", isSelected ? "#ffffff" : stroke);
    rect.setAttribute("stroke-width", isSelected ? "3" : "1.8");
    g.appendChild(rect);

    const topBar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    topBar.setAttribute("x", p.x + 1);
    topBar.setAttribute("y", p.y + 1);
    topBar.setAttribute("width", nodeW - 2);
    topBar.setAttribute("height", 21);
    topBar.setAttribute("rx", "9");
    topBar.setAttribute("fill", headerBg);
    g.appendChild(topBar);

    const tagEl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    tagEl.setAttribute("x", p.x + 9);
    tagEl.setAttribute("y", p.y + 15);
    tagEl.setAttribute("fill", headerText);
    tagEl.setAttribute("font-size", "9.5");
    tagEl.setAttribute("font-weight", "800");
    tagEl.textContent = tag;
    g.appendChild(tagEl);

    const nameEl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    nameEl.setAttribute("x", p.x + 9);
    nameEl.setAttribute("y", p.y + 40);
    nameEl.setAttribute("fill", "#f8fafc");
    nameEl.setAttribute("font-size", "11.4");
    nameEl.setAttribute("font-weight", "700");
    nameEl.textContent = n.name.length > 24 ? n.name.slice(0, 22) + "…" : n.name;
    g.appendChild(nameEl);

    const moneyEl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    moneyEl.setAttribute("x", p.x + 9);
    moneyEl.setAttribute("y", p.y + 61);
    moneyEl.setAttribute("fill", n.money_needed_usd > 0 ? "#34d399" : "#fda4af");
    moneyEl.setAttribute("font-size", "12");
    moneyEl.setAttribute("font-weight", "800");
    moneyEl.textContent =
      n.money_needed_usd > 0
        ? `Needs: ${fmtMoney(n.money_needed_usd)}`
        : "1,650 Workers Leaving";
    g.appendChild(moneyEl);

    svg.appendChild(g);
  });
}

function renderNodeInspector(nodeId) {
  const subgraph = state.currentSubgraph;
  if (!subgraph) return;
  const node = subgraph.nodes.find((n) => n.business_id === nodeId);
  if (!node) return;

  const hopLabel =
    node.hop === 0
      ? "Selected Store"
      : node.hop === -1
      ? "Closing Anchor Employer"
      : `Hop ${node.hop} Connected Node`;

  const hopBadge = document.getElementById("inspHopBadge");
  hopBadge.textContent = hopLabel;
  hopBadge.className =
    "badge " +
    (node.hop === 0
      ? "badge-keystone"
      : node.hop === 2
      ? "badge-hop2"
      : node.hop === -1
      ? "badge-emp"
      : "badge-hop1");

  document.getElementById("inspName").textContent = node.name;
  document.getElementById(
    "inspMeta"
  ).textContent = `${node.industry_label} (NAICS ${node.naics4}) · ${node.address}`;
  document.getElementById("inspMoney").textContent =
    node.money_needed_usd > 0 ? fmtMoney(node.money_needed_usd) : "$0 (Employer Block)";

  const sba = node.sba_loan || {};
  document.getElementById("inspSbaBadge").textContent = `SBA: ${sba.status || "NONE"}`;
  const pov = node.tract_info?.poverty_rate
    ? `Tract Poverty: ${Math.round(node.tract_info.poverty_rate * 100)}%`
    : "";
  document.getElementById("inspTractPoverty").textContent = pov;

  document.getElementById("inspHiddenCase").textContent = node.hidden_business_case;

  const incEl = document.getElementById("inspIncoming");
  incEl.innerHTML = !node.incoming_connections.length
    ? `<p class="muted">No incoming corridor edges.</p>`
    : node.incoming_connections
        .map(
          (c) => `
          <button class="conn-pill" data-jump-id="${c.from_id}">
            <strong>${c.from_name}</strong>
            <span>${c.label} · ${c.evidence}</span>
          </button>`
        )
        .join("");

  const outEl = document.getElementById("inspOutgoing");
  outEl.innerHTML = !node.outgoing_connections.length
    ? `<p class="muted">No outgoing supply edges (leaf).</p>`
    : node.outgoing_connections
        .map(
          (c) => `
          <button class="conn-pill" data-jump-id="${c.to_id}">
            <strong>${c.to_name}</strong>
            <span>${c.label} · ${c.evidence}</span>
          </button>`
        )
        .join("");

  document.querySelectorAll(".conn-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.dataset.jumpId;
      if (subgraph.nodes.some((n) => n.business_id === targetId)) {
        state.selectedNodeId = targetId;
        renderCascadeGraph(subgraph);
        renderNodeInspector(targetId);
      }
    });
  });
}

/* ==================== ADK AGENT & GRANT MEMO CONTRACT ==================== */
async function askAdkAgent(question) {
  const replyBox = document.getElementById("agentReplyBox");
  replyBox.classList.remove("hidden");
  replyBox.textContent = "Querying Layer 2 ADK grant_advisor...";

  try {
    const res = await fetch("/api/agent/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        store_id: state.selectedNodeId || state.currentSubgraph?.seed_id,
        question,
        weights: state.weights,
      }),
    });
    const data = await res.json();
    replyBox.textContent = `[Source: ${data.mode}]\n\n${data.answer}`;
  } catch (err) {
    replyBox.textContent = `Error contacting ADK backend: ${err.message}`;
  }
}

async function openGrantMemoModal() {
  const primary = state.stores[0]?.business_id || "biz_la_palma_tortilleria";
  const runnerUp = state.stores[1]?.business_id || "biz_el_farolito_lunch";
  const res = await fetch(
    `/api/memo?primary=${encodeURIComponent(primary)}&runner_up=${encodeURIComponent(
      runnerUp
    )}&${getWeightsQuery()}`
  );
  const memo = await res.json();
  document.getElementById("memoJsonPre").textContent = JSON.stringify(memo, null, 2);
  document.getElementById("memoModal").classList.remove("hidden");
  document.getElementById("memoModal").scrollIntoView({ behavior: "smooth" });
}

/* ==================== EVENT WIRING ==================== */
const bindSlider = (id, key) => {
  const el = document.getElementById(id);
  el.addEventListener("input", () => {
    state.weights[key] = Number(el.value);
    loadStores();
  });
};
bindSlider("wFootfall", "w_footfall");
bindSlider("wSupply", "w_supply");
bindSlider("wSba", "w_sba");
bindSlider("wEquity", "w_equity");

document.getElementById("equityCarveout").addEventListener("change", (e) => {
  state.weights.equity_carveout = e.target.checked;
  loadStores();
});

document.getElementById("resetWeightsBtn").addEventListener("click", () => {
  state.weights = {
    w_footfall: 30,
    w_supply: 35,
    w_sba: 15,
    w_equity: 20,
    equity_carveout: true,
  };
  document.getElementById("wFootfall").value = 30;
  document.getElementById("wSupply").value = 35;
  document.getElementById("wSba").value = 15;
  document.getElementById("wEquity").value = 20;
  document.getElementById("equityCarveout").checked = true;
  loadStores();
});

document.getElementById("viewMemoBtn").addEventListener("click", openGrantMemoModal);
document.getElementById("closeMemoBtn").addEventListener("click", () => {
  document.getElementById("memoModal").classList.add("hidden");
});
document.getElementById("backToTableBtn").addEventListener("click", () => showView("view-table"));

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => askAdkAgent(chip.dataset.prompt));
});

document.getElementById("agentAskForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = document.getElementById("agentQuestionInput");
  const q = input.value.trim();
  if (!q) return;
  input.value = "";
  askAdkAgent(q);
});

loadStores();
