from flask import Flask, render_template, jsonify, request
import yfinance as yf
import pandas as pd
import sqlite3, os, math
from datetime import datetime

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "stocks.db")

# ── Nifty 50 ───────────────────────────────────────────────────────────────────
NIFTY50 = [
    ("ADANIENT.NS",   "Adani Enterprises",           "Metals & Mining"),
    ("ADANIPORTS.NS", "Adani Ports & SEZ",            "Industrials"),
    ("APOLLOHOSP.NS", "Apollo Hospitals",             "Healthcare"),
    ("ASIANPAINT.NS", "Asian Paints",                 "Consumer Goods"),
    ("AXISBANK.NS",   "Axis Bank",                    "Banking"),
    ("BAJAJ-AUTO.NS", "Bajaj Auto",                   "Automobile"),
    ("BAJFINANCE.NS", "Bajaj Finance",                "NBFC"),
    ("BAJAJFINSV.NS", "Bajaj Finserv",                "Financial Services"),
    ("BPCL.NS",       "Bharat Petroleum",             "Oil & Gas"),
    ("BHARTIARTL.NS", "Bharti Airtel",                "Telecom"),
    ("BRITANNIA.NS",  "Britannia Industries",         "FMCG"),
    ("CIPLA.NS",      "Cipla",                        "Pharma"),
    ("COALINDIA.NS",  "Coal India",                   "Mining"),
    ("DIVISLAB.NS",   "Divi's Laboratories",          "Pharma"),
    ("DRREDDY.NS",    "Dr. Reddy's Laboratories",     "Pharma"),
    ("EICHERMOT.NS",  "Eicher Motors",                "Automobile"),
    ("GRASIM.NS",     "Grasim Industries",            "Cement"),
    ("HCLTECH.NS",    "HCL Technologies",             "IT"),
    ("HDFCBANK.NS",   "HDFC Bank",                    "Banking"),
    ("HDFCLIFE.NS",   "HDFC Life Insurance",          "Insurance"),
    ("HEROMOTOCO.NS", "Hero MotoCorp",                "Automobile"),
    ("HINDALCO.NS",   "Hindalco Industries",          "Metals"),
    ("HINDUNILVR.NS", "Hindustan Unilever",           "FMCG"),
    ("ICICIBANK.NS",  "ICICI Bank",                   "Banking"),
    ("ITC.NS",        "ITC",                          "FMCG"),
    ("INDUSINDBK.NS", "IndusInd Bank",                "Banking"),
    ("INFY.NS",       "Infosys",                      "IT"),
    ("JSWSTEEL.NS",   "JSW Steel",                    "Metals"),
    ("KOTAKBANK.NS",  "Kotak Mahindra Bank",          "Banking"),
    ("LT.NS",         "Larsen & Toubro",              "Industrials"),
    ("LTIM.NS",       "LTIMindtree",                  "IT"),
    ("M&M.NS",        "Mahindra & Mahindra",          "Automobile"),
    ("MARUTI.NS",     "Maruti Suzuki",                "Automobile"),
    ("NESTLEIND.NS",  "Nestle India",                 "FMCG"),
    ("NTPC.NS",       "NTPC",                         "Power"),
    ("ONGC.NS",       "ONGC",                         "Oil & Gas"),
    ("POWERGRID.NS",  "Power Grid Corporation",       "Power"),
    ("RELIANCE.NS",   "Reliance Industries",          "Oil & Gas"),
    ("SBILIFE.NS",    "SBI Life Insurance",           "Insurance"),
    ("SBIN.NS",       "State Bank of India",          "Banking"),
    ("SUNPHARMA.NS",  "Sun Pharmaceutical",           "Pharma"),
    ("TCS.NS",        "Tata Consultancy Services",    "IT"),
    ("TATACONSUM.NS", "Tata Consumer Products",       "FMCG"),
    ("TATAMOTORS.NS", "Tata Motors",                  "Automobile"),
    ("TATASTEEL.NS",  "Tata Steel",                   "Metals"),
    ("TECHM.NS",      "Tech Mahindra",                "IT"),
    ("TITAN.NS",      "Titan Company",                "Consumer Goods"),
    ("ULTRACEMCO.NS", "UltraTech Cement",             "Cement"),
    ("WIPRO.NS",      "Wipro",                        "IT"),
    ("SHRIRAMFIN.NS", "Shriram Finance",              "NBFC"),
]

