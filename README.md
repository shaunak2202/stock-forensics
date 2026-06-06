# Stock Forensics Analyzer

A browser-based tool for evaluating listed stocks using Kuntal Shah's 6-step financial forensics valuation framework (via DSP / Oaklane Capital Management).

---

## What it does

Paste in a ticker and it pulls live data via yfinance, then walks through:

1. **Reported Data** — P&L, balance sheet, and cash flow with 4-year history
2. **Accounting Normalisation** — flags SBC inflation, goodwill concentration, weak FCF conversion, leverage issues, CapEx vs D&A mismatch
3. **Economic Reality** — owner earnings, ROIC vs WACC, FCF yield, invested capital
4. **Valuation Assumptions** — editable sliders for growth rate, FCF margin, WACC, terminal growth rate
5. **Intrinsic Value** — Bear / Base / Bull DCF scenarios with margin of safety + multiples cross-check
6. **Investment Decision** — Buy / Hold / Avoid verdict with supporting pros, risks, and position sizing

---

## Supported stocks

- **NSE India:** `RELIANCE.NS` · `TCS.NS` · `INFY.NS` · `HDFCBANK.NS` · `ITC.NS` · `SUNPHARMA.NS`
- **BSE India:** `RELIANCE.BO` · `TCS.BO` (use company name, not numeric BSE code)
- **US:** `AAPL` · `MSFT` · `TSLA` · `NVDA`
- **UK:** `BP.L` · `HSBA.L`
- **Germany:** `SAP.DE`
- **Hong Kong:** `0700.HK`
- **Canada:** `SHOP.TO`

---

## Architecture

```
Browser (GitHub Pages: index.html)
        ↓
Render free-tier backend (server.py + yfinance)
        ↓
Yahoo Finance data
```

The backend is needed because Yahoo Finance now blocks direct browser requests (CORS + auth). `server.py` uses the `yfinance` Python library which handles authentication internally.

---

## Deploy your own

### 1. Backend on Render (free)

1. Fork this repo
2. Go to [render.com](https://render.com) → New → Web Service → connect your fork
3. Render auto-detects `render.yaml` — just click Deploy
4. Copy your service URL (e.g. `https://your-name.onrender.com`)
5. In `index.html`, replace `RENDER_API` value with your URL + `/api/quote?ticker=`

### 2. Frontend on GitHub Pages

In your repo → Settings → Pages → Branch: `main`, folder: `/` → Save.

Your live URL: `https://<your-username>.github.io/stock-forensics/`

---

## Run locally

```bash
git clone https://github.com/shaunak2202/stock-forensics
cd stock-forensics
pip3 install yfinance
python3 server.py
# open http://localhost:8080
```

---

## Notes

- Data sourced from Yahoo Finance via yfinance. Always cross-check annual reports for important decisions.
- DCF outputs are highly sensitive to assumptions — use the sliders.
- For educational/research purposes only. Not financial advice.
- Banks (HDFCBANK, ICICIBANK, SBIN) won't show Gross Margin — banks have no COGS, so this is expected.

---

## Framework credit

6-step forensic valuation framework by **Kuntal Shah**, Oaklane Capital Management, via DSP.
