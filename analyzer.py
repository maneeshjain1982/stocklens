"""
StockLens — 3-Layer Investment Analysis Engine
Indian Equity Market Context (NSE/BSE)
"""

import math

# ── Industry P/E benchmarks (NSE median, Apr 2026) ────────────────────────────
INDUSTRY_PE = {
    "Banking": 15.0, "IT": 28.0, "Pharma": 27.0,
    "FMCG": 50.0, "Automobile": 22.0, "Oil & Gas": 11.0,
    "Metals": 13.0, "Metals & Mining": 12.0, "Cement": 27.0,
    "Power": 16.0, "Telecom": 35.0, "NBFC": 22.0,
    "Financial Services": 20.0, "Insurance": 40.0,
    "Healthcare": 30.0, "Consumer Goods": 45.0,
    "Industrials": 20.0, "Mining": 12.0, "default": 22.0,
}
INDUSTRY_EV_EBITDA = {
    "Banking": 12.0, "IT": 20.0, "Pharma": 19.0,
    "FMCG": 32.0, "Automobile": 14.0, "Oil & Gas": 7.0,
    "Metals": 8.0, "Metals & Mining": 8.0, "Cement": 17.0,
    "Power": 12.0, "Telecom": 12.0, "NBFC": 15.0,
    "Financial Services": 15.0, "Insurance": 20.0,
    "Healthcare": 20.0, "Consumer Goods": 32.0,
    "Industrials": 15.0, "Mining": 8.0, "default": 15.0,
}

def _get_benchmark(table: dict, sector: str) -> float:
    s = (sector or "").lower()
    for k, v in table.items():
        if k.lower() in s or s in k.lower():
            return v
    return table["default"]

def _safe(v):
    if v is None: return None
    try:
        f = float(v)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except:
        return None