def init_db():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS nifty50
                   (ticker TEXT PRIMARY KEY, name TEXT NOT NULL, sector TEXT NOT NULL)""")
    cur.executemany("INSERT OR IGNORE INTO nifty50 VALUES (?,?,?)", NIFTY50)
    con.commit(); con.close()

init_db()

# ── Helpers ────────────────────────────────────────────────────────────────────
def safe(v):
    if v is None: return None
    try:
        f = float(v)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except: return None

def fmt_cr(v):
    """Rupees → Crore string"""
    v = safe(v)
    if v is None: return "—"
    cr = v / 1e7
    if abs(cr) >= 1e5: return f"₹{cr/1e5:.2f} L Cr"
    if abs(cr) >= 1e3: return f"₹{cr/1e3:.2f} K Cr"
    return f"₹{cr:.2f} Cr"

def fmt_pct(v):
    v = safe(v)
    return None if v is None else round(v * 100, 2)

def fmt_n(v, d=2):
    v = safe(v)
    return None if v is None else round(v, d)

def series_clean(index_arr, val_arr):
    out = []
    for ts, v in zip(index_arr, val_arr):
        if v is None or (isinstance(v, float) and math.isnan(v)): continue
        out.append({"x": int(ts.timestamp() * 1000), "y": round(v, 2)})
    return out

# ── Routes ─────────────────────────────────────────────────────────────────────
@app.route("/")
def index(): return render_template("index.html")

@app.route("/api/search")
def search():
    q = request.args.get("q", "").strip().upper()
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    if q:
        cur.execute("SELECT ticker,name,sector FROM nifty50 WHERE ticker LIKE ? OR UPPER(name) LIKE ? LIMIT 10",
                    (f"%{q}%", f"%{q}%"))
    else:
        cur.execute("SELECT ticker,name,sector FROM nifty50 LIMIT 10")
    rows = [{"ticker":r[0],"name":r[1],"sector":r[2]} for r in cur.fetchall()]
    con.close()
    return jsonify(rows)

@app.route("/api/stock/<path:ticker>")
def stock_api(ticker):
    try:
        s    = yf.Ticker(ticker)
        info = s.info

        # ── 5-year price history ───────────────────────────────────────────────
        hist = s.history(period="5y")
        if hist.empty:
            return jsonify({"ok": False, "error": "No price data found"}), 404
        if hist.index.tz is not None:
            hist.index = hist.index.tz_convert(None)

        # Moving averages
        hist["20DMA"]  = hist["Close"].rolling(20).mean()
        hist["50DMA"]  = hist["Close"].rolling(50).mean()
        hist["200DMA"] = hist["Close"].rolling(200).mean()

        candles, volumes = [], []
        for ts, row in hist.iterrows():
            ms = int(ts.timestamp() * 1000)
            candles.append({"x": ms, "y": [round(row["Open"],2), round(row["High"],2),
                                            round(row["Low"],2),  round(row["Close"],2)]})
            volumes.append({"x": ms, "y": int(row["Volume"])})

        dma20  = series_clean(hist.index, hist["20DMA"])
        dma50  = series_clean(hist.index, hist["50DMA"])
        dma200 = series_clean(hist.index, hist["200DMA"])

        # ── Intraday: 1D (15-min) and 1W (1-hour) ─────────────────────────────
        candles_1d, volumes_1d, candles_1w, volumes_1w = [], [], [], []
        try:
            h1d = s.history(period="1d", interval="15m")
            if not h1d.empty:
                h1d = h1d.dropna(subset=["Open", "High", "Low", "Close"])
                if h1d.index.tz is not None:
                    h1d.index = h1d.index.tz_convert(None)
                for ts, row in h1d.iterrows():
                    o, h, l, c = safe(row["Open"]), safe(row["High"]), safe(row["Low"]), safe(row["Close"])
                    if None in (o, h, l, c):
                        continue
                    ms = int(ts.timestamp() * 1000)
                    candles_1d.append({"x": ms, "y": [o, h, l, c]})
                    v = safe(row["Volume"])
                    volumes_1d.append({"x": ms, "y": int(v) if v is not None else 0})
        except Exception:
            pass
        try:
            h1w = s.history(period="5d", interval="1h")
            if not h1w.empty:
                h1w = h1w.dropna(subset=["Open", "High", "Low", "Close"])
                if h1w.index.tz is not None:
                    h1w.index = h1w.index.tz_convert(None)
                for ts, row in h1w.iterrows():
                    o, h, l, c = safe(row["Open"]), safe(row["High"]), safe(row["Low"]), safe(row["Close"])
                    if None in (o, h, l, c):
                        continue
                    ms = int(ts.timestamp() * 1000)
                    candles_1w.append({"x": ms, "y": [o, h, l, c]})
                    v = safe(row["Volume"])
                    volumes_1w.append({"x": ms, "y": int(v) if v is not None else 0})
        except Exception:
            pass

        # ── Quarterly financials ───────────────────────────────────────────────
        quarterly = []
        try:
            qf = s.quarterly_financials
            if qf is not None and not qf.empty:
                rev_key  = next((k for k in ["Total Revenue","Revenue"] if k in qf.index), None)
                ni_key   = next((k for k in ["Net Income","Net Income Common Stockholders"] if k in qf.index), None)
                op_key   = next((k for k in ["Operating Income","EBIT","Normalized EBITDA","EBITDA"] if k in qf.index), None)
                eps_key  = next((k for k in ["Basic EPS","Diluted EPS"] if k in qf.index), None)

                for col in list(qf.columns)[:8]:
                    rev = safe(qf.loc[rev_key, col]) if rev_key else None
                    ni  = safe(qf.loc[ni_key,  col]) if ni_key  else None
                    op  = safe(qf.loc[op_key,  col]) if op_key  else None
                    eps = safe(qf.loc[eps_key, col]) if eps_key else None
                    opm = round(op / rev * 100, 1) if (op and rev) else None
                    npm = round(ni / rev * 100, 1) if (ni and rev) else None
                    quarterly.append({
                        "period":    col.strftime("%b '%y"),
                        "revenue":   round(rev/1e7, 2) if rev else None,
                        "op_profit": round(op/1e7,  2) if op  else None,
                        "net_profit":round(ni/1e7,  2) if ni  else None,
                        "opm_pct":   opm,
                        "npm_pct":   npm,
                        "eps":       round(eps, 2) if eps else None,
                    })
                quarterly.reverse()
        except Exception:
            pass

        # ── Peers from same sector ─────────────────────────────────────────────
        peers = []
        try:
            sector = info.get("sector") or ""
            con = sqlite3.connect(DB_PATH)
            cur = con.cursor()
            # Match sector roughly from our DB
            cur.execute("SELECT ticker,name FROM nifty50 WHERE ticker!=? LIMIT 5", (ticker,))
            peers = [{"ticker": r[0], "name": r[1]} for r in cur.fetchall()]
            con.close()
        except Exception:
            pass

        # ── Key info ───────────────────────────────────────────────────────────
        cur_price  = safe(info.get("currentPrice") or info.get("regularMarketPrice"))
        prev_close = safe(info.get("previousClose"))
        change_pct = round((cur_price - prev_close) / prev_close * 100, 2) \
                     if cur_price and prev_close else None
        w52h = safe(info.get("fiftyTwoWeekHigh"))
        w52l = safe(info.get("fiftyTwoWeekLow"))
        w52_pos = round((cur_price - w52l) / (w52h - w52l) * 100) \
                  if cur_price and w52h and w52l and (w52h != w52l) else None

        payload = {
            "name":       info.get("longName") or info.get("shortName") or ticker,
            "ticker":     ticker,
            "exchange":   "NSE" if ticker.endswith(".NS") else ("BSE" if ticker.endswith(".BO") else ""),
            "sector":     info.get("sector", "—"),
            "industry":   info.get("industry", "—"),
            "about":      info.get("longBusinessSummary", ""),
            "website":    info.get("website", ""),
            "price":      cur_price,
            "change_pct": change_pct,
            "week52_high": w52h,
            "week52_low":  w52l,
            "week52_pos":  w52_pos,

            # Top ratios strip
            "ratios": [
                {"label": "Market Cap",     "value": fmt_cr(info.get("marketCap")),                 "hint": ""},
                {"label": "Current Price",  "value": f"₹{cur_price:,.2f}" if cur_price else "—",    "hint": ""},
                {"label": "52W High / Low", "value": f"₹{w52h:,.0f} / ₹{w52l:,.0f}" if w52h and w52l else "—", "hint": ""},
                {"label": "Stock P/E",      "value": fmt_n(info.get("trailingPE")),                 "hint": "Trailing"},
                {"label": "Book Value",     "value": fmt_n(info.get("bookValue")),                  "hint": "₹/share"},
                {"label": "Div. Yield",     "value": f"{fmt_pct(info.get('dividendYield'))}%" if fmt_pct(info.get('dividendYield')) else "—", "hint": ""},
                {"label": "ROCE",           "value": f"{fmt_pct(info.get('returnOnAssets'))}%" if fmt_pct(info.get('returnOnAssets')) else "—", "hint": "Approx"},
                {"label": "ROE",            "value": f"{fmt_pct(info.get('returnOnEquity'))}%" if fmt_pct(info.get('returnOnEquity')) else "—", "hint": ""},
            ],

            # All metric sections
            "metrics": {
                "Valuation": [
                    {"label": "P/E Ratio",      "value": fmt_n(info.get("trailingPE")),            "pct": False},
                    {"label": "Forward P/E",    "value": fmt_n(info.get("forwardPE")),             "pct": False},
                    {"label": "PEG Ratio",      "value": fmt_n(info.get("pegRatio")),              "pct": False},
                    {"label": "Price / Book",   "value": fmt_n(info.get("priceToBook")),           "pct": False},
                    {"label": "EV / EBITDA",    "value": fmt_n(info.get("enterpriseToEbitda")),    "pct": False},
                    {"label": "EV / Revenue",   "value": fmt_n(info.get("enterpriseToRevenue")),   "pct": False},
                    {"label": "Market Cap",     "value": fmt_cr(info.get("marketCap")),            "pct": False},
                    {"label": "Enterprise Val", "value": fmt_cr(info.get("enterpriseValue")),      "pct": False},
                ],
                "Profitability": [
                    {"label": "ROE",            "value": fmt_pct(info.get("returnOnEquity")),      "pct": True},
                    {"label": "ROA",            "value": fmt_pct(info.get("returnOnAssets")),      "pct": True},
                    {"label": "Net Margin",     "value": fmt_pct(info.get("profitMargins")),       "pct": True},
                    {"label": "Gross Margin",   "value": fmt_pct(info.get("grossMargins")),        "pct": True},
                    {"label": "Oper. Margin",   "value": fmt_pct(info.get("operatingMargins")),    "pct": True},
                    {"label": "EBITDA",         "value": fmt_cr(info.get("ebitda")),               "pct": False},
                    {"label": "Net Income",     "value": fmt_cr(info.get("netIncomeToCommon")),    "pct": False},
                    {"label": "Revenue (TTM)",  "value": fmt_cr(info.get("totalRevenue")),         "pct": False},
                ],
                "Growth": [
                    {"label": "Revenue Growth", "value": fmt_pct(info.get("revenueGrowth")),       "pct": True},
                    {"label": "Earn. Growth",   "value": fmt_pct(info.get("earningsGrowth")),      "pct": True},
                    {"label": "EPS (TTM)",      "value": fmt_n(info.get("trailingEps")),           "pct": False},
                    {"label": "Forward EPS",    "value": fmt_n(info.get("forwardEps")),            "pct": False},
                    {"label": "Earn. Qtr Grw.", "value": fmt_pct(info.get("earningsQuarterlyGrowth")), "pct": True},
                    {"label": "Rev. Per Share", "value": fmt_n(info.get("revenuePerShare")),       "pct": False},
                    {"label": "Total Revenue",  "value": fmt_cr(info.get("totalRevenue")),         "pct": False},
                    {"label": "Gross Profits",  "value": fmt_cr(info.get("grossProfits")),         "pct": False},
                ],
                "Solvency": [
                    {"label": "Debt / Equity",  "value": fmt_n(info.get("debtToEquity")),          "pct": False},
                    {"label": "Current Ratio",  "value": fmt_n(info.get("currentRatio")),          "pct": False},
                    {"label": "Quick Ratio",    "value": fmt_n(info.get("quickRatio")),            "pct": False},
                    {"label": "Total Debt",     "value": fmt_cr(info.get("totalDebt")),            "pct": False},
                    {"label": "Total Cash",     "value": fmt_cr(info.get("totalCash")),            "pct": False},
                    {"label": "Free Cash Flow", "value": fmt_cr(info.get("freeCashflow")),         "pct": False},
                    {"label": "Oper. Cash Flow","value": fmt_cr(info.get("operatingCashflow")),    "pct": False},
                    {"label": "Cash/Share",     "value": fmt_n(info.get("totalCashPerShare")),     "pct": False},
                ],
                "Dividends": [
                    {"label": "Div. Yield",     "value": fmt_pct(info.get("dividendYield")),       "pct": True},
                    {"label": "Payout Ratio",   "value": fmt_pct(info.get("payoutRatio")),         "pct": True},
                    {"label": "Div. Rate",      "value": fmt_n(info.get("dividendRate")),          "pct": False},
                    {"label": "Ex-Div Date",    "value": str(info.get("exDividendDate","—")),      "pct": False},
                    {"label": "Beta",           "value": fmt_n(info.get("beta")),                  "pct": False},
                    {"label": "Shares Out.",    "value": fmt_cr(info.get("sharesOutstanding")),    "pct": False},
                    {"label": "Promoter Hold.", "value": fmt_pct(info.get("heldPercentInsiders")), "pct": True},
                    {"label": "Inst. Holding",  "value": fmt_pct(info.get("heldPercentInstitutions")), "pct": True},
                ],
            },
            "candles":    candles,
            "volumes":    volumes,
            "dma20":      dma20,
            "dma50":      dma50,
            "dma200":     dma200,
            "candles_1d": candles_1d,
            "volumes_1d": volumes_1d,
            "candles_1w": candles_1w,
            "volumes_1w": volumes_1w,
            "quarterly":  quarterly,
            "peers":      peers,
        }
        return jsonify({"ok": True, "data": payload})

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/analyze/<path:ticker>")
def analyze_route(ticker):
    try:
        from analyzer import run_analysis
        s    = yf.Ticker(ticker)
        info = s.info

        # 1-year history for RSI + DMA calculation
        hist = s.history(period="1y")
        if hist.empty:
            return jsonify({"ok": False, "error": "No price history found"}), 404
        if hist.index.tz is not None:
            hist.index = hist.index.tz_convert(None)
        close = hist["Close"]

        # ── RSI-14 ─────────────────────────────────────────────────────────────
        delta = close.diff()
        gain  = delta.clip(lower=0).rolling(14).mean()
        loss  = (-delta.clip(upper=0)).rolling(14).mean()
        rs    = gain / loss
        rsi14 = float((100 - 100 / (1 + rs)).iloc[-1])

        # ── DMAs ───────────────────────────────────────────────────────────────
        dma20  = float(close.rolling(20).mean().iloc[-1])
        dma50  = float(close.rolling(50).mean().iloc[-1])
        dma200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else None
        price  = float(close.iloc[-1])

        # ── Volume ─────────────────────────────────────────────────────────────
        vol_today = int(hist["Volume"].iloc[-1])
        vol_avg30 = float(hist["Volume"].tail(30).mean())

        # ── Trend structure ────────────────────────────────────────────────────
        if dma200 and price > dma50 > dma200:
            trend = "uptrend"
        elif dma200 and price < dma50 < dma200:
            trend = "downtrend"
        else:
            trend = "sideways"

        # ── Build inputs ───────────────────────────────────────────────────────
        stock_info = {
            "name":     info.get("longName") or info.get("shortName") or ticker,
            "ticker":   ticker,
            "sector":   info.get("sector", ""),
            "industry": info.get("industry", ""),
        }

        def pct(key):
            v = safe(info.get(key))
            return round(v * 100, 2) if v else None

        l1_data = {
            "roe_pct":               pct("returnOnEquity"),
            "roce_pct":              pct("returnOnAssets"),   # best proxy in yfinance
            "revenue_growth_yoy_pct":pct("revenueGrowth"),
            "debt_to_equity":        safe(info.get("debtToEquity")),
            "operating_cash_flow":   safe(info.get("operatingCashflow")),
            "net_cash_flow":         safe(info.get("freeCashflow")),
            "eps_growth_yoy_pct":    pct("earningsGrowth"),
            "net_profit_margin_pct": pct("profitMargins"),
        }

        l2_data = {
            "pe_ratio":           safe(info.get("trailingPE")),
            "industry_pe_avg":    None,   # auto-detected from sector in analyzer
            "ev_ebitda":          safe(info.get("enterpriseToEbitda")),
            "industry_ev_ebitda_avg": None,
            "peg_ratio":          safe(info.get("pegRatio")),
            "price_to_book":      safe(info.get("priceToBook")),
            "dividend_yield_pct": pct("dividendYield"),
        }

        l3_data = {
            "current_price":   price,
            "dma_20":          dma20,
            "dma_50":          dma50,
            "dma_200":         dma200,
            "volume_today":    vol_today,
            "volume_avg_30d":  vol_avg30,
            "week_52_high":    safe(info.get("fiftyTwoWeekHigh")),
            "week_52_low":     safe(info.get("fiftyTwoWeekLow")),
            "trend_structure": trend,
            "rsi_14":          rsi14,
        }

        result = run_analysis(stock_info, l1_data, l2_data, l3_data)
        return jsonify({"ok": True, "data": result})

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
