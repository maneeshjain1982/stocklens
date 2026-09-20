/**
 * app.js — Frontend logic for StockLens India (User View)
 * Handles: search autocomplete, API calls, dashboard rendering, Chart.js charts
 */

'use strict';

// ── API Base URL ─────────────────────────────────────────────────────────────
const API = '';   // same origin — FastAPI serves both API and static files

// ── Threshold definitions for health signals ─────────────────────────────────
/**
 * Each key maps to { good, warning, bad } ranges and higherIsBetter.
 * Range format: [min, max] (inclusive/exclusive boundaries).
 * getSignal() uses these to compute traffic-light colors.
 */
const THRESHOLDS = {
  pe_ratio:                { good:[0,20],    warning:[20,40],   bad:[40,Infinity],  higherIsBetter:false },
  pb_ratio:                { good:[0,3],     warning:[3,6],     bad:[6,Infinity],   higherIsBetter:false },
  ev_ebitda:               { good:[0,12],    warning:[12,20],   bad:[20,Infinity],  higherIsBetter:false },
  dividend_yield:          { good:[3,100],   warning:[1,3],     bad:[0,1],          higherIsBetter:true  },
  roe:                     { good:[15,100],  warning:[8,15],    bad:[0,8],          higherIsBetter:true  },
  roce:                    { good:[15,100],  warning:[8,15],    bad:[0,8],          higherIsBetter:true  },
  net_profit_margin:       { good:[15,100],  warning:[5,15],    bad:[0,5],          higherIsBetter:true  },
  operating_profit_margin: { good:[20,100],  warning:[10,20],   bad:[0,10],         higherIsBetter:true  },
  inventory_turnover:      { good:[6,100],   warning:[3,6],     bad:[0,3],          higherIsBetter:true  },
  debtor_days:             { good:[0,30],    warning:[30,60],   bad:[60,Infinity],  higherIsBetter:false },
  debt_to_equity:          { good:[0,1],     warning:[1,2],     bad:[2,Infinity],   higherIsBetter:false },
  interest_coverage:       { good:[5,100],   warning:[2,5],     bad:[0,2],          higherIsBetter:true  },
  current_ratio:           { good:[1.5,4],   warning:[1,1.5],   bad:[0,1],          higherIsBetter:true  },
  free_cash_flow:          { good:[1,Infinity],warning:[0,1],   bad:[-Infinity,0],  higherIsBetter:true  },
  promoter_holding:        { good:[40,75],   warning:[25,40],   bad:[0,25],         higherIsBetter:true  },
  promoter_pledging:       { good:[0,5],     warning:[5,20],    bad:[20,100],       higherIsBetter:false },
  fii_holding:             { good:[15,100],  warning:[5,15],    bad:[0,5],          higherIsBetter:true  },
  sales_growth_3yr:        { good:[15,100],  warning:[7,15],    bad:[0,7],          higherIsBetter:true  },
  sales_growth_5yr:        { good:[12,100],  warning:[5,12],    bad:[0,5],          higherIsBetter:true  },
  profit_growth_3yr:       { good:[15,100],  warning:[5,15],    bad:[0,5],          higherIsBetter:true  },
  profit_growth_5yr:       { good:[12,100],  warning:[5,12],    bad:[0,5],          higherIsBetter:true  },
  eps_growth_yoy:          { good:[15,100],  warning:[5,15],    bad:[0,5],          higherIsBetter:true  },
};

// Benchmark hints shown under each metric card
const HINTS = {
  pe_ratio:                '< 20 is value; > 40 is expensive',
  pb_ratio:                '< 1 undervalued; > 6 expensive',
  ev_ebitda:               '< 12 attractive; > 20 stretched',
  dividend_yield:          '> 3% good income',
  roe:                     '> 15% excellent; < 8% poor',
  roce:                    '> 15% excellent; < 8% poor',
  net_profit_margin:       '> 15% strong; < 5% weak',
  operating_profit_margin: '> 20% excellent',
  inventory_turnover:      'Higher = leaner inventory',
  debtor_days:             '< 30 days = fast collections',
  debt_to_equity:          '< 1 healthy; > 2 risky',
  interest_coverage:       '> 5× safe; < 2× danger',
  current_ratio:           '1.5–3 is ideal',
  free_cash_flow:          'Positive = financially healthy',
  promoter_holding:        '40–75% is ideal ownership',
  promoter_pledging:       '< 5% safe; > 20% warning',
  fii_holding:             'High FII signals confidence',
  sales_growth_3yr:        '> 15% CAGR is strong',
  sales_growth_5yr:        '> 12% CAGR is strong',
  profit_growth_3yr:       '> 15% CAGR is strong',
  profit_growth_5yr:       '> 12% CAGR is sustainable',
  eps_growth_yoy:          '> 15% excellent YoY',
};

