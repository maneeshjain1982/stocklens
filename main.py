"""
main.py — FastAPI application entry point for StockLens India.
Serves the REST API and static frontend files.
"""

import json
import secrets
from datetime import date, timedelta
from pathlib import Path
from typing import List

from fastapi import (
    FastAPI, Depends, HTTPException, UploadFile, File, status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.orm import Session

import crud
import schemas
from database import Base, engine, get_db

# ── App init ─────────────────────────────────────────────────────────────────

app = FastAPI(
    title="StockLens India API",
    description="Fundamental data API for Indian listed stocks (NSE/BSE)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBasic()
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "stocklens123"


# ── Admin auth ────────────────────────────────────────────────────────────────

def verify_admin(credentials: HTTPBasicCredentials = Depends(security)):
    ok_user = secrets.compare_digest(credentials.username, ADMIN_USERNAME)
    ok_pass = secrets.compare_digest(credentials.password, ADMIN_PASSWORD)
    if not (ok_user and ok_pass):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


# ── Startup ───────────────────────────────────────────────────────────────────

@app.on_event("startup")
def on_startup():
    """Create DB tables and seed data on first run."""
    Base.metadata.create_all(bind=engine)
    _seed_nifty50()


def _seed_nifty50():
    """
    Seed all 50 Nifty stocks + 6 quarters of historical snapshots on first run.
    Prefers nifty50_data.json, falls back to sample_data.json.
    Skips if DB already has data (idempotent).
    """
    # Prefer the full 50-stock file; fallback to sample
    seed_file = Path(__file__).parent / "nifty50_data.json"
    if not seed_file.exists():
        seed_file = Path(__file__).parent / "sample_data.json"
    if not seed_file.exists():
        return

    db = next(get_db())
    try:
        if crud.get_all_stocks(db):
            return   # already seeded — do nothing

        raw = json.loads(seed_file.read_text(encoding="utf-8"))
        stocks = [schemas.StockCreate(**item) for item in raw]

        # Insert current snapshot at today's quarter-end
        today = date.today()
        current_qe, current_label = _quarter_end(today)

        created, _ = crud.bulk_upsert_stocks(
            db, stocks,
            auto_snapshot=True,
            snapshot_date=current_qe,
            period_label=current_label,
        )

        # Seed 5 previous quarters of simulated historical data per stock
        _seed_history(db)

        print(f"[StockLens] Seeded {created} Nifty 50 stocks with 6-quarter history from {seed_file.name}")
    except Exception as e:
        print(f"[StockLens] Warning: seeding failed — {e}")
        import traceback; traceback.print_exc()
    finally:
        db.close()


def _quarter_end(d: date) -> tuple[date, str]:
    """Return (quarter-end date, label) for the quarter containing `d`."""
    q_ends = [(3, 31), (6, 30), (9, 30), (12, 31)]
    for month, day in q_ends:
        qe = date(d.year, month, day)
        if d <= qe:
            # FY label: Apr-Mar Indian fiscal year
            fy = d.year + 1 if d.month >= 4 else d.year
            q  = {3:4, 6:1, 9:2, 12:3}[month]
            return qe, f"Q{q} FY{str(fy)[2:]}"
    # Dec 31 of same year
    return date(d.year, 12, 31), f"Q3 FY{str(d.year+1)[2:]}"


def _seed_history(db: Session):
    """
    For every stock in the DB, generate 5 prior quarterly snapshots.
    Each quarter step back applies a small inverse-growth adjustment so that
    charts show a realistic upward trend over time.
    """
    # Deltas applied per quarter step backward (to simulate improvement over time)
    QUARTERLY_DELTAS = {
        "pe_ratio":                0.8,    # PE compressed slightly (lower in past → higher now is ok)
        "pb_ratio":                0.05,
        "roe":                    -0.5,    # ROE was lower in the past
        "roce":                   -0.4,
        "net_profit_margin":      -0.3,
        "operating_profit_margin":-0.4,
        "debt_to_equity":          0.02,   # debt was slightly higher in the past
        "market_cap":             -0.04,   # market cap grows ~4% per quarter
        "promoter_holding":        0.05,
        "fii_holding":            -0.4,
        "eps_growth_yoy":         -0.8,
        "dividend_yield":         -0.05,
    }

    today = date.today()
    current_qe, _ = _quarter_end(today)

    # Build list of 5 prior quarter-end dates.
    # Subtract ~92 days each time to reliably land inside the previous quarter,
    # then snap to that quarter's exact end date.
    prior_quarters = []
    d = current_qe
    for _ in range(5):
        d = d - timedelta(days=92)   # ~one quarter back, guaranteed to cross boundary
        qe, label = _quarter_end(d)
        prior_quarters.append((qe, label))
        d = qe                       # use this quarter-end as next reference point

    prior_quarters.reverse()  # oldest first → newest last

    all_stocks = crud.get_all_stocks(db)
    for stock in all_stocks:
        quarters_data = []
        for i, (qe, label) in enumerate(prior_quarters):
            steps_back = len(prior_quarters) - i   # how many quarters back
            overrides = {}
            for field, delta in QUARTERLY_DELTAS.items():
                current_val = getattr(stock, field)
                if current_val is None:
                    continue
                if field == "market_cap":
                    # Compound: current / (1+4%)^n
                    overrides[field] = round(current_val / ((1.04) ** steps_back), 0)
                else:
                    # Additive delta per quarter
                    adj = current_val + (delta * steps_back)
                    # Clamp to sensible floor
                    overrides[field] = round(max(adj, 0.0), 2)

            quarters_data.append((qe, label, overrides))

        crud.seed_historical_snapshots(db, stock, quarters_data)


# ── Public Stock API ──────────────────────────────────────────────────────────

@app.get("/api/stocks/search", response_model=List[schemas.StockResponse], tags=["Stocks"])
def search_stocks(q: str, db: Session = Depends(get_db)):
    """Fuzzy search by symbol or company name (top 10 results)."""
    if not q or len(q.strip()) < 1:
        return []
    return crud.search_stocks(db, q.strip(), limit=10)


@app.get("/api/stocks", tags=["Stocks"])
def list_stocks(db: Session = Depends(get_db)):
    """Return {symbol, company_name} for all stocks — lightweight for dropdowns."""
    return crud.get_all_symbols(db)


@app.get("/api/stocks/{symbol}/history", response_model=List[schemas.SnapshotResponse], tags=["Stocks"])
def get_stock_history(symbol: str, limit: int = 8, db: Session = Depends(get_db)):
    """
    Return up to `limit` quarterly snapshots for a stock (oldest → newest).
    Used to draw historical trend line charts in the UI.
    """
    history = crud.get_stock_history(db, symbol, limit=limit)
    if not history:
        raise HTTPException(status_code=404, detail=f"No history found for '{symbol}'")
    return history


@app.get("/api/stocks/{symbol}", response_model=schemas.StockResponse, tags=["Stocks"])
def get_stock(symbol: str, db: Session = Depends(get_db)):
    """Return full fundamental data for a single stock."""
    stock = crud.get_stock_by_symbol(db, symbol)
    if not stock:
        raise HTTPException(status_code=404, detail=f"Stock '{symbol}' not found")
    return stock


# ── Admin API ─────────────────────────────────────────────────────────────────

@app.get("/admin/stocks", response_model=List[schemas.StockResponse], tags=["Admin"])
def admin_list_stocks(db: Session = Depends(get_db), _: str = Depends(verify_admin)):
    """[Admin] All stocks with full detail."""
    return crud.get_all_stocks(db)


@app.post("/admin/stocks", response_model=schemas.StockResponse, tags=["Admin"])
def admin_upsert_stock(
    stock: schemas.StockCreate,
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin),
):
    """[Admin] Create or update a stock. Auto-records a snapshot with today's date."""
    today = date.today()
    qe, label = _quarter_end(today)
    return crud.create_or_update_stock(db, stock, auto_snapshot=True,
                                        snapshot_date=qe, period_label=label)


@app.post("/admin/stocks/bulk-upload", tags=["Admin"])
async def admin_bulk_upload(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin),
):
    """[Admin] Upload a JSON array of stocks; bulk-upsert + snapshot all entries."""
    if not file.filename.endswith(".json"):
        raise HTTPException(status_code=400, detail="Only .json files are accepted")

    content = await file.read()
    try:
        raw_data = json.loads(content)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}")

    if not isinstance(raw_data, list):
        raise HTTPException(status_code=400, detail="JSON must be an array of stock objects")

    stocks, errors = [], []
    for i, item in enumerate(raw_data):
        try:
            stocks.append(schemas.StockCreate(**item))
        except Exception as e:
            errors.append(f"Entry {i} ({item.get('symbol','?')}): {e}")

    if errors:
        raise HTTPException(status_code=422, detail={"errors": errors})

    today = date.today()
    qe, label = _quarter_end(today)
    created, updated = crud.bulk_upsert_stocks(db, stocks, auto_snapshot=True,
                                                snapshot_date=qe, period_label=label)
    return {
        "message": f"Successfully imported {created + updated} stocks.",
        "created": created,
        "updated": updated,
    }


@app.delete("/admin/stocks/{symbol}", tags=["Admin"])
def admin_delete_stock(
    symbol: str,
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin),
):
    """[Admin] Delete a stock and all its historical snapshots."""
    if not crud.delete_stock(db, symbol):
        raise HTTPException(status_code=404, detail=f"Stock '{symbol}' not found")
    return {"message": f"Stock '{symbol.upper()}' and its history deleted successfully"}


# ── Static files ──────────────────────────────────────────────────────────────

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


# ── Run directly ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
