# StockLens — Indian Equity 3-Layer Investment Analysis Engine

A web-based stock analysis tool for NSE/BSE listed equities. It fetches live data via **yfinance**, runs a structured 3-layer scoring framework, and presents interactive charts and fundamental metrics through a Flask web interface.

---

## Features

- **Live data** from Yahoo Finance (price history, fundamentals, intraday)
- **3-Layer scoring engine** — Business Quality → Valuation → Trend Timing
- **Composite verdict** — STRONG BUY / BUY / HOLD / ACCUMULATE / AVOID
- **Interactive candlestick charts** with 20/50/200 DMA overlays (1D, 1W, 5Y views)
- **Quarterly financials** — Revenue, Operating Profit, Net Profit, EPS
- **Full metrics panel** — Valuation, Profitability, Growth, Solvency, Dividends
- **Nifty 50 stock universe** pre-loaded in SQLite

---

## Project Structure

```
yahoo_fund/
├── app.py          # Flask server — API routes & data fetching
├── analyzer.py     # 3-Layer scoring engine
├── stocklens.py    # Standalone script — fetch & export to Excel
├── stocks.db       # SQLite DB with Nifty 50 tickers
└── templates/
    └── index.html  # Single-page frontend
```

---

## Quick Start

```bash
pip install flask yfinance pandas openpyxl
python app.py
```

Open `http://localhost:5000` in your browser. Search for any Nifty 50 stock.

### Standalone Excel Export

```bash
python stocklens.py
# Outputs stock_data.xlsx with Fundamentals + Price Data sheets
```

---

## The 3-Layer Framework

### Layer 1 — Business Quality (max 13 pts, weight 40%)

Evaluates whether the business earns well and manages debt responsibly.

| Metric | Strong | Good | Weak |
|---|---|---|---|
| ROE | > 20% | 15–20% | < 15% |
| ROCE | > 20% | 15–20% | < 15% |
| Revenue Growth YoY | > 15% | 10–15% | < 10% |
| Debt / Equity | < 0.5× | 0.5–1× | > 1× |
| Operating Cash Flow | Positive | — | Negative |
| EPS Growth YoY | > 15% | 5–15% | < 5% |
| Net Profit Margin | > 15% | 8–15% | < 8% |

**Verdict thresholds:** ≥ 75% → ELIGIBLE | 50–75% → CAUTION | < 50% → AVOID

---

### Layer 2 — Valuation (max 9 pts, weight 35%)

Compares the stock against **sector-specific benchmarks** (NSE medians, Apr 2026).

| Metric | Undervalued | Fair | Overvalued |
|---|---|---|---|
| P/E vs Industry | < 0.75× | 0.75–1.1× | > 1.1× |
| EV/EBITDA vs Industry | < 0.75× | 0.75–1.1× | > 1.1× |
| PEG Ratio | < 1.0 | 1.0–1.5 | > 1.5 |
| Price / Book | < 1.5× | 1.5–3× | > 3× |
| Dividend Yield | > 2% (bonus) | — | — |

Sector P/E benchmarks are built in for Banking, IT, Pharma, FMCG, Automobile, Oil & Gas, Metals, Cement, Power, Telecom, NBFC, Insurance, and more.

**Verdict thresholds:** ≥ 70% → UNDERVALUED | 45–70% → FAIR VALUE | < 45% → OVERVALUED

---

### Layer 3 — Trend Timing (max 11 pts, weight 25%)

Determines if the current price and momentum support entry.

| Signal | Scoring |
|---|---|
| Price vs 20 DMA | Above = 1pt |
| Price vs 50 DMA | Above = 1pt |
| Price vs 200 DMA | Above = 1pt |
| Trend Structure | Uptrend = 2pt · Sideways = 1pt · Downtrend = 0pt |
| Volume vs 30D Avg | > 120% = 2pt · 80–120% = 1pt · < 80% = 0pt |
| RSI (14-period) | 40–65 = 2pt · 30–40 / 65–75 = 1pt · extremes = 0pt |
| 52-Week Position | Lower third = 2pt · Mid = 1pt · Near high = 0pt |

**Verdict thresholds:** ≥ 70% → UPTREND | 45–70% → SIDEWAYS | < 45% → DOWNTREND

---

### Composite Score & Final Verdict

```
Composite = L1 × 40% + L2 × 35% + L3 × 25%
```

| Composite | L1 | L2 | Final Verdict |
|---|---|---|---|
| ≥ 75 | ELIGIBLE | UNDERVALUED | STRONG BUY |
| ≥ 65 | ELIGIBLE | UNDERVALUED / FAIR | BUY |
| ≥ 55 | ELIGIBLE | FAIR VALUE | HOLD / SIP |
| ≥ 45 | CAUTION | — | ACCUMULATE SLOWLY |
| — | — | OVERVALUED + DOWNTREND | PARTIAL SELL / WAIT |
| < 45 or AVOID | — | — | AVOID / EXIT |

Each verdict includes a **Why** statement, **Primary Risk**, and **Watch For** triggers — all generated from the underlying scores.

---

## API Endpoints

| Endpoint | Description |
|---|---|
| `GET /` | Web UI |
| `GET /api/search?q=<query>` | Search Nifty 50 stocks by ticker or name |
| `GET /api/stock/<ticker>` | Full stock data — price history, fundamentals, charts |
| `GET /api/analyze/<ticker>` | Run 3-layer analysis and return scored result |

### Example

```bash
curl http://localhost:5000/api/analyze/TCS.NS
```

```json
{
  "ok": true,
  "data": {
    "stock": { "name": "Tata Consultancy Services", "sector": "IT", ... },
    "layer1": { "total": 10, "max": 13, "score_pct": 76.9, "verdict": "ELIGIBLE", ... },
    "layer2": { "total": 6,  "max": 9,  "score_pct": 66.7, "verdict": "FAIR VALUE", ... },
    "layer3": { "total": 7,  "max": 11, "score_pct": 63.6, "verdict": "UPTREND", ... },
    "verdict": { "composite": 70.2, "final": "BUY", "horizon": "MEDIUM-TERM (6–18 months)" },
    "text": { "why": "...", "risk": "...", "watch": "..." }
  }
}
```

---

## Data Source

All data is fetched live from **Yahoo Finance** via the `yfinance` library. Sector P/E and EV/EBITDA benchmarks are hardcoded from NSE medians (April 2026) and refreshed manually in [analyzer.py](analyzer.py).

---

## Dependencies

| Package | Purpose |
|---|---|
| `flask` | Web server |
| `yfinance` | Yahoo Finance data |
| `pandas` | Data manipulation |
| `openpyxl` | Excel export (stocklens.py) |

---

## Disclaimer

This tool is for **educational and research purposes only**. It is not financial advice. Always do your own due diligence before making investment decisions.