// ── Utility: get signal class from value + key ────────────────────────────────
function getSignal(key, value) {
  if (value === null || value === undefined) return 'neutral';
  const t = THRESHOLDS[key];
  if (!t) return 'neutral';

  const inRange = (val, range) => val >= range[0] && val < range[1];

  if (inRange(value, t.good))    return 'good';
  if (inRange(value, t.warning)) return 'warning';
  if (inRange(value, t.bad))     return 'bad';
  return 'neutral';
}

function signalIcon(signal) {
  const icons = { good:'✅', warning:'⚠️', bad:'❌', neutral:'—' };
  return icons[signal] || '—';
}

// Format a number to display string; null → em dash
function fmt(val, decimals = 2, suffix = '') {
  if (val === null || val === undefined) return '—';
  if (typeof val !== 'number') return val;
  return val.toFixed(decimals) + suffix;
}

// Format large numbers (crores)
function fmtCrore(val) {
  if (val === null || val === undefined) return '—';
  if (val >= 100000) return `₹${(val / 100000).toFixed(2)}L Cr`;
  if (val >= 1000)   return `₹${(val / 1000).toFixed(2)}K Cr`;
  return `₹${val.toFixed(0)} Cr`;
}

// Format date string
function fmtDate(isoStr) {
  if (!isoStr) return '—';
  const d = new Date(isoStr);
  return d.toLocaleDateString('en-IN', { day:'2-digit', month:'short', year:'numeric' });
}

// ── Toast Notification System ─────────────────────────────────────────────────
function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;

  const icons = { success:'✓', error:'✕', info:'ℹ' };
  toast.innerHTML = `<span style="font-weight:700;font-size:1.1rem">${icons[type]||'ℹ'}</span><span>${message}</span>`;

  container.appendChild(toast);
  setTimeout(() => {
    toast.classList.add('hiding');
    setTimeout(() => toast.remove(), 320);
  }, duration);
}

// ── Chart.js Instances (kept for destroy on re-render) ───────────────────────
let chartInstances = {};

function destroyChart(id) {
  if (chartInstances[id]) {
    chartInstances[id].destroy();
    delete chartInstances[id];
  }
}

// Chart.js default overrides for dark theme
function applyChartDefaults() {
  if (!window.Chart) return;
  Chart.defaults.color = '#8b949e';
  Chart.defaults.borderColor = 'rgba(255,255,255,0.08)';
  Chart.defaults.font.family = "'DM Mono', monospace";
}

// ── Autocomplete Search ───────────────────────────────────────────────────────
let allSymbols = [];    // cached list of {symbol, company_name}
let debounceTimer;

async function loadSymbols() {
  try {
    const res = await fetch(`${API}/api/stocks`);
    if (res.ok) allSymbols = await res.json();
  } catch (e) {
    console.warn('Could not preload symbols:', e);
  }
}

function filterSymbols(query) {
  const q = query.toLowerCase();
  return allSymbols.filter(s =>
    s.symbol.toLowerCase().includes(q) ||
    s.company_name.toLowerCase().includes(q)
  ).slice(0, 10);
}

function initSearch() {
  const input    = document.getElementById('searchInput');
  const listEl   = document.getElementById('autocompleteList');
  if (!input) return;

  input.addEventListener('input', () => {
    clearTimeout(debounceTimer);
    const q = input.value.trim();

    if (q.length < 1) {
      listEl.classList.remove('open');
      return;
    }

    debounceTimer = setTimeout(async () => {
      // Try local cache first
      let results = filterSymbols(q);

      // Fall back to API search
      if (results.length === 0) {
        try {
          const res = await fetch(`${API}/api/stocks/search?q=${encodeURIComponent(q)}`);
          if (res.ok) results = await res.json();
        } catch(e) {}
      }

      renderAutocomplete(results);
    }, 200);
  });

  // Close on outside click
  document.addEventListener('click', e => {
    if (!e.target.closest('.search-wrapper')) {
      listEl.classList.remove('open');
    }
  });

  // Keyboard navigation
  input.addEventListener('keydown', e => {
    const items = listEl.querySelectorAll('.autocomplete-item');
    const active = listEl.querySelector('.autocomplete-item.active');
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      const next = active ? active.nextElementSibling : items[0];
      if (next) { active?.classList.remove('active'); next.classList.add('active'); }
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      const prev = active ? active.previousElementSibling : items[items.length - 1];
      if (prev) { active?.classList.remove('active'); prev.classList.add('active'); }
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (active) active.click();
    } else if (e.key === 'Escape') {
      listEl.classList.remove('open');
    }
  });
}

