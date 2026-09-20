# StockLens India

Deep Fundamental Intelligence for Indian Equities — a full-stack web app built with FastAPI + SQLite + Vanilla JS.

## Setup & Run

```bash
cd stocklens
pip install -r requirements.txt
python main.py
```

## Access

| URL | Description |
|-----|-------------|
| http://localhost:8000/ | User App — search & dashboard |
| http://localhost:8000/admin.html | Admin Panel |
| http://localhost:8000/docs | Interactive API docs (Swagger UI) |

## Admin Login

- **Username:** `admin`
- **Password:** `stocklens123`

## Load Sample Data

1. Open Admin Panel → http://localhost:8000/admin.html
2. Login with credentials above
3. In the **Bulk JSON Upload** section, click to browse and select `sample_data.json`
4. Click Upload — imports RELIANCE, HDFCBANK, TITAN

## Tech Stack

- **Backend:** Python 3.10+ · FastAPI · SQLAlchemy · SQLite
- **Frontend:** Vanilla HTML/CSS/JS (no build step)
- **Charts:** Chart.js 4 (CDN)
- **Fonts:** Google Fonts — DM Mono + Outfit