# ══════════════════════════════════════════════════════════════════════════════
# LAYER 1 — Business Quality  (max 13 pts)
# ══════════════════════════════════════════════════════════════════════════════
def _score_layer1(d: dict) -> dict:
    items, total, available = [], 0, 0

    def add(metric, raw_val, max_pts, pts, label, fmt_val, threshold, context=""):
        nonlocal total, available
        total += pts; available += max_pts
        items.append({"metric": metric, "value": fmt_val, "pts": pts,
                       "max": max_pts, "label": label, "threshold": threshold,
                       "context": context})

    roe  = _safe(d.get("roe_pct"))
    roce = _safe(d.get("roce_pct"))
    revg = _safe(d.get("revenue_growth_yoy_pct"))
    de   = _safe(d.get("debt_to_equity"))
    ocf  = _safe(d.get("operating_cash_flow"))
    epsg = _safe(d.get("eps_growth_yoy_pct"))
    npm  = _safe(d.get("net_profit_margin_pct"))

    if roe is not None:
        if roe > 20:    p=2; lb="Strong"
        elif roe >= 15: p=1; lb="Good"
        else:           p=0; lb="Weak"
        add("ROE", roe, 2, p, lb, f"{roe:.1f}%",
            ">20% Strong · 15–20% Good · <15% Weak",
            "Nifty 50 avg ROE ~14–16%; >20% = top quartile capital efficiency")

    if roce is not None:
        if roce > 20:    p=2; lb="Strong"
        elif roce >= 15: p=1; lb="Good"
        else:            p=0; lb="Weak"
        add("ROCE", roce, 2, p, lb, f"{roce:.1f}%",
            ">20% Strong · 15–20% Good · <15% Weak",
            "ROCE >20% indicates cost of capital is well-covered; key for capex-heavy Indian sectors")

    if revg is not None:
        if revg > 15:    p=2; lb="Strong"
        elif revg >= 10: p=1; lb="Good"
        else:            p=0; lb="Weak"
        add("Revenue Growth YoY", revg, 2, p, lb, f"{revg:.1f}%",
            ">15% Strong · 10–15% Good · <10% Weak",
            "India nominal GDP growth ~10–11%; >15% = market share gain or pricing power")

    if de is not None:
        if de < 0.5:    p=2; lb="Strong (Low Leverage)"
        elif de <= 1.0: p=1; lb="Acceptable"
        else:           p=0; lb="Risky (High Leverage)"
        add("Debt / Equity", de, 2, p, lb, f"{de:.2f}×",
            "<0.5 Strong · 0.5–1.0 Acceptable · >1.0 Risky",
            "In rising rate environment, high D/E increases refinancing risk for Indian corporates")

    if ocf is not None:
        p = 1 if ocf > 0 else 0; lb = "Positive" if ocf > 0 else "Negative"
        add("Operating Cash Flow", ocf, 1, p, lb,
            f"₹{ocf/1e7:.1f} Cr", "Positive = 1pt · Negative = 0pt",
            "Positive OCF confirms earnings quality; negative OCF with positive PAT = red flag in Indian accounting")

    if epsg is not None:
        if epsg > 15:   p=2; lb="Strong"
        elif epsg >= 5: p=1; lb="Moderate"
        else:           p=0; lb="Weak"
        add("EPS Growth YoY", epsg, 2, p, lb, f"{epsg:.1f}%",
            ">15% Strong · 5–15% Moderate · <5% Weak",
            "Consistent EPS growth is the primary valuation driver in BSE/NSE large-cap stocks")

    if npm is not None:
        if npm > 15:   p=2; lb="Strong"
        elif npm >= 8: p=1; lb="Good"
        else:          p=0; lb="Weak"
        add("Net Profit Margin", npm, 2, p, lb, f"{npm:.1f}%",
            ">15% Strong · 8–15% Good · <8% Weak",
            "Indian IT/Pharma averages 18–22%; FMCG 12–15%; cyclicals often <8%")

    score_pct = round(total / available * 100, 1) if available > 0 else 0

    if score_pct >= 75:   verdict="ELIGIBLE";   emoji="✅"
    elif score_pct >= 50: verdict="CAUTION";    emoji="⚠️"
    else:                 verdict="AVOID";      emoji="❌"

    return {"total": total, "max": available, "score_pct": score_pct,
            "verdict": verdict, "emoji": emoji, "items": items}


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 2 — Valuation  (max 9 pts)
# ══════════════════════════════════════════════════════════════════════════════
def _score_layer2(d: dict, sector: str) -> dict:
    items, total, available = [], 0, 0

    def add(metric, raw_val, max_pts, pts, label, fmt_val, threshold, context=""):
        nonlocal total, available
        total += pts; available += max_pts
        items.append({"metric": metric, "value": fmt_val, "pts": pts,
                       "max": max_pts, "label": label, "threshold": threshold,
                       "context": context})

    pe     = _safe(d.get("pe_ratio"))
    ind_pe = _safe(d.get("industry_pe_avg")) or _get_benchmark(INDUSTRY_PE, sector)
    ev_eb  = _safe(d.get("ev_ebitda"))
    ind_ev = _safe(d.get("industry_ev_ebitda_avg")) or _get_benchmark(INDUSTRY_EV_EBITDA, sector)
    peg    = _safe(d.get("peg_ratio"))
    pb     = _safe(d.get("price_to_book"))
    divy   = _safe(d.get("dividend_yield_pct"))

    if pe is not None:
        ratio = pe / ind_pe
        if ratio < 0.75:    p=2; lb="Undervalued"
        elif ratio <= 1.10: p=1; lb="Fair"
        else:               p=0; lb="Overvalued"
        add("P/E vs Industry", pe, 2, p, lb,
            f"{pe:.1f}× (Industry: {ind_pe:.1f}×, Ratio: {ratio:.2f}×)",
            "<0.75× Industry = Undervalued · 0.75–1.1× = Fair · >1.1× = Overvalued",
            f"Sector P/E benchmark {ind_pe:.0f}× based on NSE {sector} median")

    if ev_eb is not None:
        ratio = ev_eb / ind_ev
        if ratio < 0.75:    p=2; lb="Undervalued"
        elif ratio <= 1.10: p=1; lb="Fair"
        else:               p=0; lb="Overvalued"
        add("EV/EBITDA vs Industry", ev_eb, 2, p, lb,
            f"{ev_eb:.1f}× (Industry: {ind_ev:.1f}×, Ratio: {ratio:.2f}×)",
            "<0.75× Industry = Undervalued · 0.75–1.1× = Fair · >1.1× = Overvalued",
            "EV/EBITDA strips out capital structure differences; useful for cross-sector comparison")

    if peg is not None:
        if peg < 1.0:    p=2; lb="Attractive"
        elif peg <= 1.5: p=1; lb="Reasonable"
        else:            p=0; lb="Expensive"
        add("PEG Ratio", peg, 2, p, lb, f"{peg:.2f}",
            "<1 Attractive · 1–1.5 Reasonable · >1.5 Expensive",
            "PEG <1 suggests growth not priced in; Nifty 50 avg PEG ~1.4–1.8×")

    if pb is not None:
        if pb < 1.5:   p=2; lb="Value"
        elif pb <= 3:  p=1; lb="Fair"
        else:          p=0; lb="Stretched"
        add("Price / Book", pb, 2, p, lb, f"{pb:.2f}×",
            "<1.5 Value · 1.5–3 Fair · >3 Stretched",
            "Indian FMCG/consumer typically trade at 8–12× P/B; PSU banks often <1×")

    if divy is not None:
        p = 1 if divy > 2.0 else 0; lb = "Attractive Yield" if divy > 2.0 else "Below 2% threshold"
        add("Dividend Yield", divy, 1, p, lb, f"{divy:.2f}%",
            ">2% = Bonus point",
            "SEBI mandates Nifty 50 dividend consistency; >2% yield provides downside cushion")

    score_pct = round(total / available * 100, 1) if available > 0 else 0
    if score_pct >= 70:   verdict="UNDERVALUED"; emoji="🟢"
    elif score_pct >= 45: verdict="FAIR VALUE";  emoji="🟡"
    else:                 verdict="OVERVALUED";  emoji="🔴"

    return {"total": total, "max": available, "score_pct": score_pct,
            "verdict": verdict, "emoji": emoji, "items": items,
            "ind_pe_used": ind_pe, "ind_ev_used": ind_ev}


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 3 — Trend Timing  (max 11 pts)
# ══════════════════════════════════════════════════════════════════════════════
def _score_layer3(d: dict) -> dict:
    items, total, available = [], 0, 0

    def add(metric, raw_val, max_pts, pts, label, fmt_val, threshold, context=""):
        nonlocal total, available
        total += pts; available += max_pts
        items.append({"metric": metric, "value": fmt_val, "pts": pts,
                       "max": max_pts, "label": label, "threshold": threshold,
                       "context": context})

    price  = _safe(d.get("current_price"))
    dma20  = _safe(d.get("dma_20"))
    dma50  = _safe(d.get("dma_50"))
    dma200 = _safe(d.get("dma_200"))
    vol_t  = _safe(d.get("volume_today"))
    vol_a  = _safe(d.get("volume_avg_30d"))
    w52h   = _safe(d.get("week_52_high"))
    w52l   = _safe(d.get("week_52_low"))
    trend  = (d.get("trend_structure") or "sideways").lower()
    rsi    = _safe(d.get("rsi_14"))

    if price is not None and dma20 is not None:
        diff = (price - dma20) / dma20 * 100
        p = 1 if price > dma20 else 0; lb = "Above 20 DMA" if p else "Below 20 DMA"
        add("Price vs 20 DMA", price, 1, p, lb,
            f"₹{price:.2f} vs ₹{dma20:.2f} ({diff:+.1f}%)",
            "Above = 1pt · Below = 0pt",
            "20 DMA breach signals short-term momentum shift; key entry/exit level for swing traders")

    if price is not None and dma50 is not None:
        diff = (price - dma50) / dma50 * 100
        p = 1 if price > dma50 else 0; lb = "Above 50 DMA" if p else "Below 50 DMA"
        add("Price vs 50 DMA", price, 1, p, lb,
            f"₹{price:.2f} vs ₹{dma50:.2f} ({diff:+.1f}%)",
            "Above = 1pt · Below = 0pt",
            "50 DMA is the medium-term trend separator; FII algorithmic systems widely track this")

    if price is not None and dma200 is not None:
        diff = (price - dma200) / dma200 * 100
        p = 1 if price > dma200 else 0; lb = "Above 200 DMA" if p else "Below 200 DMA"
        add("Price vs 200 DMA", price, 1, p, lb,
            f"₹{price:.2f} vs ₹{dma200:.2f} ({diff:+.1f}%)",
            "Above = 1pt · Below = 0pt",
            "200 DMA = the 'bull/bear market dividing line'; crossing it triggers institutional re-rating")

    if "up" in trend:     p=2; lb="Uptrend"
    elif "side" in trend: p=1; lb="Sideways / Consolidation"
    else:                 p=0; lb="Downtrend"
    add("Trend Structure", trend, 2, p, lb, trend.title(),
        "Uptrend = 2pt · Sideways = 1pt · Downtrend = 0pt",
        "Defined by 20DMA > 50DMA > 200DMA alignment; India market uptrend since 2020 lows structurally intact")

    if vol_t is not None and vol_a is not None and vol_a > 0:
        vr = vol_t / vol_a * 100
        if vr > 120:    p=2; lb="Strong Interest"
        elif vr >= 80:  p=1; lb="Normal Activity"
        else:           p=0; lb="Weak / Drying Up"
        add("Volume vs 30D Avg", vol_t, 2, p, lb,
            f"{vr:.0f}% of avg ({vol_t/1e5:.1f}L today vs {vol_a/1e5:.1f}L avg)",
            ">120% Strong · 80–120% Normal · <80% Weak",
            "Volume confirms price moves; high volume breakouts have ~70% follow-through in NSE Nifty50 studies")

    if rsi is not None:
        if 40 <= rsi <= 65:              p=2; lb="Healthy Zone"
        elif (30 <= rsi < 40) or (65 < rsi <= 75): p=1; lb="Borderline"
        else:                            p=0; lb="Extreme (Overbought/Oversold)"
        add("RSI (14-period)", rsi, 2, p, lb, f"{rsi:.1f}",
            "40–65 Healthy · 30–40/65–75 Borderline · <30/>75 Extreme",
            "RSI 50–60 in uptrending Nifty stocks historically precedes further outperformance")

    if price is not None and w52h is not None and w52l is not None and (w52h > w52l):
        pos = (price - w52l) / (w52h - w52l) * 100
        if pos <= 33:   p=2; lb="Oversold Opportunity"
        elif pos <= 67: p=1; lb="Mid-Range / Neutral"
        else:           p=0; lb="Extended / Near 52W High"
        add("52-Week Position", price, 2, p, lb,
            f"{pos:.0f}% of range (₹{w52l:.0f} – ₹{w52h:.0f})",
            "Lower 33% = 2pt · Mid 33% = 1pt · Upper 33% = 0pt",
            "Stocks in lower 52W range with strong fundamentals have higher margin of safety on NSE")

    score_pct = round(total / available * 100, 1) if available > 0 else 0
    if score_pct >= 70:   verdict="UPTREND";   emoji="✅"
    elif score_pct >= 45: verdict="SIDEWAYS";  emoji="⏳"
    else:                 verdict="DOWNTREND"; emoji="❌"

    return {"total": total, "max": available, "score_pct": score_pct,
            "verdict": verdict, "emoji": emoji, "items": items}