function renderAutocomplete(results) {
  const listEl = document.getElementById('autocompleteList');
  const input  = document.getElementById('searchInput');

  if (!results.length) {
    listEl.classList.remove('open');
    return;
  }

  listEl.innerHTML = results.map(r => `
    <div class="autocomplete-item" tabindex="0" data-symbol="${r.symbol}">
      <span class="symbol">${r.symbol}</span>
      <span class="name">${r.company_name}</span>
    </div>
  `).join('');

  listEl.classList.add('open');

  listEl.querySelectorAll('.autocomplete-item').forEach(item => {
    item.addEventListener('click', () => {
      const sym = item.dataset.symbol;
      input.value = sym;
      listEl.classList.remove('open');
      loadStock(sym);
    });
    item.addEventListener('keydown', e => { if (e.key === 'Enter') item.click(); });
  });
}

// ── Fetch & Render Stock Dashboard ────────────────────────────────────────────
async function loadStock(symbol) {
  const dashboard  = document.getElementById('dashboard');
  const emptyState = document.getElementById('emptyState');

  emptyState.classList.add('hidden');
  dashboard.innerHTML = '<div class="spinner"></div>';
  dashboard.classList.remove('hidden');

  try {
    // Fetch fundamentals and history in parallel for speed
    const [stockRes, histRes] = await Promise.all([
      fetch(`${API}/api/stocks/${encodeURIComponent(symbol)}`),
      fetch(`${API}/api/stocks/${encodeURIComponent(symbol)}/history?limit=8`),
    ]);

    if (stockRes.status === 404) {
      dashboard.innerHTML = `
        <div class="empty-state">
          <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35M11 8v6M11 16h.01"/>
          </svg>
          <h3>No data available for "${symbol}"</h3>
          <p>This stock is not in the database yet. Ask an admin to add it.</p>
        </div>`;
      return;
    }
    if (!stockRes.ok) throw new Error(`HTTP ${stockRes.status}`);

    const stock   = await stockRes.json();
    const history = histRes.ok ? await histRes.json() : [];

    renderDashboard(stock, history);
    loadSymbols();   // refresh autocomplete cache
  } catch (err) {
    showToast(`Failed to load stock data: ${err.message}`, 'error');
    dashboard.innerHTML = `<div class="empty-state"><h3>Error loading data</h3><p>${err.message}</p></div>`;
  }
}

// ── Main Dashboard Renderer ───────────────────────────────────────────────────
function renderDashboard(s, history = []) {
  const dashboard = document.getElementById('dashboard');
  dashboard.innerHTML = '';
  dashboard.className = 'dashboard';

  dashboard.appendChild(renderIdentitySection(s));
  dashboard.appendChild(renderValuationSection(s));
  dashboard.appendChild(renderProfitabilitySection(s));
  dashboard.appendChild(renderSolvencySection(s));
  dashboard.appendChild(renderShareholdingSection(s));
  dashboard.appendChild(renderGrowthSection(s));
  dashboard.appendChild(renderHistoricalSection(s, history));  // ← new section
  dashboard.appendChild(renderQualitativeSection(s));
  dashboard.appendChild(renderSummaryTable(s));

  requestAnimationFrame(() => {
    applyChartDefaults();
    renderProfitChart(s);
    renderShareholdingChart(s);
    renderGrowthChart(s);
    if (history.length > 1) renderTrendChart(history, 'roe'); // default metric
  });
}

