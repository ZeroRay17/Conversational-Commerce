/* global bootstrap */
let state = {
  q: '',
  page: 1,
  perPage: 24,
  hasMore: true,
  isLoading: false,
  controller: null
};

const grid = document.getElementById('product-grid');
const loading = document.getElementById('loading');
const sentinel = document.getElementById('sentinel');
const searchInput = document.getElementById('search-input');

function money(v) {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `R$ ${Number(v).toFixed(2)}`;
}

function escapeHtml(s) {
  return String(s ?? '')
    .replaceAll('&','&amp;')
    .replaceAll('<','&lt;')
    .replaceAll('>','&gt;')
    .replaceAll('"','&quot;')
    .replaceAll("'","&#039;");
}

function productCard(doc) {
  const title = escapeHtml(doc.title || '');
  const cat = escapeHtml(doc.category_name || (doc.category_id !== undefined ? `Category ${doc.category_id}` : ''));
  const img = escapeHtml(doc.imgUrl || '');
  const price = (doc.price !== undefined && doc.price !== null) ? money(doc.price) : '—';
  const stars = (doc.stars || 0) > 0 ? `⭐ ${doc.stars.toFixed(1)}` : '';
  const reviews = (doc.reviews || 0) > 0 ? `(${doc.reviews.toLocaleString()})` : '';

  return `
    <div class="col">
      <div class="card product-card shadow-sm" data-id="${escapeHtml(doc.id)}">
        <div class="img-container">
          <img src="${img}" alt="">
        </div>
        <div class="card-body">
          <div class="small-muted text-uppercase">${cat}</div>
          <div class="fw-semibold text-truncate" title="${title}">${title}</div>
          <div class="d-flex align-items-baseline gap-2 mt-1">
            <div class="fs-5 text-primary fw-bold">${price}</div>
            <div class="text-muted">${stars} ${reviews}</div>
          </div>
        </div>
      </div>
    </div>
  `;
}

function setLoading(on) {
  loading.style.display = on ? 'block' : 'none';
}

async function fetchProducts({ reset = false } = {}) {
  if (state.isLoading) return;
  if (!state.hasMore && !reset) return;

  if (reset) {
    state.page = 1;
    state.hasMore = true;
    grid.innerHTML = '';
  }

  state.isLoading = true;
  setLoading(true);

  // cancel previous request (if user typed fast)
  if (state.controller) state.controller.abort();
  state.controller = new AbortController();

  const q = (state.q && state.q.trim().length > 0) ? state.q.trim() : '*';

  try {
    const url = new URL('/api/products', window.location.origin);
    url.searchParams.set('q', q);
    url.searchParams.set('page', String(state.page));
    url.searchParams.set('per_page', String(state.perPage));

    const resp = await fetch(url, { signal: state.controller.signal });
    const data = await resp.json();

    const hits = data?.hits || [];
    if (hits.length === 0) {
      state.hasMore = false;
      return;
    }

    for (const hit of hits) {
      grid.insertAdjacentHTML('beforeend', productCard(hit.document));
    }

    state.page += 1;

  } catch (err) {
    if (err?.name !== 'AbortError') console.error(err);
  } finally {
    state.isLoading = false;
    setLoading(false);
  }
}

function debounce(fn, wait) {
  let t = null;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), wait);
  };
}

const onSearch = debounce(async () => {
  state.q = searchInput.value;
  // Keep query in URL (nice UX / shareable)
  const url = new URL(window.location.href);
  if (state.q && state.q.trim()) url.searchParams.set('q', state.q.trim());
  else url.searchParams.delete('q');
  window.history.replaceState({}, '', url);

  await fetchProducts({ reset: true });
}, 300);

searchInput.addEventListener('input', onSearch);

// Infinite scroll
const observer = new IntersectionObserver((entries) => {
  if (entries[0].isIntersecting) fetchProducts();
}, { root: null, threshold: 0.1 });

observer.observe(sentinel);

