"""
schemas.py — Pydantic schemas for request validation and response serialization.
"""

from __future__ import annotations
from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel


# ── Stock schemas ─────────────────────────────────────────────────────────────

class StockBase(BaseModel):
    """All fields for a stock entry. Only symbol and company_name are required."""

    # Identity
    symbol:        str
    company_name:  str
    sector:        Optional[str] = None
    industry:      Optional[str] = None
    exchange:      Optional[str] = None

    # Valuation
    pe_ratio:       Optional[float] = None
    pb_ratio:       Optional[float] = None
    ev_ebitda:      Optional[float] = None
    dividend_yield: Optional[float] = None

    # Profitability & Efficiency
    roe:                     Optional[float] = None
    roce:                    Optional[float] = None
    net_profit_margin:       Optional[float] = None
    operating_profit_margin: Optional[float] = None
    inventory_turnover:      Optional[float] = None
    debtor_days:             Optional[float] = None

    # Solvency & Financial Health
    debt_to_equity:    Optional[float] = None
    interest_coverage: Optional[float] = None
    current_ratio:     Optional[float] = None
    free_cash_flow:    Optional[float] = None

    # Shareholding & Governance
    promoter_holding:  Optional[float] = None
    promoter_pledging: Optional[float] = None
    fii_holding:       Optional[float] = None
    dii_holding:       Optional[float] = None
    public_float:      Optional[float] = None

    # Growth
    sales_growth_3yr:  Optional[float] = None
    sales_growth_5yr:  Optional[float] = None
    profit_growth_3yr: Optional[float] = None
    profit_growth_5yr: Optional[float] = None
    eps_growth_yoy:    Optional[float] = None

    # Qualitative & Market
    market_cap:                 Optional[float] = None
    market_cap_category:        Optional[str]   = None
    moat_description:           Optional[str]   = None
    corporate_governance_notes: Optional[str]   = None
    govt_policy_exposure:       Optional[str]   = None


class StockCreate(StockBase):
    """Schema used when creating or updating a stock entry."""
    pass


class StockResponse(StockBase):
    """Schema returned to the client — includes DB-generated fields."""
    id:           int
    last_updated: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── Snapshot schemas ──────────────────────────────────────────────────────────

class SnapshotResponse(BaseModel):
    """One quarterly data point for a stock — used to build trend charts."""
    id:                     int
    symbol:                 str
    snapshot_date:          date
    period_label:           Optional[str]   = None
    pe_ratio:               Optional[float] = None
    pb_ratio:               Optional[float] = None
    roe:                    Optional[float] = None
    roce:                   Optional[float] = None
    net_profit_margin:      Optional[float] = None
    operating_profit_margin:Optional[float] = None
    debt_to_equity:         Optional[float] = None
    market_cap:             Optional[float] = None
    promoter_holding:       Optional[float] = None
    fii_holding:            Optional[float] = None
    eps_growth_yoy:         Optional[float] = None
    dividend_yield:         Optional[float] = None
    recorded_at:            Optional[datetime] = None

    class Config:
        from_attributes = True