// ── Section 1: Stock Identity ─────────────────────────────────────────────────
function renderIdentitySection(s) {
  const capClass = { 'Large-cap':'badge-green', 'Mid-cap':'badge-amber', 'Small-cap':'badge-red' };
  const div = document.createElement('div');
  div.className = 'section-gap';
  div.innerHTML = `
    <div class="section-label">Stock Overview</div>
    <div class="stock-hero">
      <div class="stock-hero-left">
        <h2>${s.company_name}</h2>
        <div class="stock-meta">
          <span class="badge badge-accent mono">${s.symbol}</span>
          ${s.exchange  ? `<span class="badge badge-blue">${s.exchange}</span>` : ''}
          ${s.sector    ? `<span class="badge badge-secondary" style="background:rgba(255,255,255,0.06);color:#8b949e">${s.sector}</span>` : ''}
          ${s.industry  ? `<span class="badge badge-secondary" style="background:rgba(255,255,255,0.04);color:#6b737d;font-size:0.7rem">${s.industry}</span>` : ''}
        </div>
        <p style="margin-top:0.6rem;font-size:0.78rem;color:var(--text-muted)">
          Last updated: ${fmtDate(s.last_updated)}
        </p>
      </div>
      <div class="stock-hero-right">
        <div class="text-muted text-xs" style="margin-bottom:0.25rem">Market Cap</div>
        <div class="market-cap-val">${fmtCrore(s.market_cap)}</div>
        ${s.market_cap_category
          ? `<div style="margin-top:0.5rem"><span class="badge ${capClass[s.market_cap_category]||'badge-blue'}">${s.market_cap_category}</span></div>`
          : ''}
      </div>
    </div>`;
  return div;
}

// ── Section 2: Valuation Metrics ──────────────────────────────────────────────
function renderValuationSection(s) {
  const metrics = [
    { key:'pe_ratio',       label:'P/E Ratio',      val:fmt(s.pe_ratio),       suffix:''  },
    { key:'pb_ratio',       label:'P/B Ratio',       val:fmt(s.pb_ratio),       suffix:''  },
    { key:'ev_ebitda',      label:'EV / EBITDA',     val:fmt(s.ev_ebitda),      suffix:'×' },
    { key:'dividend_yield', label:'Dividend Yield',  val:fmt(s.dividend_yield), suffix:'%' },
  ];
  return buildMetricSection('Valuation Metrics', metrics, s);
}

// ── Section 3: Profitability & Efficiency ─────────────────────────────────────
function renderProfitabilitySection(s) {
  const metrics = [
    { key:'roe',                     label:'ROE',              val:fmt(s.roe),                     suffix:'%' },
    { key:'roce',                    label:'ROCE',             val:fmt(s.roce),                    suffix:'%' },
    { key:'net_profit_margin',       label:'Net Margin',       val:fmt(s.net_profit_margin),       suffix:'%' },
    { key:'operating_profit_margin', label:'Op. Margin (OPM)', val:fmt(s.operating_profit_margin), suffix:'%' },
    { key:'inventory_turnover',      label:'Inventory Turn',   val:fmt(s.inventory_turnover),      suffix:'×' },
    { key:'debtor_days',             label:'Debtor Days',      val:fmt(s.debtor_days),             suffix:'d' },
  ];
  const section = buildMetricSection('Profitability & Efficiency', metrics, s);

  // Add chart canvas
  const chartDiv = document.createElement('div');
  chartDiv.className = 'card mt-md';
  chartDiv.innerHTML = `
    <div class="card-header"><span class="card-title">ROE vs ROCE vs Net Margin</span></div>
    <div class="chart-container"><canvas id="chartProfit"></canvas></div>`;
  section.appendChild(chartDiv);
  return section;
}

// ── Section 4: Solvency & Financial Health ────────────────────────────────────
function renderSolvencySection(s) {
  const metrics = [
    { key:'debt_to_equity',    label:'Debt / Equity',      val:fmt(s.debt_to_equity),    suffix:'×' },
    { key:'interest_coverage', label:'Interest Coverage',  val:fmt(s.interest_coverage), suffix:'×' },
    { key:'current_ratio',     label:'Current Ratio',      val:fmt(s.current_ratio),     suffix:''  },
    { key:'free_cash_flow',    label:'Free Cash Flow',     val:fmtCrore(s.free_cash_flow), suffix:'' },
  ];
  return buildMetricSection('Solvency & Financial Health', metrics, s);
}

