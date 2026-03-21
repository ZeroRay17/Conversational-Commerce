// ─── State ───────────────────────────────────────────────────────
let controller = null;
let gptEnabled = false;

// ─── GPT Toggle ─────────────────────────────────────────────────
document.getElementById("gptToggle").addEventListener("change", function () {
  gptEnabled = this.checked;
  document.getElementById("gptLabel").textContent = gptEnabled ? "ON" : "OFF";
  document.getElementById("gptLabel").className =
    "form-check-label fw-semibold ms-1 " + (gptEnabled ? "text-success" : "");
  document.getElementById("formMode").classList.toggle("d-none", gptEnabled);
  document.getElementById("chatMode").classList.toggle("d-none", !gptEnabled);
  document.getElementById("formatToggleRow").classList.toggle("d-none", !gptEnabled);
  document.getElementById("gptResponse").classList.add("d-none");
});

document.getElementById("formatToggle").addEventListener("change", function () {
  document.getElementById("formatLabel").textContent = this.checked ? "ON" : "OFF";
});

// ─── Helpers ─────────────────────────────────────────────────────
function showLoading(on) {
  document.getElementById("loading").classList.toggle("d-none", !on);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function renderTimings(timings, el) {
  if (!timings) { el.innerHTML = ""; return; }
  const order = ["gpt_extract_ms", "typesense_cold_start_ms", "typesense_search_ms",
    "gpt_format_ms", "profile_build_ms", "typesense_search_ms",
    "fallback_no_price_ms", "fallback_wildcard_ms", "total_ms", "client_roundtrip_ms"];

  const entries = Object.entries(timings).sort((a, b) => {
    const ai = order.indexOf(a[0]);
    const bi = order.indexOf(b[0]);
    return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi);
  });

  const rows = entries
    .map(([k, v]) => {
      let cls = "";
      if (k === "total_ms") cls = "fw-bold text-success";
      else if (k.startsWith("gpt_")) cls = "text-primary";
      return `<div class="d-flex justify-content-between ${cls}">
        <span class="small">${k}</span>
        <span class="small">${v} ms</span>
      </div>`;
    })
    .join("");
  el.innerHTML = rows;
}

function productCard(p, size = "col-md-3") {
  const price = p.effective_price != null ? `$${Number(p.effective_price).toFixed(2)}` : "";
  const stars = p.stars ? `${p.stars} ★` : "";
  const img = p.imgUrl || "https://via.placeholder.com/200x200?text=No+Image";
  return `
    <div class="${size}">
      <div class="card h-100 product-card shadow-sm" onclick="openProduct('${p.id}')" role="button">
        <img src="${img}" class="card-img-top p-2" style="height:160px;object-fit:contain" loading="lazy"
             onerror="this.src='https://via.placeholder.com/200x200?text=No+Image'">
        <div class="card-body p-2">
          <p class="card-text small mb-1 text-truncate-2">${escapeHtml(p.title || "Sem titulo")}</p>
          <div class="d-flex justify-content-between align-items-center">
            <span class="badge bg-success">${price}</span>
            <span class="badge bg-warning text-dark">${stars}</span>
          </div>
          <span class="badge bg-light text-dark mt-1 small">${escapeHtml(p.category_name || "")}</span>
        </div>
      </div>
    </div>`;
}

function renderProducts(products, gridId) {
  const grid = document.getElementById(gridId);
  if (!products || products.length === 0) {
    grid.innerHTML = '<p class="text-muted">Nenhum produto encontrado.</p>';
    return;
  }
  const isSmall = gridId === "similarGrid";
  const size = isSmall ? "col-6 col-md-4" : "col-6 col-md-3";
  grid.innerHTML = products.map(item => {
    const p = item.product || item;
    return productCard(p, size);
  }).join("");
}