# ══════════════════════════════════════════════════════════════════════════════
# COMPOSITE & FINAL VERDICT
# ══════════════════════════════════════════════════════════════════════════════
def _composite(l1, l2, l3) -> dict:
    comp = round(l1["score_pct"] * 0.40 + l2["score_pct"] * 0.35 + l3["score_pct"] * 0.25, 1)
    l1v  = l1["verdict"]
    l2v  = l2["verdict"]
    l3v  = l3["verdict"]

    if comp >= 75 and l1v == "ELIGIBLE" and l2v == "UNDERVALUED":
        final="STRONG BUY"; emoji="🚀"; color="#15803d"; horizon="MEDIUM to LONG-TERM (1–3 yrs)"
    elif comp >= 65 and l1v == "ELIGIBLE" and l2v in ("UNDERVALUED", "FAIR VALUE"):
        final="BUY";         emoji="✅"; color="#16a34a"; horizon="MEDIUM-TERM (6–18 months)"
    elif comp >= 55 and l1v == "ELIGIBLE" and l2v == "FAIR VALUE":
        final="HOLD / SIP";  emoji="🟡"; color="#ca8a04"; horizon="LONG-TERM SIP (3+ yrs)"
    elif comp >= 45 and l1v == "CAUTION":
        final="ACCUMULATE SLOWLY"; emoji="⚠️"; color="#d97706"; horizon="LONG-TERM with monitoring"
    elif l2v == "OVERVALUED" and l3v == "DOWNTREND":
        final="PARTIAL SELL / WAIT"; emoji="🔴"; color="#dc2626"; horizon="Exit on rallies"
    elif comp < 45 or l1v == "AVOID":
        final="AVOID / EXIT"; emoji="❌"; color="#dc2626"; horizon="N/A — wait for improvement"
    else:
        final="HOLD";        emoji="🟡"; color="#ca8a04"; horizon="MEDIUM-TERM with review"

    return {"composite": comp, "final": final, "emoji": emoji, "color": color, "horizon": horizon}