// ── Section 5: Shareholding Pattern ──────────────────────────────────────────
function renderShareholdingSection(s) {
  const div = document.createElement('div');
  div.className = 'section-gap';
  div.innerHTML = `
    <div class="section-label">Shareholding Pattern</div>
    <div class="card">
      <div class="shareholding-layout">
        <div class="chart-container" style="height:240px"><canvas id="chartShareholding"></canvas></div>
        <div class="shareholding-stats">
          ${shRow('Promoters', s.promoter_holding, '%', 'promoter_holding')}
          ${shRow('FII', s.fii_holding, '%', 'fii_holding')}
          ${shRow('DII', s.dii_holding, '%', null)}
          ${shRow('Public Float', s.public_float, '%', null)}
          ${s.promoter_pledging !== null && s.promoter_pledging > 20
            ? `<div class="pledging-warning">⚠️ High Promoter Pledging: ${fmt(s.promoter_pledging)}%</div>`
            : s.promoter_pledging !== null
              ? `<div class="text-xs text-muted mt-sm">Promoter Pledging: ${fmt(s.promoter_pledging)}% ${s.promoter_pledging <= 5 ? '✅' : '⚠️'}</div>`
              : ''}
        </div>
      </div>
    </div>`;
  return div;
}

function shRow(label, val, suffix, sigKey) {
  const signal = sigKey ? getSignal(sigKey, val) : 'neutral';
  const cls = signal !== 'neutral' ? `sig-${signal}` : '';
  return `
    <div class="sh-row">
      <span class="sh-label">${label}</span>
      <span class="sh-val ${cls}">${fmt(val)}${val !== null ? suffix : ''}</span>
    </div>`;
}

// ── Section 6: Growth Metrics ─────────────────────────────────────────────────
function renderGrowthSection(s) {
  const div = document.createElement('div');
  div.className = 'section-gap';
  div.innerHTML = `
    <div class="section-label">Growth Metrics</div>
    <div class="card">
      <div class="card-header"><span class="card-title">Sales & Profit CAGR</span></div>
      <div class="chart-container"><canvas id="chartGrowth"></canvas></div>
    </div>
    <div class="metrics-grid mt-md">
      ${buildMetricCardHTML('eps_growth_yoy', 'EPS Growth (YoY)', fmt(s.eps_growth_yoy,'%'), s.eps_growth_yoy)}
    </div>`;
  return div;
}

// ── Section 7: Historical Trend Chart ────────────────────────────────────────
/**
 * Configurable line chart showing 6–8 quarters of a selected metric.
 * User can switch between metrics via tab buttons.
 * Falls back gracefully if history is unavailable.
 */

// Metrics available for trend chart, with display config
const TREND_METRICS = [
  { key:'pe_ratio',          label:'P/E Ratio',       suffix:'',  color:'#f0a500' },
  { key:'pb_ratio',          label:'P/B Ratio',        suffix:'',  color:'#58a6ff' },
  { key:'roe',               label:'ROE (%)',           suffix:'%', color:'#26a65b' },
  { key:'roce',              label:'ROCE (%)',          suffix:'%', color:'#4caf88' },
  { key:'net_profit_margin', label:'Net Margin (%)',    suffix:'%', color:'#e8a838' },
  { key:'debt_to_equity',    label:'D/E Ratio',         suffix:'×', color:'#e74c3c' },
  { key:'market_cap',        label:'Market Cap (Cr)',   suffix:'',  color:'#9b59b6', isCrore:true },
  { key:'promoter_holding',  label:'Promoter (%)',      suffix:'%', color:'#1abc9c' },
  { key:'fii_holding',       label:'FII (%)',           suffix:'%', color:'#3498db' },
  { key:'eps_growth_yoy',    label:'EPS Growth (%)',    suffix:'%', color:'#ff6b6b' },
];

let activeTrendMetric = 'roe';