// --- Modal: product detail + recommendations ---
const modalEl = document.getElementById('productModal');
const modal = new bootstrap.Modal(modalEl, { backdrop: true });

const modalTitle = document.getElementById('modal-title');
const modalBody = document.getElementById('modal-body');
const recsGrid = document.getElementById('recs-grid');
const recsLoading = document.getElementById('recs-loading');

function renderModalProduct(p) {
  const title = escapeHtml(p.title || '');
  const cat = escapeHtml(p.category_name || (p.category_id !== undefined ? `Category ${p.category_id}` : ''));
  const img = escapeHtml(p.imgUrl || '');
  const price = (p.price !== undefined && p.price !== null) ? money(p.price) : '—';
  const stars = (p.stars || 0) > 0 ? `⭐ ${p.stars.toFixed(1)}` : '';
  const reviews = (p.reviews || 0) > 0 ? `(${p.reviews.toLocaleString()} reviews)` : '';
  const url = escapeHtml(p.productURL || '#');

  modalTitle.textContent = p.id || 'Produto';
  modalBody.innerHTML = `
    <div class="row g-3">
      <div class="col-md-4">
        <div class="bg-white rounded-3 p-2 border">
          <img src="${img}" class="img-fluid" alt="">
        </div>
      </div>
      <div class="col-md-8">
        <div class="small-muted text-uppercase">${cat}</div>
        <h5 class="mt-1">${title}</h5>
        <div class="d-flex align-items-baseline gap-2">
          <div class="fs-3 text-primary fw-bold">${price}</div>
          <div class="text-muted">${stars} ${reviews}</div>
        </div>
        <div class="mt-2">
          <a href="${url}" target="_blank" rel="noreferrer" class="btn btn-sm btn-outline-dark">Abrir na Amazon</a>
          <a href="/product/${encodeURIComponent(p.id)}" class="btn btn-sm btn-link">Página do produto</a>
        </div>
      </div>
    </div>
  `;
}

function recCard(doc) {
  const title = escapeHtml(doc.title || '');
  const img = escapeHtml(doc.imgUrl || '');
  const price = (doc.price !== undefined && doc.price !== null) ? money(doc.price) : '—';
  const url = escapeHtml(doc.productURL || '#');

  return `
    <div class="col">
      <a class="text-decoration-none text-dark" href="${url}" target="_blank" rel="noreferrer">
        <div class="card shadow-sm h-100">
          <div class="img-container"><img src="${img}" alt=""></div>
          <div class="card-body">
            <div class="fw-semibold text-truncate" title="${title}">${title}</div>
            <div class="text-primary fw-bold mt-1">${price}</div>
          </div>
        </div>
      </a>
    </div>
  `;
}

async function openProduct(id) {
  recsGrid.innerHTML = '';
  recsLoading.style.display = 'block';

  // Load product
  const pResp = await fetch(`/api/product/${encodeURIComponent(id)}`);
  const p = await pResp.json();
  renderModalProduct(p);

  // Load recs (Typesense)
  try {
    const rResp = await fetch(`/api/recommendations/${encodeURIComponent(id)}?k=12`);
    const r = await rResp.json();
    const hits = r?.hits || [];
    for (const hit of hits) {
      recsGrid.insertAdjacentHTML('beforeend', recCard(hit.document));
    }
    if (hits.length === 0) {
      recsGrid.innerHTML = '<div class="text-muted">Sem recomendações (tente reindexar ou ajuste a faixa de preço).</div>';
    }
  } finally {
    recsLoading.style.display = 'none';
  }

  modal.show();
}

// Delegate clicks from grid
grid.addEventListener('click', (ev) => {
  const card = ev.target.closest('.product-card');
  if (!card) return;
  const id = card.getAttribute('data-id');
  if (!id) return;
  openProduct(id);
});

// Initial state from URL
const url = new URL(window.location.href);
const q0 = url.searchParams.get('q');
if (q0) {
  searchInput.value = q0;
  state.q = q0;
}
fetchProducts({ reset: true });