// ─── Cold-Start Recommendation ──────────────────────────────────
async function getColdStart() {
  const age = parseInt(document.getElementById("age").value) || 25;
  const sex = document.getElementById("sex").value;
  const region = document.getElementById("region").value;

  showLoading(true);
  document.getElementById("gptResponse").classList.add("d-none");
  document.getElementById("sectionTitle").textContent = "Recomendacoes personalizadas";

  try {
    const t0 = performance.now();
    const res = await fetch("/api/recommend/cold-start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ age, sex, region, k: 12 }),
    });
    const data = await res.json();
    const clientTime = (performance.now() - t0).toFixed(2);

    if (data.error) {
      document.getElementById("productGrid").innerHTML = `<p class="text-danger">${data.error}</p>`;
      return;
    }

    renderProducts(data.products, "productGrid");

    const timings = { ...data.timings, client_roundtrip_ms: parseFloat(clientTime) };
    renderTimings(timings, document.getElementById("timingPanel"));

    const prof = data.profile;
    document.getElementById("profilePanel").innerHTML = `
      <div class="small">
        <strong>Categorias:</strong> ${prof.top_categories.slice(0, 5).join(", ")}<br>
        <strong>Faixa de preco:</strong> $${prof.price_range[0]} - $${prof.price_range[1]}
      </div>`;

    document.getElementById("sectionTitle").textContent =
      `Recomendacoes para ${sex === "M" ? "Homem" : "Mulher"}, ${age} anos, ${region} (${data.found} encontrados)`;
  } catch (e) {
    document.getElementById("productGrid").innerHTML = `<p class="text-danger">Erro: ${e.message}</p>`;
  } finally {
    showLoading(false);
  }
}

// ─── Chat (GPT Mode) ───────────────────────────────────────────
async function sendChat() {
  const input = document.getElementById("chatInput");
  const msg = input.value.trim();
  if (!msg) return;
  input.value = "";

  const chatBox = document.getElementById("chatMessages");

  // Add user message
  chatBox.innerHTML += `
    <div class="chat-user mb-2">
      <div class="chat-bubble user-bubble">${escapeHtml(msg)}</div>
    </div>`;
  chatBox.scrollTop = chatBox.scrollHeight;

  // Add typing indicator
  chatBox.innerHTML += `
    <div class="chat-bot mb-2" id="typing">
      <div class="chat-bubble bot-bubble">
        <div class="spinner-border spinner-border-sm text-secondary"></div> Pensando...
      </div>
    </div>`;
  chatBox.scrollTop = chatBox.scrollHeight;

  showLoading(true);
  document.getElementById("sectionTitle").textContent = "Vlad Expert esta analisando...";

  try {
    const t0 = performance.now();
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: msg, format: document.getElementById("formatToggle").checked }),
    });
    const data = await res.json();
    const clientTime = (performance.now() - t0).toFixed(2);

    // Remove typing indicator
    const typing = document.getElementById("typing");
    if (typing) typing.remove();

    if (data.error) {
      chatBox.innerHTML += `
        <div class="chat-bot mb-2">
          <div class="chat-bubble bot-bubble text-danger">${escapeHtml(data.error)}</div>
        </div>`;
      return;
    }

    // Add bot response
    const replyHtml = marked.parse(data.reply || "");
    chatBox.innerHTML += `
      <div class="chat-bot mb-2">
        <div class="chat-bubble bot-bubble">${replyHtml}</div>
      </div>`;
    chatBox.scrollTop = chatBox.scrollHeight;

    // Show GPT response above product grid
    document.getElementById("gptResponse").classList.remove("d-none");
    document.getElementById("gptResponseContent").innerHTML = replyHtml;

    // Render products
    if (data.products && data.products.length > 0) {
      renderProducts(data.products, "productGrid");
      document.getElementById("sectionTitle").textContent =
        `Recomendacoes GPT (${data.products.length} produtos)`;
    }

    // Render timings (highlight GPT times in blue)
    const timings = { ...data.timings, client_roundtrip_ms: parseFloat(clientTime) };
    renderTimings(timings, document.getElementById("timingPanel"));

    // Show extracted profile
    if (data.profile_extracted) {
      const p = data.profile_extracted;
      document.getElementById("profilePanel").innerHTML = `
        <div class="small">
          <strong>GPT extraiu:</strong><br>
          Idade: ${p.age || "?"}, Sexo: ${p.sex || "?"}, UF: ${p.region || "?"}<br>
          Query: "${p.query || "-"}"<br>
          Preco max: ${p.price_max || "sem limite"}
        </div>`;
    }
  } catch (e) {
    const typing = document.getElementById("typing");
    if (typing) typing.remove();
    chatBox.innerHTML += `
      <div class="chat-bot mb-2">
        <div class="chat-bubble bot-bubble text-danger">Erro: ${escapeHtml(e.message)}</div>
      </div>`;
  } finally {
    showLoading(false);
    chatBox.scrollTop = chatBox.scrollHeight;
  }
}