function renderHistoricalSection(s, history) {
  const div = document.createElement('div');
  div.className = 'section-gap';
  div.id = 'historySection';

  if (!history || history.length < 2) {
    div.innerHTML = `
      <div class="section-label">Historical Trends</div>
      <div class="card">
        <p class="text-muted text-sm" style="padding:0.5rem 0">
          No historical data available yet. Data will accumulate as metrics are updated over time.
        </p>
      </div>`;
    return div;
  }

  // Build metric selector tabs
  const tabs = TREND_METRICS.map(m => `
    <button class="trend-tab ${m.key === activeTrendMetric ? 'active' : ''}"
            data-metric="${m.key}" data-color="${m.color}"
            aria-pressed="${m.key === activeTrendMetric}"
            title="${m.label}">
      ${m.label}
    </button>`).join('');

  // Build a compact data table of all snapshots
  const tableRows = history.map(h => {
    const cols = TREND_METRICS.slice(0, 6).map(m => {
      const v = h[m.key];
      if (v === null || v === undefined) return '<td class="text-muted">—</td>';
      if (m.isCrore) return `<td>${fmtCrore(v)}</td>`;
      return `<td>${v.toFixed(1)}${m.suffix}</td>`;
    }).join('');
    return `<tr>
      <td class="mono text-accent" style="white-space:nowrap">${h.period_label || h.snapshot_date}</td>
      ${cols}
    </tr>`;
  }).join('');

  div.innerHTML = `
    <div class="section-label">Historical Trends</div>
    <div class="card">
      <div class="card-header">
        <span class="card-title">Metric Over Time</span>
        <span class="text-xs text-muted">${history.length} quarters · click a metric to plot</span>
      </div>
      <div class="trend-tabs" role="group" aria-label="Select metric to chart">${tabs}</div>
      <div class="chart-container" style="height:240px;margin-top:0.75rem">
        <canvas id="chartTrend"></canvas>
      </div>
    </div>

    <div class="card mt-md" style="padding:0;overflow:hidden">
      <div class="card-header" style="padding:0.75rem 1rem">
        <span class="card-title">Quarterly Snapshot Table</span>
        <span class="text-xs text-muted">Oldest → Newest</span>
      </div>
      <div style="overflow-x:auto">
        <table class="summary-table">
          <thead>
            <tr>
              <th>Period</th>
              <th>P/E</th><th>P/B</th><th>ROE %</th><th>ROCE %</th><th>Net Margin %</th><th>D/E</th>
            </tr>
          </thead>
          <tbody>${tableRows}</tbody>
        </table>
      </div>
    </div>`;

  // Wire up tab clicks (after DOM insertion via requestAnimationFrame)
  requestAnimationFrame(() => {
    div.querySelectorAll('.trend-tab').forEach(btn => {
      btn.addEventListener('click', () => {
        div.querySelectorAll('.trend-tab').forEach(b => { b.classList.remove('active'); b.setAttribute('aria-pressed','false'); });
        btn.classList.add('active');
        btn.setAttribute('aria-pressed','true');
        activeTrendMetric = btn.dataset.metric;
        renderTrendChart(history, activeTrendMetric);
      });
    });
  });

  return div;
}

function renderTrendChart(history, metricKey) {
  const canvas = document.getElementById('chartTrend');
  if (!canvas) return;
  destroyChart('trend');

  const meta   = TREND_METRICS.find(m => m.key === metricKey) || TREND_METRICS[0];
  const labels = history.map(h => h.period_label || h.snapshot_date);
  const data   = history.map(h => h[metricKey] ?? null);

  // Mark data points where value was null (gap in line)
  const hasAnyData = data.some(v => v !== null);
  if (!hasAnyData) {
    destroyChart('trend');
    return;
  }

  chartInstances['trend'] = new Chart(canvas, {
    type: 'line',
    data: {
      labels,
      datasets: [{
        label: meta.label,
        data,
        borderColor:           meta.color,
        backgroundColor:       meta.color + '22',
        pointBackgroundColor:  meta.color,
        pointRadius: 5,
        pointHoverRadius: 7,
        borderWidth: 2.5,
        fill: true,
        tension: 0.35,
        spanGaps: false,   // break line where data is null
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: 'index' },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: ctx => {
              const v = ctx.raw;
              if (v === null) return ' No data';
              if (meta.isCrore) return ` ${meta.label}: ${fmtCrore(v)}`;
              return ` ${meta.label}: ${v.toFixed(2)}${meta.suffix}`;
            }
          }
        }
      },
      scales: {
        x: { grid: { color:'rgba(255,255,255,0.05)' } },
        y: {
          grid: { color:'rgba(255,255,255,0.05)' },
          ticks: {
            callback: v => meta.isCrore ? fmtCrore(v) : v + meta.suffix
          }
        }
      }
    }
  });
}

// ── Section 8: Qualitative Factors ───────────────────────────────────────────
function renderQualitativeSection(s) {
  const div = document.createElement('div');
  div.className = 'section-gap';

  const quals = [
    { title:'Moat & Competitive Advantage', text: s.moat_description },
    { title:'Corporate Governance Notes',   text: s.corporate_governance_notes },
    { title:'Govt & Policy Exposure',       text: s.govt_policy_exposure },
  ];

  const cards = quals.map(q => `
    <div class="qual-card">
      <h4>${q.title}</h4>
      <p>${q.text || '<em style="opacity:0.5">No information provided.</em>'}</p>
    </div>`).join('');

  div.innerHTML = `
    <div class="section-label">Qualitative Factors</div>
    <div class="qual-grid">${cards}</div>`;
  return div;
}

