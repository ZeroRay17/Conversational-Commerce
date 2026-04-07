// ─── State ───────────────────────────────────────────────────────
let controller = null;
let chatOpen = false;
let allProducts = [];
let currentCategory = null;    // null = todos
let categoryPage = 1;
let categoryTotal = 0;
let loadingMore = false;
let chatHistory = [];          // histórico conversacional {role, content}

// ─── Chat Toggle ─────────────────────────────────────────────────
function toggleChat() {
  chatOpen = !chatOpen;
  document.getElementById("chatPanel").classList.toggle("open", chatOpen);
  document.querySelector(".pia-float-btn").classList.toggle("open", chatOpen);
  if (chatOpen) {
    setTimeout(() => document.getElementById("chatInput").focus(), 100);
  }
}

// ─── Pill Filters ────────────────────────────────────────────────
function togglePill(btn) {
  btn.classList.toggle("active");
}

function resetFilters() {
  document.querySelectorAll(".pia-pill").forEach(p => p.classList.remove("active"));
  document.getElementById("pillAll").classList.add("active");
  loadAllProducts();
}

// ─── Helpers ─────────────────────────────────────────────────────
function showLoading(on) {
  document.getElementById("loading").classList.toggle("d-none", !on);
  document.getElementById("productGrid").classList.toggle("d-none", on);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function formatPrice(val) {
  if (val == null) return "";
  return `R$ ${Number(val).toFixed(2).replace(".", ",")}`;
}

// ─── Product Card ─────────────────────────────────────────────────
function productCard(p, small = false) {
  const price = formatPrice(p.effective_price);
  const stars = p.stars ? `${p.stars} ★` : "";
  const img = p.imgUrl || "https://via.placeholder.com/200x200?text=🎁";
  const brand = escapeHtml(p.category_name || "Produto");
  const title = escapeHtml(p.title || "Sem título");

  return `
    <div class="pia-card${small ? " pia-card-small" : ""}" onclick="openProduct('${p.id}')" role="button" tabindex="0"
         onkeydown="if(event.key==='Enter')openProduct('${p.id}')">
      <div class="pia-card-img-wrap">
        <img src="${img}" class="pia-card-img" loading="lazy"
             onerror="this.src='https://via.placeholder.com/200x200?text=🎁'">
      </div>
      <div class="pia-card-body">
        <div class="pia-card-brand">${brand}</div>
        <div class="pia-card-title">${title}</div>
        <div class="pia-card-price-row">
          <span class="pia-card-price">${price}</span>
        </div>
        <div class="pia-card-pix">no pix ou cartão à vista</div>
        ${stars ? `<div class="pia-card-stars">${stars}</div>` : ""}
        <div class="pia-card-delivery">🚚 Entrega até amanhã</div>
      </div>
    </div>`;
}

function renderProducts(products, gridId) {
  const grid = document.getElementById(gridId);
  if (!products || products.length === 0) {
    grid.innerHTML = `
      <div class="pia-empty">
        <div class="pia-empty-icon">🎁</div>
        <p>Nenhum produto encontrado.</p>
      </div>`;
    return;
  }
  const isSmall = gridId === "similarGrid";
  grid.innerHTML = products.map(item => {
    const p = item.product || item;
    return productCard(p, isSmall);
  }).join("");
}

function appendProducts(products, gridId) {
  const grid = document.getElementById(gridId);
  const isSmall = gridId === "similarGrid";
  const html = products.map(item => {
    const p = item.product || item;
    return productCard(p, isSmall);
  }).join("");
  grid.insertAdjacentHTML("beforeend", html);
}

// ─── Brand Chips from API ────────────────────────────────────────
async function buildBrandChips() {
  try {
    const res = await fetch("/api/categories?top=15");
    const cats = await res.json();

    const row = document.getElementById("brandsRow");
    row.innerHTML = "";

    // "Todos" chip
    const allChip = document.createElement("div");
    allChip.className = "pia-brand-chip" + (currentCategory === null ? " active" : "");
    allChip.onclick = () => {
      currentCategory = null;
      setActiveChip(allChip);
      loadAllProducts();
    };
    allChip.innerHTML = `<span>✨</span><small>Todos</small>`;
    row.appendChild(allChip);

    const icons = ["👟","🍷","🏃","👜","🎁","👕","👗","👚","🍳","👔","👖","🧥","🧸","🏠","🔧","📱","🧴","🛏️","🎮","🏆"];
    cats.forEach((c, i) => {
      const chip = document.createElement("div");
      chip.className = "pia-brand-chip" + (currentCategory === c.name ? " active" : "");
      chip.onclick = () => filterByCategory(c.name, chip);
      const label = c.name.length > 12 ? c.name.slice(0, 11) + "…" : c.name;
      chip.innerHTML = `<span>${icons[i % icons.length]}</span><small>${label}</small>`;
      chip.title = `${c.name} (${c.count.toLocaleString()} produtos)`;
      row.appendChild(chip);
    });
  } catch (_) {}
}

function setActiveChip(chip) {
  document.querySelectorAll(".pia-brand-chip").forEach(c => c.classList.remove("active"));
  chip.classList.add("active");
}

// ─── Filter by Category (calls API) ─────────────────────────────
async function filterByCategory(cat, chip) {
  setActiveChip(chip);
  currentCategory = cat;
  categoryPage = 1;

  showLoading(true);
  document.getElementById("gptResponse").classList.add("d-none");
  document.getElementById("sectionTitle").textContent = `Carregando ${cat}...`;

  try {
    const res = await fetch(`/api/products/category/${encodeURIComponent(cat)}?page=1&per_page=60`);
    const data = await res.json();

    allProducts = data.products;
    categoryTotal = data.found;
    renderProducts(allProducts, "productGrid");

    document.getElementById("sectionTitle").textContent =
      `${cat} — ${data.found.toLocaleString()} produtos`;

    // Show "load more" if there are more pages
    updateLoadMore();
  } catch (e) {
    document.getElementById("productGrid").innerHTML =
      `<div class="pia-empty"><div class="pia-empty-icon">😕</div><p>Erro: ${e.message}</p></div>`;
  } finally {
    showLoading(false);
  }
}

// ─── Load More (infinite scroll / button) ────────────────────────
function updateLoadMore() {
  let btn = document.getElementById("loadMoreBtn");
  const hasMore = allProducts.length < categoryTotal;

  if (hasMore) {
    if (!btn) {
      btn = document.createElement("button");
      btn.id = "loadMoreBtn";
      btn.className = "pia-btn-load-more";
      btn.textContent = "Carregar mais produtos";
      btn.onclick = loadMore;
      document.getElementById("productGrid").insertAdjacentElement("afterend", btn);
    }
    btn.style.display = "";
    btn.textContent = `Carregar mais produtos (${allProducts.length} de ${categoryTotal.toLocaleString()})`;
  } else if (btn) {
    btn.style.display = "none";
  }
}

async function loadMore() {
  if (loadingMore || !currentCategory) return;
  loadingMore = true;

  const btn = document.getElementById("loadMoreBtn");
  if (btn) btn.textContent = "Carregando...";

  categoryPage++;
  try {
    const res = await fetch(
      `/api/products/category/${encodeURIComponent(currentCategory)}?page=${categoryPage}&per_page=60`
    );
    const data = await res.json();

    if (data.products.length > 0) {
      allProducts = allProducts.concat(data.products);
      appendProducts(data.products, "productGrid");
    }
    updateLoadMore();
  } catch (_) {}
  loadingMore = false;
}

// ─── Load All Products (no category filter) ──────────────────────
async function loadAllProducts() {
  currentCategory = null;
  categoryPage = 1;
  categoryTotal = 0;

  // Hide load-more button
  const btn = document.getElementById("loadMoreBtn");
  if (btn) btn.style.display = "none";

  showLoading(true);
  document.getElementById("gptResponse").classList.add("d-none");
  document.getElementById("sectionTitle").textContent = "Produtos populares";

  try {
    const res = await fetch("/api/products?per_page=60");
    const data = await res.json();

    allProducts = data.products;
    renderProducts(allProducts, "productGrid");

    document.getElementById("sectionTitle").textContent =
      `Produtos populares — ${data.found.toLocaleString()} produtos`;
  } catch (_) {}
  showLoading(false);
}

// ─── Cold-Start Recommendation ───────────────────────────────────
async function getColdStart() {
  const age = parseInt(document.getElementById("age").value) || 25;
  const sex = document.getElementById("sex").value;
  const region = document.getElementById("region").value;

  currentCategory = null;
  const btn = document.getElementById("loadMoreBtn");
  if (btn) btn.style.display = "none";

  showLoading(true);
  document.getElementById("gptResponse").classList.add("d-none");
  document.getElementById("sectionTitle").textContent = "Buscando recomendações...";

  try {
    const res = await fetch("/api/recommend/cold-start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ age, sex, region, k: 20 }),
    });
    const data = await res.json();

    if (data.error) {
      document.getElementById("productGrid").innerHTML =
        `<div class="pia-empty"><div class="pia-empty-icon">😕</div><p>${data.error}</p></div>`;
      return;
    }

    allProducts = data.products;
    renderProducts(allProducts, "productGrid");

    document.getElementById("sectionTitle").textContent =
      `Recomendações para ${sex === "M" ? "Homem" : "Mulher"}, ${age} anos, ${region} — ${data.found} produtos`;
  } catch (e) {
    document.getElementById("productGrid").innerHTML =
      `<div class="pia-empty"><div class="pia-empty-icon">😕</div><p>Erro: ${e.message}</p></div>`;
  } finally {
    showLoading(false);
  }
}