# ══════════════════════════════════════════════════════════════════════════════
# TEXT GENERATOR — Pros / Cons / Summary
# ══════════════════════════════════════════════════════════════════════════════
def _generate_text(stock, l1, l2, l3, verdict) -> dict:
    name    = stock.get("name", "")
    sector  = stock.get("sector", "")
    ticker  = stock.get("ticker", "")
    comp    = verdict["composite"]
    final   = verdict["final"]

    # ── Layer 1 bullets ───────────────────────────────────────────────────────
    l1_pros, l1_cons = [], []
    for it in l1["items"]:
        line = f"**{it['metric']}** at {it['value']} — {it['label']}. {it['context']}"
        if it["pts"] >= it["max"] * 0.75:  l1_pros.append(line)
        elif it["pts"] == 0:               l1_cons.append(line)
        else:
            if it["pts"] > 0: l1_pros.append(line)
            else:             l1_cons.append(line)
    if not l1_pros: l1_pros = ["Insufficient strong fundamental signals to list positives."]
    if not l1_cons: l1_cons = ["No major fundamental weaknesses identified."]

    # ── Layer 2 bullets ───────────────────────────────────────────────────────
    l2_pros, l2_cons = [], []
    if l2:
        for it in l2["items"]:
            line = f"**{it['metric']}** — {it['value']} · {it['label']}. {it['context']}"
            if it["pts"] >= it["max"]:   l2_pros.append(line)
            elif it["pts"] > 0:          l2_pros.append(line)
            else:                        l2_cons.append(line)
        if not l2_pros: l2_pros = ["No clear valuation advantage at current price levels."]
        if not l2_cons: l2_cons = ["No major valuation concerns identified."]
    else:
        l2_pros = ["Layer 2 skipped — L1 AVOID verdict prevents valuation analysis."]
        l2_cons = ["Cannot assess valuation when business quality fails baseline."]

    # ── Layer 3 bullets ───────────────────────────────────────────────────────
    l3_pros, l3_cons = [], []
    if l3:
        for it in l3["items"]:
            line = f"**{it['metric']}** — {it['value']} · {it['label']}. {it['context']}"
            if it["pts"] >= it["max"]:   l3_pros.append(line)
            elif it["pts"] > 0:          l3_pros.append(line)
            else:                        l3_cons.append(line)
        if not l3_pros: l3_pros = ["No significant technical strength signals."]
        if not l3_cons: l3_cons = ["No major technical concerns."]
    else:
        l3_pros = ["Layer 3 skipped — AVOID verdict in effect."]
        l3_cons = ["Technical analysis irrelevant when fundamentals fail."]

    # ── Why / Risk / Watch For ────────────────────────────────────────────────
    l1s = l1["score_pct"]; l2s = l2["score_pct"] if l2 else 0; l3s = l3["score_pct"] if l3 else 0
    l1v = l1["verdict"]; l2v = (l2 or {}).get("verdict","N/A"); l3v = (l3 or {}).get("verdict","N/A")

    # WHY statement
    if "STRONG BUY" in final:
        why = (f"{name} ({ticker}) scores {comp}/100 composite — driven by strong business quality "
               f"({l1s}%, {l1v}), attractive valuation ({l2s}%, {l2v}), and favorable technicals "
               f"({l3s}%, {l3v}). The convergence of all three layers in the {sector} sector creates "
               f"a high-conviction entry point for long-term investors on NSE.")
    elif "BUY" in final:
        why = (f"{name} scores {comp}/100 — fundamentals qualify ({l1v}, {l1s}%) and valuation is "
               f"{l2v} ({l2s}%), with technicals {l3v} ({l3s}%). Entry is supported by at least "
               f"two of three framework layers aligning positively for medium-term upside in the "
               f"Indian {sector} sector.")
    elif "HOLD" in final or "SIP" in final:
        why = (f"{name} scores {comp}/100 — business quality is {l1v} ({l1s}%) but current "
               f"valuation ({l2v}, {l2s}%) and technicals ({l3v}, {l3s}%) suggest limited short-term "
               f"upside. Continue SIP for long-term compounding; avoid lump-sum at current price. "
               f"Wait for a 10–15% correction to add aggressively.")
    elif "ACCUMULATE" in final:
        why = (f"{name} has business quality concerns ({l1v}, {l1s}%) that warrant caution, but "
               f"the {comp}/100 composite and {l2v} valuation ({l2s}%) justify slow accumulation "
               f"over 6–12 months via STP/SIP. Avoid full position deployment until fundamentals "
               f"improve in the next 2 quarterly results cycles.")
    elif "SELL" in final or "WAIT" in final:
        why = (f"{name} scores {comp}/100 with overvalued pricing ({l2v}, {l2s}%) meeting a "
               f"downtrend ({l3v}, {l3s}%). This combination historically precedes 15–25% corrections "
               f"on NSE large-caps. Exit partial positions on any 3–5% relief rallies.")
    else:
        why = (f"{name} scores {comp}/100 composite — the {l1v} business quality ({l1s}%) "
               f"disqualifies this as an investment under the strict 3-Layer framework. "
               f"Capital preservation takes priority; risk/reward does not justify holding.")

    # KEY RISK
    risk_candidates = [it for it in l1["items"] if it["pts"] == 0]
    if risk_candidates:
        worst = risk_candidates[0]
        risk = (f"Primary risk: **{worst['metric']} at {worst['value']}** ({worst['label']}) — "
                f"this is the weakest fundamental link. In volatile Indian markets (Nifty ±15–20% "
                f"annual range), stocks with weak {worst['metric']} face disproportionate drawdowns.")
    elif l2 and (l2v == "OVERVALUED"):
        risk = (f"Primary risk: **Overvaluation** — P/E or EV/EBITDA significantly above sector "
                f"benchmarks means any earnings miss or FII outflow event could trigger sharp "
                f"de-rating (25–35% drawdown possible in NSE mid/large-cap overvalued names).")
    elif l3 and l3v == "DOWNTREND":
        risk = (f"Primary risk: **Technical downtrend** — price below key DMAs signals institutional "
                f"distribution. Indian market downtrends sustained by FII selling can persist 3–9 months "
                f"even for quality businesses. Catching a falling knife has asymmetric risk.")
    else:
        risk = (f"Primary risk: **Earnings execution risk** — current scoring assumes trajectory "
                f"sustains. Any single quarter of miss in {sector} sector could compress multiples "
                f"given current market sensitivity to guidance in NSE large-caps.")

    # WATCH FOR
    if "STRONG BUY" in final or "BUY" in final:
        watch = (f"Upside triggers: (1) Quarterly revenue/PAT beats by >5% — would confirm growth "
                 f"trajectory and push composite to near-peak. "
                 f"(2) RSI crossing 60 on above-average volume — institutional accumulation signal. "
                 f"(3) Sector tailwind: {sector} policy/budget announcements from Govt. of India.")
    elif "AVOID" in final or "EXIT" in final:
        watch = (f"Re-entry triggers: (1) Sustained improvement in ROE/margins for 2 consecutive "
                 f"quarters — fundamental turnaround signal. "
                 f"(2) Valuation reset: P/E falling to <0.7× sector benchmark on price correction. "
                 f"(3) Debt reduction announcement — D/E below 1× would re-qualify for Layer 1.")
    else:
        watch = (f"Key trigger to upgrade: (1) Price sustaining above 200 DMA for 3 consecutive "
                 f"weeks with above-average volume. "
                 f"(2) Next quarterly result — revenue growth >15% YoY would push composite above 65. "
                 f"(3) FII net-buyer status in {sector} sector for 5+ consecutive sessions.")

    return {
        "l1_pros": l1_pros, "l1_cons": l1_cons,
        "l2_pros": l2_pros, "l2_cons": l2_cons,
        "l3_pros": l3_pros, "l3_cons": l3_cons,
        "why": why, "risk": risk, "watch": watch,
    }