// ── Section 8: Summary Table ──────────────────────────────────────────────────
function renderSummaryTable(s) {
  const rows = [
    ['Valuation',   [
      ['P/E Ratio',           s.pe_ratio,       fmt(s.pe_ratio),                 'pe_ratio'],
      ['P/B Ratio',           s.pb_ratio,       fmt(s.pb_ratio),                 'pb_ratio'],
      ['EV/EBITDA',           s.ev_ebitda,      fmt(s.ev_ebitda),                'ev_ebitda'],
      ['Dividend Yield',      s.dividend_yield, fmt(s.dividend_yield)+'%',       'dividend_yield'],
    ]],
    ['Profitability', [
      ['ROE',                 s.roe,            fmt(s.roe)+'%',                  'roe'],
      ['ROCE',                s.roce,           fmt(s.roce)+'%',                 'roce'],
      ['Net Profit Margin',   s.net_profit_margin, fmt(s.net_profit_margin)+'%', 'net_profit_margin'],
      ['Op. Profit Margin',   s.operating_profit_margin, fmt(s.operating_profit_margin)+'%', 'operating_profit_margin'],
      ['Inventory Turnover',  s.inventory_turnover, fmt(s.inventory_turnover)+'×','inventory_turnover'],
      ['Debtor Days',         s.debtor_days,    fmt(s.debtor_days)+'d',          'debtor_days'],
    ]],
    ['Solvency', [
      ['Debt / Equity',       s.debt_to_equity, fmt(s.debt_to_equity)+'×',       'debt_to_equity'],
      ['Interest Coverage',   s.interest_coverage, fmt(s.interest_coverage)+'×', 'interest_coverage'],
      ['Current Ratio',       s.current_ratio,  fmt(s.current_ratio),            'current_ratio'],
      ['Free Cash Flow',      s.free_cash_flow, fmtCrore(s.free_cash_flow),      'free_cash_flow'],
    ]],
    ['Shareholding', [
      ['Promoter Holding',    s.promoter_holding, fmt(s.promoter_holding)+'%',   'promoter_holding'],
      ['Promoter Pledging',   s.promoter_pledging, fmt(s.promoter_pledging)+'%', 'promoter_pledging'],
      ['FII Holding',         s.fii_holding,    fmt(s.fii_holding)+'%',          'fii_holding'],
      ['DII Holding',         s.dii_holding,    fmt(s.dii_holding)+'%',          null],
      ['Public Float',        s.public_float,   fmt(s.public_float)+'%',         null],
    ]],
    ['Growth', [
      ['Sales Growth 3yr',    s.sales_growth_3yr,  fmt(s.sales_growth_3yr)+'%',  'sales_growth_3yr'],
      ['Sales Growth 5yr',    s.sales_growth_5yr,  fmt(s.sales_growth_5yr)+'%',  'sales_growth_5yr'],
      ['Profit Growth 3yr',   s.profit_growth_3yr, fmt(s.profit_growth_3yr)+'%', 'profit_growth_3yr'],
      ['Profit Growth 5yr',   s.profit_growth_5yr, fmt(s.profit_growth_5yr)+'%', 'profit_growth_5yr'],
      ['EPS Growth YoY',      s.eps_growth_yoy,    fmt(s.eps_growth_yoy)+'%',    'eps_growth_yoy'],
    ]],
  ];

  let tableHTML = rows.map(([cat, metrics]) =>
    metrics.map(([name, rawVal, displayVal, key], i) => {
      const sig = key ? getSignal(key, rawVal) : 'neutral';
      const icon = signalIcon(sig);
      const catLabel = i === 0 ? `<td rowspan="${metrics.length}" style="font-size:0.72rem;text-transform:uppercase;letter-spacing:.06em;color:var(--text-muted);vertical-align:top;padding-top:0.8rem">${cat}</td>` : '';
      return `<tr>${catLabel}<td>${name}</td><td>${displayVal}</td><td><span class="sig-${sig}">${icon}</span></td></tr>`;
    }).join('')
  ).join('');

  const div = document.createElement('div');
  div.className = 'section-gap';
  div.innerHTML = `
    <div class="section-label">Key Ratios Summary</div>
    <div class="card" style="padding:0;overflow:hidden">
      <table class="summary-table">
        <thead><tr><th>Category</th><th>Metric</th><th>Value</th><th>Signal</th></tr></thead>
        <tbody>${tableHTML}</tbody>
      </table>
    </div>`;
  return div;
}

