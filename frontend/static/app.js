/* Corridor Resilience Grant Advisor — 2-View Interactive Dashboard */

const state = {
  stores: [],
  currentSubgraph: null,
  selectedNodeId: null,
};

const fmtMoney = (n) =>
  n && n > 0 ? `$${Number(n).toLocaleString("en-US")}` : "$0 (Anchor / No Grant)";

const archetypeBadge = (archetype) => {
  switch (archetype) {
    case "keystone_mid_supplier":
      return `<span class="badge badge-keystone">Keystone Supplier</span>`;
    case "robust_giant_hub":
      return `<span class="badge badge-trap">Centrality Trap (Robust Hub)</span>`;
    case "public_facing_leaf":
      return `<span class="badge badge-leaf">0-Hop Service Leaf (Equity)</span>`;
    case "bridge_intermediary":
      return `<span class="badge badge-hop1">Hop-1 Bridge</span>`;
    case "hidden_hop2_exposed":
      return `<span class="badge badge-hop2">Hop-2 Hidden Exposure</span>`;
    case "employer_block":
      return `<span class="badge badge-emp">Employer Anchor</span>`;
    default:
      return `<span class="badge badge-hop1">Downstream Buyer</span>`;
  }
};

function showView(viewId) {
  document.querySelectorAll(".view").forEach((el) => el.classList.remove("active"));
  document.getElementById(viewId).classList.add("active");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

/* ==================== VIEW 1: STORE TABLE ==================== */
async function loadStores() {
  const tbody = document.getElementById("storeTableBody");
  tbody.innerHTML = `<tr><td colspan="4" class="loading-cell">Loading stores from ADK backend...</td></tr>`;
  try {
    const res = await fetch("/api/stores");
    const data = await res.json();
    state.stores = data.stores || [];
    document.getElementById("kpiApplicants").textContent = state.stores.length;
    document.getElementById("kpiBudget").textContent = fmtMoney(
      data.scenario?.relief_budget_usd || 50000
    );
    renderStoreTable();
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="4" class="loading-cell">Failed to load stores: ${err.message}</td></tr>`;
  }
}

function renderStoreTable() {
  const tbody = document.getElementById("storeTableBody");
  if (!state.stores.length) {
    tbody.innerHTML = `<tr><td colspan="4" class="loading-cell">No stores found.</td></tr>`;
    return;
  }

  tbody.innerHTML = state.stores
    .map(
      (store) => `
      <tr class="store-row" data-store-id="${store.business_id}">
        <td>
          <span class="store-name-link">${store.name} →</span>
          <div class="store-address">${store.address}</div>
          <div style="margin-top:6px;">${archetypeBadge(store.node_archetype)}</div>
        </td>
        <td>
          <span class="industry-code">NAICS ${store.naics4}</span>
          <div>${store.industry_label}</div>
        </td>
        <td>
          <div class="money-cell-val">${fmtMoney(store.money_needed_usd)}</div>
          <div class="reach-sub">
            ${store.exposed_2hop_count} businesses in 2-hop cascade
          </div>
        </td>
        <td>
          <div class="reason-text">${store.agent_reason}</div>
        </td>
      </tr>
    `
    )
    .join("");

  document.querySelectorAll(".store-row").forEach((row) => {
    row.addEventListener("click", () => {
      openStoreDetail(row.dataset.storeId);
    });
  });
}

/* ==================== VIEW 2: STORE DETAIL + GRAPH ==================== */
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
  const povertyPct = s.tract_info?.poverty_rate
    ? `${Math.round(s.tract_info.poverty_rate * 100)}%`
    : "N/A";

  document.getElementById("storeHero").innerHTML = `
    <div class="hero-main">
      ${archetypeBadge(s.node_archetype)}
      <h2>${s.name}</h2>
      <p class="muted">${s.address} · NAICS ${s.naics4} (${s.industry_label})</p>
      <div class="hero-reason"><strong>ADK Agent Case:</strong> ${s.agent_reason}</div>
    </div>
    <div class="hero-stats">
      <div class="hero-stat">
        <span>Grant Requested</span>
        <strong>${fmtMoney(s.money_needed_usd)}</strong>
      </div>
      <div class="hero-stat">
        <span>Downstream Buffer Exposed</span>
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

  // Group nodes into clean visual columns by hop: -1 (Employer/Upstream), 0 (Seed), 1 (Hop 1), 2 (Hop 2)
  const columnsOrder = [-1, 0, 1, 2].filter((h) => nodes.some((n) => n.hop === h));
  const colCount = columnsOrder.length;
  const width = 860;
  const height = 500;
  const nodeW = 192;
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

  // SVG Defs for arrowheads
  const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
  defs.innerHTML = `
    <marker id="arrow-supply" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569" />
    </marker>
    <marker id="arrow-footfall" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#be123c" />
    </marker>
  `;
  svg.appendChild(defs);

  // Column labels at top
  const colTitles = {
    "-1": "UPSTREAM / FOOTFALL ANCHOR",
    "0": "SELECTED STORE (SEED)",
    "1": "HOP 1 · DIRECT BUYERS",
    "2": "HOP 2 · HIDDEN CASCADE",
  };
  columnsOrder.forEach((hopVal, colIdx) => {
    const x = colCount === 1 ? width / 2 : 20 + colIdx * colSpacing + nodeW / 2;
    const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
    label.setAttribute("x", x);
    label.setAttribute("y", 22);
    label.setAttribute("text-anchor", "middle");
    label.setAttribute("fill", "#64748b");
    label.setAttribute("font-size", "10.5");
    label.setAttribute("font-weight", "700");
    label.textContent = colTitles[String(hopVal)] || `HOP ${hopVal}`;
    svg.appendChild(label);
  });

  // Draw directed edges first
  edges.forEach((e) => {
    const p1 = pos[e.source];
    const p2 = pos[e.target];
    if (!p1 || !p2) return;

    const isFootfall = e.edge_type === "DrawsFootfall";
    const x1 = p1.x + nodeW;
    const y1 = p1.cy;
    const x2 = p2.x;
    const y2 = p2.cy;
    const midX = (x1 + x2) / 2;

    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`);
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", isFootfall ? "#be123c" : "#64748b");
    path.setAttribute("stroke-width", "2");
    path.setAttribute("stroke-dasharray", "6 4"); // MODELED edge visual cue
    path.setAttribute("marker-end", isFootfall ? "url(#arrow-footfall)" : "url(#arrow-supply)");
    svg.appendChild(path);

    // Edge pill label
    const lx = midX;
    const ly = (y1 + y2) / 2 - 6;
    const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
    txt.setAttribute("x", lx);
    txt.setAttribute("y", ly);
    txt.setAttribute("text-anchor", "middle");
    txt.setAttribute("fill", isFootfall ? "#9f1239" : "#334155");
    txt.setAttribute("font-size", "10");
    txt.setAttribute("font-weight", "600");
    const shortLabel = isFootfall
      ? `Footfall (${e.intensity} workers)`
      : `Supplies (${Math.round(e.intensity * 1000) / 10}% · ${e.metres}m)`;
    txt.textContent = shortLabel;
    svg.appendChild(txt);
  });

  // Draw nodes with Store Name + Money Needed
  nodes.forEach((n) => {
    const p = pos[n.business_id];
    const isSelected = n.business_id === state.selectedNodeId;

    let stroke = "#0284c7";
    let fill = "#ffffff";
    let headerBg = "#e0f2fe";
    let headerText = "#0369a1";
    let tag = "HOP 1";

    if (n.hop === 0) {
      stroke = "#1d4ed8";
      headerBg = "#dbeafe";
      headerText = "#1e40af";
      tag = "SEED STORE";
    } else if (n.hop === 2) {
      stroke = "#d97706";
      headerBg = "#fef3c7";
      headerText = "#92400e";
      tag = "HOP 2 HIDDEN";
    } else if (n.hop === -1) {
      stroke = "#be123c";
      headerBg = "#ffe4e6";
      headerText = "#9f1239";
      tag = "EMPLOYER BLOCK";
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
    rect.setAttribute("rx", "10");
    rect.setAttribute("fill", fill);
    rect.setAttribute("stroke", isSelected ? "#0f172a" : stroke);
    rect.setAttribute("stroke-width", isSelected ? "3.2" : "1.8");
    g.appendChild(rect);

    const topBar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    topBar.setAttribute("x", p.x + 1);
    topBar.setAttribute("y", p.y + 1);
    topBar.setAttribute("width", nodeW - 2);
    topBar.setAttribute("height", 20);
    topBar.setAttribute("rx", "8");
    topBar.setAttribute("fill", headerBg);
    g.appendChild(topBar);

    const tagEl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    tagEl.setAttribute("x", p.x + 8);
    tagEl.setAttribute("y", p.y + 14);
    tagEl.setAttribute("fill", headerText);
    tagEl.setAttribute("font-size", "9.5");
    tagEl.setAttribute("font-weight", "800");
    tagEl.textContent = tag;
    g.appendChild(tagEl);

    const nameEl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    nameEl.setAttribute("x", p.x + 8);
    nameEl.setAttribute("y", p.y + 39);
    nameEl.setAttribute("fill", "#0f172a");
    nameEl.setAttribute("font-size", "11.5");
    nameEl.setAttribute("font-weight", "700");
    const shortName = n.name.length > 24 ? n.name.slice(0, 22) + "…" : n.name;
    nameEl.textContent = shortName;
    g.appendChild(nameEl);

    const moneyEl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    moneyEl.setAttribute("x", p.x + 8);
    moneyEl.setAttribute("y", p.y + 60);
    moneyEl.setAttribute("fill", n.money_needed_usd > 0 ? "#059669" : "#64748b");
    moneyEl.setAttribute("font-size", "12");
    moneyEl.setAttribute("font-weight", "800");
    moneyEl.textContent =
      n.money_needed_usd > 0
        ? `Needs: $${Number(n.money_needed_usd).toLocaleString("en-US")}`
        : "Anchor (1,400 jobs)";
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
      ? "Selected Seed Store"
      : node.hop === -1
      ? "Upstream Employer Block"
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
  document.getElementById("inspMoney").textContent = fmtMoney(node.money_needed_usd);

  const sba = node.sba_loan || {};
  document.getElementById("inspSbaBadge").textContent = `SBA: ${sba.status || "NONE"}`;
  const pov = node.tract_info?.poverty_rate
    ? `Tract Poverty: ${Math.round(node.tract_info.poverty_rate * 100)}%`
    : "";
  document.getElementById("inspTractPoverty").textContent = pov;

  document.getElementById("inspHiddenCase").textContent = node.hidden_business_case;

  // Incoming Connections
  const incEl = document.getElementById("inspIncoming");
  if (!node.incoming_connections.length) {
    incEl.innerHTML = `<p class="muted">No incoming corridor supply/footfall edges.</p>`;
  } else {
    incEl.innerHTML = node.incoming_connections
      .map(
        (c) => `
        <button class="conn-pill" data-jump-id="${c.from_id}">
          <strong>${c.from_name}</strong>
          <span>${c.label} · ${c.evidence}</span>
        </button>`
      )
      .join("");
  }

  // Outgoing Connections
  const outEl = document.getElementById("inspOutgoing");
  if (!node.outgoing_connections.length) {
    outEl.innerHTML = `<p class="muted">Leaf node — no downstream supply edges.</p>`;
  } else {
    outEl.innerHTML = node.outgoing_connections
      .map(
        (c) => `
        <button class="conn-pill" data-jump-id="${c.to_id}">
          <strong>${c.to_name}</strong>
          <span>${c.label} · ${c.evidence}</span>
        </button>`
      )
      .join("");
  }

  // Allow clicking any connection pill to jump to that node in the graph!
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

/* ==================== ADK AGENT INTERACTION ==================== */
async function askAdkAgent(question) {
  const replyBox = document.getElementById("agentReplyBox");
  replyBox.classList.remove("hidden");
  replyBox.textContent = "Querying ADK grant_advisor agent...";

  try {
    const res = await fetch("/api/agent/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        store_id: state.selectedNodeId || state.currentSubgraph?.seed_id,
        question,
      }),
    });
    const data = await res.json();
    replyBox.textContent = `[Source: ${data.mode}]\n\n${data.answer}`;
  } catch (err) {
    replyBox.textContent = `Error contacting ADK backend: ${err.message}`;
  }
}

/* ==================== EVENT WIRING ==================== */
document.getElementById("backToTableBtn").addEventListener("click", () => {
  showView("view-table");
});

document.getElementById("refreshReasoningBtn").addEventListener("click", async () => {
  const btn = document.getElementById("refreshReasoningBtn");
  btn.disabled = true;
  btn.textContent = "⏳ Running ADK Agent...";
  try {
    await loadStores();
  } finally {
    btn.disabled = false;
    btn.textContent = "✨ Refresh ADK Agent Reasoning";
  }
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    askAdkAgent(chip.dataset.prompt);
  });
});

document.getElementById("agentAskForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = document.getElementById("agentQuestionInput");
  const q = input.value.trim();
  if (!q) return;
  input.value = "";
  askAdkAgent(q);
});

// Initial load
loadStores();
