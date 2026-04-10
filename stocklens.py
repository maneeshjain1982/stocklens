import yfinance as yf
import pandas as pd

# Stock ticker (example: BEL)
ticker = "TCS.NS"

stock = yf.Ticker(ticker)

# --- PRICE DATA ---
hist = stock.history(period="1mo")

# 🔥 FIX: Remove timezone
hist.index = hist.index.tz_localize(None)

# --- FUNDAMENTALS ---
info = stock.info

data = {
    "ROE": info.get("returnOnEquity"),
    "PE": info.get("trailingPE"),
    "Market Cap": info.get("marketCap"),
    "Revenue Growth": info.get("revenueGrowth"),
    "Debt/Equity": info.get("debtToEquity"),
    "Profit Margin": info.get("profitMargins"),
}

df = pd.DataFrame([data])

# --- SAVE TO EXCEL ---
with pd.ExcelWriter("stock_data.xlsx") as writer:
    df.to_excel(writer, sheet_name="Fundamentals", index=False)
    hist.to_excel(writer, sheet_name="Price Data")

print("Data saved successfully!")

