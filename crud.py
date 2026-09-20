"""
crud.py — Database read/write helpers (Create, Read, Update, Delete).
Covers both the stocks table and the stock_snapshots table.
"""

from datetime import datetime, date
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

import models
import schemas

# ── Snapshot metric keys (subset tracked for trend charts) ────────────────────
SNAPSHOT_FIELDS = [
    "pe_ratio", "pb_ratio", "roe", "roce", "net_profit_margin",
    "operating_profit_margin", "debt_to_equity", "market_cap",
    "promoter_holding", "fii_holding", "eps_growth_yoy", "dividend_yield",
]


# ══════════════════════════════════════════════════════════════════════════════
# Stock CRUD
# ══════════════════════════════════════════════════════════════════════════════

def get_stock_by_symbol(db: Session, symbol: str):
    """Return a single stock by ticker symbol (case-insensitive)."""
    return (
        db.query(models.Stock)
        .filter(func.upper(models.Stock.symbol) == symbol.upper())
        .first()
    )


def search_stocks(db: Session, query: str, limit: int = 10):
    """Fuzzy search by symbol or company name, up to `limit` results."""
    q = f"%{query.upper()}%"
    return (
        db.query(models.Stock)
        .filter(
            or_(
                func.upper(models.Stock.symbol).like(q),
                func.upper(models.Stock.company_name).like(q),
            )
        )
        .limit(limit)
        .all()
    )


def get_all_symbols(db: Session):
    """Lightweight list of {symbol, company_name} for autocomplete."""
    rows = db.query(models.Stock.symbol, models.Stock.company_name).all()
    return [{"symbol": r.symbol, "company_name": r.company_name} for r in rows]


def get_all_stocks(db: Session):
    """All stocks with full detail, sorted alphabetically by symbol."""
    return db.query(models.Stock).order_by(models.Stock.symbol).all()


def create_or_update_stock(db: Session, stock_data: schemas.StockCreate,
                            auto_snapshot: bool = True,
                            snapshot_date: date | None = None,
                            period_label: str | None = None):
    """
    Upsert a stock by symbol. After saving, automatically records a snapshot
    so every admin edit is preserved in the history timeline.
    Returns the saved Stock ORM object.
    """
    existing = get_stock_by_symbol(db, stock_data.symbol)
    now = datetime.utcnow()

    if existing:
        data_dict = stock_data.model_dump(exclude_unset=False)
        data_dict["symbol"] = data_dict["symbol"].upper()
        data_dict["last_updated"] = now
        for key, value in data_dict.items():
            setattr(existing, key, value)
        db.commit()
        db.refresh(existing)
        saved = existing
    else:
        data_dict = stock_data.model_dump()
        data_dict["symbol"] = data_dict["symbol"].upper()
        data_dict["last_updated"] = now
        saved = models.Stock(**data_dict)
        db.add(saved)
        db.commit()
        db.refresh(saved)

    # Auto-record a snapshot so admin edits show up in trend charts
    if auto_snapshot:
        snap_date = snapshot_date or now.date()
        _upsert_snapshot(db, saved, snap_date, period_label)

    return saved


def bulk_upsert_stocks(db: Session, stocks: list[schemas.StockCreate],
                        auto_snapshot: bool = True,
                        snapshot_date: date | None = None,
                        period_label: str | None = None):
    """
    Upsert a list of stocks. Returns (created_count, updated_count).
    Snapshots are recorded for each entry with the given date/label.
    """
    created, updated = 0, 0
    for stock_data in stocks:
        existing = get_stock_by_symbol(db, stock_data.symbol)
        if existing:
            updated += 1
        else:
            created += 1
        create_or_update_stock(db, stock_data,
                                auto_snapshot=auto_snapshot,
                                snapshot_date=snapshot_date,
                                period_label=period_label)
    return created, updated


def delete_stock(db: Session, symbol: str):
    """Delete a stock (and its snapshots) by symbol. Returns True if deleted."""
    stock = get_stock_by_symbol(db, symbol)
    if not stock:
        return False
    # Also remove all history for this stock
    db.query(models.StockSnapshot)\
      .filter(func.upper(models.StockSnapshot.symbol) == symbol.upper())\
      .delete(synchronize_session=False)
    db.delete(stock)
    db.commit()
    return True


# ══════════════════════════════════════════════════════════════════════════════
# Snapshot CRUD
# ══════════════════════════════════════════════════════════════════════════════

def _upsert_snapshot(db: Session, stock: models.Stock,
                     snap_date: date, period_label: str | None):
    """
    Insert or update a snapshot row for (symbol, snapshot_date).
    Called internally after every stock create/update.
    """
    existing = (
        db.query(models.StockSnapshot)
        .filter(
            func.upper(models.StockSnapshot.symbol) == stock.symbol.upper(),
            models.StockSnapshot.snapshot_date == snap_date,
        )
        .first()
    )

    snap_data = {f: getattr(stock, f) for f in SNAPSHOT_FIELDS}
    snap_data["recorded_at"] = datetime.utcnow()
    if period_label:
        snap_data["period_label"] = period_label

    if existing:
        for k, v in snap_data.items():
            setattr(existing, k, v)
        db.commit()
    else:
        snap = models.StockSnapshot(
            symbol=stock.symbol.upper(),
            snapshot_date=snap_date,
            period_label=period_label,
            **{f: snap_data[f] for f in SNAPSHOT_FIELDS},
            recorded_at=snap_data["recorded_at"],
        )
        db.add(snap)
        db.commit()


def seed_historical_snapshots(db: Session, stock: models.Stock,
                               quarters: list[tuple[date, str, dict]]):
    """
    Bulk-insert historical snapshots for a stock.
    quarters: list of (snapshot_date, period_label, overrides_dict)
    overrides_dict values override the stock's current metrics for that period.
    Skips quarters that already have a snapshot.
    """
    for snap_date, label, overrides in quarters:
        exists = (
            db.query(models.StockSnapshot.id)
            .filter(
                func.upper(models.StockSnapshot.symbol) == stock.symbol.upper(),
                models.StockSnapshot.snapshot_date == snap_date,
            )
            .first()
        )
        if exists:
            continue   # don't overwrite manually set snapshots

        snap_data = {f: getattr(stock, f) for f in SNAPSHOT_FIELDS}
        snap_data.update(overrides)  # apply historical adjustments

        snap = models.StockSnapshot(
            symbol=stock.symbol.upper(),
            snapshot_date=snap_date,
            period_label=label,
            **{f: snap_data[f] for f in SNAPSHOT_FIELDS},
            recorded_at=datetime.utcnow(),
        )
        db.add(snap)
    db.commit()


def get_stock_history(db: Session, symbol: str, limit: int = 8):
    """Return historical snapshots for a stock, oldest → newest (for chart time axis)."""
    return (
        db.query(models.StockSnapshot)
        .filter(func.upper(models.StockSnapshot.symbol) == symbol.upper())
        .order_by(models.StockSnapshot.snapshot_date.asc())
        .limit(limit)
        .all()
    )