// ─── Chat (GPT Expert) ────────────────────────────────────────────
async function sendChat() {
  const input = document.getElementById("chatInput");
  const msg = input.value.trim();
  if (!msg) return;
  input.value = "";

  const chatBox = document.getElementById("chatMessages");

  const userEl = document.createElement("div");
  userEl.className = "pia-msg pia-msg-user";
  userEl.innerHTML = `<div class="pia-msg-bubble">${escapeHtml(msg)}</div>`;
  chatBox.appendChild(userEl);

  const typingEl = document.createElement("div");
  typingEl.className = "pia-msg pia-msg-bot";
  typingEl.id = "typing";
  typingEl.innerHTML = `<div class="pia-msg-bubble">
    <div class="spinner-border spinner-border-sm" style="color:var(--orange)"></div>
    <span style="margin-left:6px;color:#999">Pensando...</span>
  </div>`;
  chatBox.appendChild(typingEl);
  chatBox.scrollTop = chatBox.scrollHeight;

  showLoading(true);
  document.getElementById("sectionTitle").textContent = "Vlad Expert está analisando...";

  try {
    const useFormat = document.getElementById("formatToggle").checked;
    chatHistory.push({ role: "user", content: msg });
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: msg,
        format: useFormat,
        history: chatHistory.slice(-6),   // últimas 3 trocas
      }),
    });
    const data = await res.json();

    document.getElementById("typing")?.remove();

    if (data.error) {
      const errEl = document.createElement("div");
      errEl.className = "pia-msg pia-msg-bot";
      errEl.innerHTML = `<div class="pia-msg-bubble" style="color:#c00">${escapeHtml(data.error)}</div>`;
      chatBox.appendChild(errEl);
      return;
    }

    const replyHtml = marked.parse(data.reply || "");
    const botEl = document.createElement("div");
    botEl.className = "pia-msg pia-msg-bot";
    botEl.innerHTML = `<div class="pia-msg-bubble">${replyHtml}</div>`;
    chatBox.appendChild(botEl);
    if (data.reply) chatHistory.push({ role: "assistant", content: data.reply });
    chatBox.scrollTop = chatBox.scrollHeight;

    document.getElementById("gptResponse").classList.remove("d-none");
    document.getElementById("gptResponseContent").innerHTML = replyHtml;

    if (data.products && data.products.length > 0) {
      allProducts = data.products;
      renderProducts(allProducts, "productGrid");
      document.getElementById("sectionTitle").textContent =
        `Recomendações — ${data.products.length} produtos`;
    }
  } catch (e) {
    document.getElementById("typing")?.remove();
    const errEl = document.createElement("div");
    errEl.className = "pia-msg pia-msg-bot";
    errEl.innerHTML = `<div class="pia-msg-bubble" style="color:#c00">Erro: ${escapeHtml(e.message)}</div>`;
    chatBox.appendChild(errEl);
  } finally {
    showLoading(false);
    chatBox.scrollTop = chatBox.scrollHeight;
  }
}

