#!/usr/bin/env python3
"""
Fundamental Stock Analysis — Rank NIFTY50/sample data by composite score.
Run from stocklens/ root: python scripts/analyze_fundamentals.py
"""
import json
import math
import pathlib

base = pathlib.Path('.')

# Load files
with open(base / 'nifty50_data.json', 'r', encoding='utf-8') as f:
    nifty = json.load(f)
with open(base / 'sample_data.json', 'r', encoding='utf-8') as f:
    sample = json.load(f)

# Merge — prefer entries from nifty50, append others from sample not present
by_symbol = {entry['symbol']: entry for entry in nifty}
for entry in sample:
    if entry['symbol'] not in by_symbol:
        by_symbol[entry['symbol']] = entry

items = list(by_symbol.values())


def val(d, k):
    """Safely extract float value from dict."""
    v = d.get(k)
    try:
        if v is None:
            return None
        return float(v)
    except Exception:
        return None


# Compute derived metrics and collect arrays
metrics = {
    'pe_ratio': [], 'roe': [], 'fcf_mcap': [], 'profit_growth_3yr': [],
    'eps_growth_yoy': [], 'dividend_yield': [], 'debt_to_equity': [], 'sales_growth_3yr': []
}

rows = []
for d in items:
    pe = val(d, 'pe_ratio')
    roe = val(d, 'roe')
    fcf = val(d, 'free_cash_flow')
    mcap = val(d, 'market_cap')
    profit_g3 = val(d, 'profit_growth_3yr')
    eps_g = val(d, 'eps_growth_yoy')
    div = val(d, 'dividend_yield')
    debt = val(d, 'debt_to_equity')
    sales_g3 = val(d, 'sales_growth_3yr')
    fcf_mcap = None
    if fcf is not None and mcap not in (None, 0):
        fcf_mcap = fcf / mcap

    row = {
        'symbol': d.get('symbol'), 'company_name': d.get('company_name'),
        'pe_ratio': pe, 'roe': roe, 'fcf_mcap': fcf_mcap,
        'profit_growth_3yr': profit_g3, 'eps_growth_yoy': eps_g,
        'dividend_yield': div, 'debt_to_equity': debt, 'sales_growth_3yr': sales_g3
    }
    rows.append(row)
    for k in metrics:
        v = row.get(k)
        if v is not None and isinstance(v, (int, float)) and not math.isnan(v):
            metrics[k].append(v)


def normalize(value, arr, higher_better=True):
    """Normalize value to [0,1] range."""
    if value is None:
        return 0.5
    mn = min(arr) if arr else value
    mx = max(arr) if arr else value
    if mx == mn:
        return 0.5
    raw = (value - mn) / (mx - mn)
    return raw if higher_better else (1 - raw)


# Weights (sum to 1)
weights = {
    'roe': 0.20,
    'pe_ratio': 0.15,
    'fcf_mcap': 0.20,
    'profit_growth_3yr': 0.15,
    'eps_growth_yoy': 0.10,
    'dividend_yield': 0.05,
    'debt_to_equity': 0.05,
    'sales_growth_3yr': 0.10
}

# Compute composite scores
scored = []
for r in rows:
    s = 0.0
    s += weights['roe'] * normalize(r['roe'], metrics['roe'], higher_better=True)
    s += weights['pe_ratio'] * normalize(r['pe_ratio'], metrics['pe_ratio'], higher_better=False)
    s += weights['fcf_mcap'] * normalize(r['fcf_mcap'], metrics['fcf_mcap'], higher_better=True)
    s += weights['profit_growth_3yr'] * normalize(r['profit_growth_3yr'], metrics['profit_growth_3yr'], higher_better=True)
    s += weights['eps_growth_yoy'] * normalize(r['eps_growth_yoy'], metrics['eps_growth_yoy'], higher_better=True)
    s += weights['dividend_yield'] * normalize(r['dividend_yield'], metrics['dividend_yield'], higher_better=True)
    s += weights['debt_to_equity'] * normalize(r['debt_to_equity'], metrics['debt_to_equity'], higher_better=False)
    s += weights['sales_growth_3yr'] * normalize(r['sales_growth_3yr'], metrics['sales_growth_3yr'], higher_better=True)
    scored.append({
        'symbol': r['symbol'],
        'company_name': r.get('company_name'),
        'score': round(s, 4),
        **{k: r[k] for k in r if k not in ('symbol', 'company_name')}
    })

scored_sorted = sorted(scored, key=lambda x: x['score'], reverse=True)

# Output
result = {
    'assumptions': 'Medium risk, 3-month horizon; ranking based on fundamentals composite score.',
    'weights': weights,
    'top_10': scored_sorted[:10],
    'full_results': scored_sorted
}

print(json.dumps(result, indent=2))