# ══════════════════════════════════════════════════════════════════════════════
# PUBLIC ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════
def run_analysis(stock_info: dict, l1_data: dict, l2_data: dict, l3_data: dict) -> dict:
    """
    Run full 3-layer analysis.
    Returns a JSON-serialisable result dict.
    """
    l1 = _score_layer1(l1_data)

    if l1["verdict"] == "AVOID":
        l2 = {"score_pct": 0, "verdict": "OVERVALUED", "emoji": "🔴",
               "total": 0, "max": 9, "items": [], "ind_pe_used": None, "ind_ev_used": None}
        l3 = {"score_pct": 0, "verdict": "DOWNTREND", "emoji": "❌",
               "total": 0, "max": 11, "items": []}
        skipped = True
    else:
        sector = stock_info.get("sector", "")
        l2 = _score_layer2(l2_data, sector)
        l3 = _score_layer3(l3_data)
        skipped = False

    verdict = _composite(l1, l2, l3)
    text    = _generate_text(stock_info, l1, l2 if not skipped else None,
                             l3 if not skipped else None, verdict)

    return {
        "stock":   stock_info,
        "layer1":  l1,
        "layer2":  l2,
        "layer3":  l3,
        "verdict": verdict,
        "text":    text,
        "skipped": skipped,
    }