// ─── Product Click → Similar Items ───────────────────────────────
async function openProduct(id) {
  const modal = new bootstrap.Modal(document.getElementById("productModal"));
  document.getElementById("modalTitle").textContent = "Carregando...";
  document.getElementById("similarGrid").innerHTML =
    `<div style="grid-column:1/-1;text-align:center;padding:24px">
      <div class="spinner-border" style="color:var(--orange)"></div>
    </div>`;
  modal.show();

  try {
    const [prodRes, simRes] = await Promise.all([
      fetch(`/api/product/${id}`),
      fetch(`/api/recommend/similar/${id}?k=8`),
    ]);
    const prodData = await prodRes.json();
    const simData = await simRes.json();

    const p = prodData.product;
    document.getElementById("modalTitle").textContent = p.title || "Produto";
    document.getElementById("modalImg").src = p.imgUrl || "";
    document.getElementById("modalPrice").textContent = formatPrice(p.effective_price);
    document.getElementById("modalStars").textContent = p.stars ? `${p.stars} ★` : "";
    document.getElementById("modalLink").href = p.productURL || "#";

    renderProducts(simData.products, "similarGrid");
  } catch (e) {
    document.getElementById("similarGrid").innerHTML =
      `<div class="pia-empty"><p>Erro: ${escapeHtml(e.message)}</p></div>`;
  }
}