// ── Helpers: Build Metric Section & Cards ─────────────────────────────────────
function buildMetricSection(title, metrics, s) {
  const div = document.createElement('div');
  div.className = 'section-gap';

  const cards = metrics.map(m => buildMetricCardHTML(m.key, m.label, m.val + (m.suffix && m.val !== '—' ? m.suffix : ''), s[m.key])).join('');

  div.innerHTML = `
    <div class="section-label">${title}</div>
    <div class="metrics-grid">${cards}</div>`;
  return div;
}

function buildMetricCardHTML(key, label, displayVal, rawVal) {
  const signal = getSignal(key, rawVal);
  const cls    = signal !== 'neutral' ? signal : '';
  const hint   = HINTS[key] || '';
  return `
    <div class="metric-card ${cls}">
      <div class="metric-label">${label}</div>
      <div class="metric-value sig-${signal}">${displayVal}</div>
      ${hint ? `<div class="metric-hint">${hint}</div>` : ''}
    </div>`;
}

// ── Chart Renderers ───────────────────────────────────────────────────────────

function renderProfitChart(s) {
  const canvas = document.getElementById('chartProfit');
  if (!canvas) return;
  destroyChart('profit');

  const vals = [s.roe, s.roce, s.net_profit_margin].map(v => v ?? 0);

  chartInstances['profit'] = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: ['ROE (%)', 'ROCE (%)', 'Net Margin (%)'],
      datasets: [{
        label: 'Value',
        data: vals,
        backgroundColor: vals.map((v, i) => {
          const keys = ['roe', 'roce', 'net_profit_margin'];
          const sig = getSignal(keys[i], v);
          return { good:'rgba(38,166,91,0.7)', warning:'rgba(232,168,56,0.7)', bad:'rgba(231,76,60,0.7)', neutral:'rgba(139,148,158,0.4)' }[sig];
        }),
        borderRadius: 4,
      }]
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: 'rgba(255,255,255,0.05)' } },
        y: { grid: { display: false } },
      }
    }
  });
}

function renderShareholdingChart(s) {
  const canvas = document.getElementById('chartShareholding');
  if (!canvas) return;
  destroyChart('sh');

  const data = [s.promoter_holding, s.fii_holding, s.dii_holding, s.public_float].map(v => v ?? 0);
  const total = data.reduce((a, b) => a + b, 0);

  chartInstances['sh'] = new Chart(canvas, {
    type: 'doughnut',
    data: {
      labels: ['Promoter', 'FII', 'DII', 'Public'],
      datasets: [{
        data,
        backgroundColor: ['#f0a500','#58a6ff','#26a65b','#8b949e'],
        borderColor: '#161b22',
        borderWidth: 3,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '65%',
      plugins: {
        legend: { position:'bottom', labels: { boxWidth:12, padding:12 } },
        tooltip: {
          callbacks: {
            label: ctx => ` ${ctx.label}: ${ctx.raw.toFixed(1)}%`
          }
        }
      }
    }
  });
}

function renderGrowthChart(s) {
  const canvas = document.getElementById('chartGrowth');
  if (!canvas) return;
  destroyChart('growth');

  chartInstances['growth'] = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: ['3-Year CAGR', '5-Year CAGR'],
      datasets: [
        {
          label: 'Sales Growth',
          data: [s.sales_growth_3yr ?? 0, s.sales_growth_5yr ?? 0],
          backgroundColor: 'rgba(88,166,255,0.7)',
          borderRadius: 4,
        },
        {
          label: 'Profit Growth',
          data: [s.profit_growth_3yr ?? 0, s.profit_growth_5yr ?? 0],
          backgroundColor: 'rgba(38,166,91,0.7)',
          borderRadius: 4,
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position:'top', labels: { boxWidth:12, padding:12 } },
      },
      scales: {
        x: { grid: { display: false } },
        y: {
          grid: { color: 'rgba(255,255,255,0.05)' },
          ticks: { callback: v => v + '%' }
        }
      }
    }
  });
}

// ── Init ──────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  loadSymbols();
  initSearch();

  // Allow pressing Enter in search box to load first result
  const input = document.getElementById('searchInput');
  if (input) {
    input.addEventListener('keydown', async e => {
      if (e.key === 'Enter') {
        const q = input.value.trim();
        if (!q) return;
        const listEl = document.getElementById('autocompleteList');
        listEl.classList.remove('open');
        // Try direct symbol load first
        loadStock(q.toUpperCase());
      }
    });
  }
});