// ─── Product Click → Similar Items ──────────────────────────────
async function openProduct(id) {
  const modal = new bootstrap.Modal(document.getElementById("productModal"));
  document.getElementById("modalTitle").textContent = "Carregando...";
  document.getElementById("similarGrid").innerHTML = '<div class="spinner-border spinner-border-sm"></div>';
  document.getElementById("similarTimings").innerHTML = "";
  modal.show();

  try {
    const t0 = performance.now();
    const [prodRes, simRes] = await Promise.all([
      fetch(`/api/product/${id}`),
      fetch(`/api/recommend/similar/${id}?k=8`),
    ]);
    const prodData = await prodRes.json();
    const simData = await simRes.json();
    const clientTime = (performance.now() - t0).toFixed(2);

    const p = prodData.product;
    document.getElementById("modalTitle").textContent = p.title || "Produto";
    document.getElementById("modalImg").src = p.imgUrl || "";
    document.getElementById("modalPrice").textContent =
      p.effective_price != null ? `$${Number(p.effective_price).toFixed(2)}` : "";
    document.getElementById("modalStars").textContent = p.stars ? `${p.stars} ★` : "";
    document.getElementById("modalLink").href = p.productURL || "#";

    renderProducts(simData.products, "similarGrid");

    const timings = {
      ...simData.timings,
      product_fetch_ms: prodData.timings?.fetch_ms,
      client_roundtrip_ms: parseFloat(clientTime),
    };
    const timingHtml = Object.entries(timings)
      .filter(([, v]) => v != null)
      .map(([k, v]) => `<span class="badge ${k === 'total_ms' ? 'bg-success' : 'bg-light text-dark'} me-1">${k}: ${v}ms</span>`)
      .join("");
    document.getElementById("similarTimings").innerHTML = timingHtml;
  } catch (e) {
    document.getElementById("similarGrid").innerHTML = `<p class="text-danger">${e.message}</p>`;
  }
}

// ─── Search ─────────────────────────────────────────────────────
async function searchProducts() {
  const q = document.getElementById("searchBox").value.trim();
  if (!q) return;

  if (controller) controller.abort();
  controller = new AbortController();

  showLoading(true);
  document.getElementById("gptResponse").classList.add("d-none");
  document.getElementById("sectionTitle").textContent = `Buscando "${q}"...`;

  try {
    const t0 = performance.now();
    const res = await fetch(`/api/products?q=${encodeURIComponent(q)}&per_page=24`, {
      signal: controller.signal,
    });
    const data = await res.json();
    const clientTime = (performance.now() - t0).toFixed(2);

    renderProducts(data.products, "productGrid");
    document.getElementById("sectionTitle").textContent =
      `Resultados para "${q}" (${data.found} encontrados)`;

    renderTimings(
      { ...data.timings, client_roundtrip_ms: parseFloat(clientTime) },
      document.getElementById("timingPanel")
    );
  } catch (e) {
    if (e.name !== "AbortError") {
      document.getElementById("productGrid").innerHTML = `<p class="text-danger">${e.message}</p>`;
    }
  } finally {
    showLoading(false);
  }
}

// Search on Enter
document.getElementById("searchBox").addEventListener("keydown", (e) => {
  if (e.key === "Enter") searchProducts();
});

// ─── Init: Load popular products ────────────────────────────────
(async function init() {
  try {
    const hRes = await fetch("/api/health");
    const h = await hRes.json();
    document.getElementById("docCount").textContent = `${h.num_documents} produtos`;
  } catch (_) {}

  try {
    const res = await fetch("/api/products?per_page=24");
    const data = await res.json();
    renderProducts(data.products, "productGrid");
  } catch (_) {}
})();