// ─── Search ──────────────────────────────────────────────────────
async function searchProducts() {
  const q = document.getElementById("searchBox").value.trim();

  currentCategory = null;
  const loadBtn = document.getElementById("loadMoreBtn");
  if (loadBtn) loadBtn.style.display = "none";

  if (controller) controller.abort();
  controller = new AbortController();

  showLoading(true);
  document.getElementById("gptResponse").classList.add("d-none");
  document.getElementById("sectionTitle").textContent = q ? `Buscando "${q}"...` : "Produtos populares";

  try {
    const url = q ? `/api/products?q=${encodeURIComponent(q)}&per_page=60` : `/api/products?per_page=60`;
    const res = await fetch(url, { signal: controller.signal });
    const data = await res.json();

    allProducts = data.products;
    renderProducts(allProducts, "productGrid");

    document.getElementById("sectionTitle").textContent = q
      ? `Resultados para "${q}" — ${data.found.toLocaleString()} produtos`
      : `Produtos populares — ${data.found.toLocaleString()} produtos`;
  } catch (e) {
    if (e.name !== "AbortError") {
      document.getElementById("productGrid").innerHTML =
        `<div class="pia-empty"><div class="pia-empty-icon">😕</div><p>Erro: ${e.message}</p></div>`;
    }
  } finally {
    showLoading(false);
  }
}

// ─── Gift Wizard ─────────────────────────────────────────────────
let giftAiEnabled = false;

