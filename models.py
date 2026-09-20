"""
models.py — SQLAlchemy ORM models for StockLens India.
  - Stock        : full fundamentals, one row per listed company
  - StockSnapshot: point-in-time snapshot of key metrics for trend/comparison charts
"""

from sqlalchemy import Column, Integer, String, Float, Text, DateTime, Date, UniqueConstraint
from sqlalchemy.sql import func
from database import Base


class Stock(Base):
    """Single table storing all fundamental data for a listed Indian stock."""
    __tablename__ = "stocks"

    # ── Identity ────────────────────────────────────────────────────────────
    id            = Column(Integer, primary_key=True, autoincrement=True)
    symbol        = Column(String, unique=True, index=True, nullable=False)
    company_name  = Column(String, nullable=False)
    sector        = Column(String, nullable=True)
    industry      = Column(String, nullable=True)
    exchange      = Column(String, nullable=True)        # "NSE" | "BSE" | "NSE/BSE"
    last_updated  = Column(DateTime, default=func.now(), onupdate=func.now())

    # ── Valuation Metrics ────────────────────────────────────────────────────
    pe_ratio       = Column(Float, nullable=True)
    pb_ratio       = Column(Float, nullable=True)
    ev_ebitda      = Column(Float, nullable=True)
    dividend_yield = Column(Float, nullable=True)        # %

    # ── Profitability & Efficiency ────────────────────────────────────────────
    roe                     = Column(Float, nullable=True)   # %
    roce                    = Column(Float, nullable=True)   # %
    net_profit_margin       = Column(Float, nullable=True)   # %
    operating_profit_margin = Column(Float, nullable=True)   # %
    inventory_turnover      = Column(Float, nullable=True)
    debtor_days             = Column(Float, nullable=True)

    # ── Solvency & Financial Health ──────────────────────────────────────────
    debt_to_equity    = Column(Float, nullable=True)
    interest_coverage = Column(Float, nullable=True)
    current_ratio     = Column(Float, nullable=True)
    free_cash_flow    = Column(Float, nullable=True)    # Crores INR

    # ── Shareholding & Governance ────────────────────────────────────────────
    promoter_holding  = Column(Float, nullable=True)    # %
    promoter_pledging = Column(Float, nullable=True)    # %
    fii_holding       = Column(Float, nullable=True)    # %
    dii_holding       = Column(Float, nullable=True)    # %
    public_float      = Column(Float, nullable=True)    # %

    # ── Growth Metrics ───────────────────────────────────────────────────────
    sales_growth_3yr  = Column(Float, nullable=True)    # CAGR %
    sales_growth_5yr  = Column(Float, nullable=True)    # CAGR %
    profit_growth_3yr = Column(Float, nullable=True)    # CAGR %
    profit_growth_5yr = Column(Float, nullable=True)    # CAGR %
    eps_growth_yoy    = Column(Float, nullable=True)    # %

    # ── Qualitative & Market ─────────────────────────────────────────────────
    market_cap                 = Column(Float, nullable=True)   # Crores INR
    market_cap_category        = Column(String, nullable=True)  # Large/Mid/Small-cap
    moat_description           = Column(Text, nullable=True)
    corporate_governance_notes = Column(Text, nullable=True)
    govt_policy_exposure       = Column(Text, nullable=True)


class StockSnapshot(Base):
    """
    Quarterly point-in-time snapshot of key metrics for a stock.
    Populated automatically on every create/update, and seeded historically.
    Used to drive trend / comparison line charts in the UI.
    """
    __tablename__ = "stock_snapshots"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    symbol        = Column(String, index=True, nullable=False)
    snapshot_date = Column(Date, nullable=False)        # e.g. 2024-12-31 (quarter-end)
    period_label  = Column(String, nullable=True)       # e.g. "Q3 FY25"

    # ── Tracked metrics ──────────────────────────────────────────────────────
    pe_ratio                = Column(Float, nullable=True)
    pb_ratio                = Column(Float, nullable=True)
    roe                     = Column(Float, nullable=True)
    roce                    = Column(Float, nullable=True)
    net_profit_margin       = Column(Float, nullable=True)
    operating_profit_margin = Column(Float, nullable=True)
    debt_to_equity          = Column(Float, nullable=True)
    market_cap              = Column(Float, nullable=True)
    promoter_holding        = Column(Float, nullable=True)
    fii_holding             = Column(Float, nullable=True)
    eps_growth_yoy          = Column(Float, nullable=True)
    dividend_yield          = Column(Float, nullable=True)

    recorded_at = Column(DateTime, default=func.now())

    # Each stock can have only one snapshot per date
    __table_args__ = (
        UniqueConstraint("symbol", "snapshot_date", name="uq_symbol_snapshot_date"),
    )