// AI Toggle handler
document.getElementById("giftAiToggle").addEventListener("change", function () {
  giftAiEnabled = this.checked;
  const card = document.getElementById("aiToggleCard");
  const icon = document.getElementById("aiToggleIcon");
  const title = document.getElementById("aiToggleTitle");
  const desc = document.getElementById("aiToggleDesc");
  const label = document.getElementById("giftAiLabel");

  if (giftAiEnabled) {
    card.classList.add("ai-on");
    icon.textContent = "🧠";
    title.textContent = "Modo IA (OpenAI)";
    desc.textContent = "GPT analisa os habitos e extrai categorias com mais precisao";
    label.textContent = "ON";
    label.style.color = "#7c4dff";
  } else {
    card.classList.remove("ai-on");
    icon.textContent = "🔤";
    title.textContent = "Modo Keywords";
    desc.textContent = "Mapeamento por palavras-chave (rapido, sem custo)";
    label.textContent = "OFF";
    label.style.color = "#999";
  }
});

function openGiftWizard() {
  resetGiftWizard();
  new bootstrap.Modal(document.getElementById("giftModal")).show();
  setTimeout(() => document.getElementById("giftFriendName").focus(), 200);
}

function resetGiftWizard() {
  document.getElementById("giftStep1").classList.remove("d-none");
  document.getElementById("giftStep2").classList.add("d-none");
  document.getElementById("giftMetrics").classList.add("d-none");
  document.getElementById("giftBtnText").textContent = "✨ Encontrar Presentes";
  document.getElementById("giftBtnSpinner").classList.add("d-none");
  const btn = document.querySelector(".pia-btn-gift-find");
  if (btn) btn.disabled = false;
}

async function findGifts() {
  const habits = [
    document.getElementById("habit1").value.trim(),
    document.getElementById("habit2").value.trim(),
    document.getElementById("habit3").value.trim(),
  ].filter(Boolean);

  if (habits.length === 0) {
    document.getElementById("habit1").focus();
    document.getElementById("habit1").style.borderColor = "#e91e8c";
    setTimeout(() => document.getElementById("habit1").style.borderColor = "", 1500);
    return;
  }

  const friendName = document.getElementById("giftFriendName").value.trim();
  const budgetVal  = parseFloat(document.getElementById("giftBudget").value);
  const budget     = isNaN(budgetVal) ? null : budgetVal;
  const useAi      = giftAiEnabled;

  // Loading state
  const btnText = document.getElementById("giftBtnText");
  btnText.textContent = useAi ? "IA analisando habitos..." : "Buscando...";
  document.getElementById("giftBtnSpinner").classList.remove("d-none");
  document.querySelector(".pia-btn-gift-find").disabled = true;

  try {
    const t0 = performance.now();
    const res = await fetch("/api/recommend/gift", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ habits, friend_name: friendName, budget, use_ai: useAi }),
    });
    const data = await res.json();
    const clientMs = (performance.now() - t0).toFixed(1);

    if (data.error) {
      alert("Erro: " + data.error);
      resetGiftWizard();
      return;
    }

    data._clientMs = clientMs;
    data._useAi = useAi;
    renderGiftResults(data);
  } catch (e) {
    alert("Erro ao buscar presentes: " + e.message);
    resetGiftWizard();
  }
}

function renderGiftResults(data) {
  // Title
  const name = data.friend_name ? `para ${data.friend_name}` : "para seu amigo";
  document.getElementById("giftResultTitle").textContent =
    `🎁 ${data.found} presente${data.found !== 1 ? "s" : ""} encontrado${data.found !== 1 ? "s" : ""} ${name}`;
  document.getElementById("giftResultSub").textContent =
    `Baseado em: ${data.habits.join(" · ")}`;

  // Metrics banner
  const metricsEl = document.getElementById("giftMetrics");
  const isAi = data.extraction_method === "ai";
  const methodBadge = isAi
    ? `<span class="pia-metric-badge method-ai">🧠 IA (OpenAI)</span>`
    : `<span class="pia-metric-badge method-kw">🔤 Keywords</span>`;

  const timings = data.timings || {};
  let timingBadges = "";
  if (timings.extract_ms != null) {
    timingBadges += `<span class="pia-metric-badge timing">Extracao: ${timings.extract_ms}ms</span>`;
  }
  if (timings.ai_extract_ms != null) {
    timingBadges += `<span class="pia-metric-badge timing">IA: ${timings.ai_extract_ms}ms</span>`;
  }
  if (timings.search_ms != null) {
    timingBadges += `<span class="pia-metric-badge timing">Busca: ${timings.search_ms}ms</span>`;
  }
  if (timings.total_ms != null) {
    timingBadges += `<span class="pia-metric-badge timing">Total: ${timings.total_ms}ms</span>`;
  }
  if (data._clientMs) {
    timingBadges += `<span class="pia-metric-badge timing">Roundtrip: ${data._clientMs}ms</span>`;
  }

  const catCount = Object.values(data.keywords_extracted || {}).reduce((sum, arr) => sum + (arr ? arr.length : 0), 0);
  const countBadge = `<span class="pia-metric-badge count">${catCount} categorias extraidas</span>`;

  metricsEl.innerHTML = methodBadge + countBadge + timingBadges;
  metricsEl.classList.remove("d-none");

  // Inspiration tags
  const tagsEl = document.getElementById("giftInspirations");
  tagsEl.innerHTML = "";
  Object.entries(data.keywords_extracted || {}).forEach(([habit, terms]) => {
    if (!terms || terms.length === 0) return;
    const tag = document.createElement("div");
    tag.className = "pia-inspiration-tag";
    tag.innerHTML = `🔍 <span class="tag-habit">${escapeHtml(habit)}</span> → ${escapeHtml(terms.slice(0, 3).join(", "))}`;
    tagsEl.appendChild(tag);
  });

  // Product cards
  const grid = document.getElementById("giftGrid");
  grid.innerHTML = "";

  if (!data.products || data.products.length === 0) {
    grid.innerHTML = `<div class="pia-empty" style="grid-column:1/-1">
      <div class="pia-empty-icon">🎁</div>
      <p>Nenhum produto encontrado para esses habitos.<br>
         <small>Tente descrever com outras palavras.</small></p>
    </div>`;
  } else {
    data.products.forEach(item => {
      const p = item.product;
      const price = p.effective_price ? `R$ ${Number(p.effective_price).toFixed(2).replace(".", ",")}` : "";
      const img = p.imgUrl || "https://via.placeholder.com/200x200?text=🎁";
      const card = document.createElement("div");
      card.className = "pia-gift-card";
      card.onclick = () => openProduct(p.id);
      card.innerHTML = `
        <div class="pia-gift-card-badge">🎁</div>
        <img src="${img}" class="pia-gift-card-img" loading="lazy"
             onerror="this.src='https://via.placeholder.com/200x200?text=🎁'">
        <div class="pia-gift-card-body">
          <div class="pia-gift-card-cat">${escapeHtml(p.category_name || "")}</div>
          <div class="pia-gift-card-title">${escapeHtml(p.title || "")}</div>
          <div class="pia-gift-card-price">${price}</div>
          <div class="pia-gift-card-reason">${escapeHtml(item.reason || "")}</div>
        </div>`;
      grid.appendChild(card);
    });
  }

  // Switch to results
  document.getElementById("giftStep1").classList.add("d-none");
  document.getElementById("giftStep2").classList.remove("d-none");
}

// ─── Init ────────────────────────────────────────────────────────
(async function init() {
  // Load categories for chips (from full catalog)
  buildBrandChips();

  try {
    const hRes = await fetch("/api/health");
    const h = await hRes.json();
    document.getElementById("docCount").textContent = `${h.num_documents.toLocaleString()}`;
  } catch (_) {
    document.getElementById("docCount").textContent = "";
  }

  // Load initial products
  loadAllProducts();
})();
