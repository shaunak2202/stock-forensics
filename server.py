#!/usr/bin/env python3
"""
Local proxy server for stock-forensics.html.
Serves static files and /api/quote?ticker=AAPL endpoint using yfinance.
"""
import http.server, json, urllib.parse, os
import yfinance as yf

PORT = int(os.environ.get("PORT", 8080))
BASE = os.path.dirname(os.path.abspath(__file__))


def raw(v):
    if v is None:
        return None
    return {"raw": v, "fmt": str(v)}


def pick(df, col, *candidates):
    """Return float value of the first candidate row found in df[col], or None."""
    for name in candidates:
        try:
            v = df.loc[name, col]
            if v == v and v is not None:  # NaN guard
                return float(v)
        except (KeyError, TypeError):
            pass
    return None


def build_is_rows(is_):
    rows = []
    for col in is_.columns[:4]:
        def gv(*names, df=is_, c=col):
            return pick(df, c, *names)
        rows.append({
            "endDate": {"raw": int(col.timestamp()), "fmt": col.strftime("%Y-%m-%d")},
            "netIncome":        raw(gv("Net Income", "Net Income Common Stockholders")),
            "totalRevenue":     raw(gv("Total Revenue", "Operating Revenue")),
            "incomeTaxExpense": raw(gv("Tax Provision", "Income Tax Expense")),
            "interestExpense":  raw(gv("Interest Expense Non Operating", "Interest Expense",
                                       "Net Non Operating Interest Income Expense")),
            "operatingIncome":  raw(gv("Operating Income", "Total Operating Income As Reported")),
        })
    return rows


def build_bs_rows(bs_):
    rows = []
    for col in bs_.columns[:4]:
        def gv(*names, df=bs_, c=col):
            return pick(df, c, *names)

        # Goodwill: some companies report combined, some separate
        goodwill = gv("Goodwill")
        intangibles = gv("Other Intangible Assets", "Intangible Assets")
        if goodwill is None and "Goodwill And Other Intangible Assets" in bs_.index:
            combined = gv("Goodwill And Other Intangible Assets")
            intangibles_val = gv("Other Intangible Assets")
            goodwill = (combined - intangibles_val) if (combined and intangibles_val) else combined

        rows.append({
            "endDate": {"raw": int(col.timestamp()), "fmt": col.strftime("%Y-%m-%d")},
            "totalStockholderEquity":    raw(gv("Stockholders Equity", "Common Stock Equity",
                                                "Total Equity Gross Minority Interest")),
            "totalAssets":               raw(gv("Total Assets")),
            "goodWill":                  raw(goodwill),
            "intangibleAssets":          raw(intangibles),
            "inventory":                 raw(gv("Inventory")),
            "netReceivables":            raw(gv("Receivables", "Accounts Receivable",
                                                "Net Receivables")),
            "totalCurrentAssets":        raw(gv("Current Assets")),
            "totalCurrentLiabilities":   raw(gv("Current Liabilities")),
        })
    return rows


def build_cf_rows(cf_):
    rows = []
    for col in cf_.columns[:4]:
        def gv(*names, df=cf_, c=col):
            return pick(df, c, *names)
        rows.append({
            "endDate": {"raw": int(col.timestamp()), "fmt": col.strftime("%Y-%m-%d")},
            "depreciation":                    raw(gv("Depreciation And Amortization",
                                                       "Reconciled Depreciation",
                                                       "Depreciation Amortization Depletion")),
            "depreciationAndAmortization":     raw(gv("Depreciation And Amortization",
                                                       "Reconciled Depreciation",
                                                       "Depreciation Amortization Depletion")),
            "capitalExpenditures":             raw(gv("Capital Expenditure", "Purchase Of PPE",
                                                       "Capital Expenditures")),
            "stockBasedCompensation":          raw(gv("Stock Based Compensation",
                                                       "Share Based Compensation")),
            "totalCashFromOperatingActivities": raw(gv("Operating Cash Flow",
                                                        "Cash Flow From Continuing Operating Activities")),
        })
    return rows


def adjust_for_currency(info):
    """
    UK stocks are quoted in pence (GBp) by Yahoo Finance.
    Convert price fields to pounds so the display is sensible.
    """
    if info.get("currency") != "GBp":
        return info
    pence_fields = [
        "currentPrice", "regularMarketPrice", "targetMeanPrice",
        "targetHighPrice", "targetLowPrice", "previousClose",
        "open", "dayHigh", "dayLow",
    ]
    adjusted = dict(info)
    adjusted["currency"] = "GBP"
    for f in pence_fields:
        if adjusted.get(f) is not None:
            adjusted[f] = adjusted[f] / 100
    # Market cap is already in GBP (Yahoo stores it correctly), don't divide
    return adjusted


def validate_ticker(info, ticker):
    """Raise if we got an empty/invalid response."""
    if not info:
        raise ValueError(f"No data returned for '{ticker}'. Check the ticker symbol.")
    # yfinance returns a minimal dict with null values for bad/delisted tickers
    has_price = info.get("currentPrice") or info.get("regularMarketPrice")
    has_name  = info.get("longName") or info.get("shortName")
    if not has_price and not has_name:
        suffix = ticker.split(".")[-1] if "." in ticker else ""
        hint = {
            "NS": "NSE ticker found but no data — it may be delisted or recently restructured.",
            "BO": "BSE tickers need the company name, not the BSE code number. Try e.g. RELIANCE.BO instead of 500325.BO.",
            "L":  "LSE ticker not found — check the symbol on finance.yahoo.com.",
        }.get(suffix, (
            "Ticker not found. Indian stocks: add .NS (NSE) or .BO (BSE). "
            "UK: .L  |  Germany: .DE  |  Hong Kong: .HK  |  Canada: .TO  |  Australia: .AX"
        ))
        raise ValueError(hint)


def fetch_quote(ticker):
    t = yf.Ticker(ticker)
    info = adjust_for_currency(t.info)
    validate_ticker(info, ticker)

    is_ = t.income_stmt
    bs_ = t.balance_sheet
    cf_ = t.cashflow

    def i(k):
        return raw(info.get(k))

    is_rows = build_is_rows(is_) if is_ is not None and not is_.empty else []
    bs_rows = build_bs_rows(bs_) if bs_ is not None and not bs_.empty else []
    cf_rows = build_cf_rows(cf_) if cf_ is not None and not cf_.empty else []

    result = {
        "financialData": {
            "currentPrice":       i("currentPrice"),
            "totalRevenue":       i("totalRevenue"),
            "ebitda":             i("ebitda"),
            "operatingCashflow":  i("operatingCashflow"),
            "freeCashflow":       i("freeCashflow"),
            "totalDebt":          i("totalDebt"),
            "totalCash":          i("totalCash"),
            "grossMargins":       i("grossMargins"),
            "ebitdaMargins":      i("ebitdaMargins"),
            "operatingMargins":   i("operatingMargins"),
            "profitMargins":      i("profitMargins"),
            "returnOnEquity":     i("returnOnEquity"),
            "returnOnAssets":     i("returnOnAssets"),
            "debtToEquity":       i("debtToEquity"),
            "revenueGrowth":      i("revenueGrowth"),
            "earningsGrowth":     i("earningsGrowth"),
            "targetMeanPrice":    i("targetMeanPrice"),
            "targetHighPrice":    i("targetHighPrice"),
            "targetLowPrice":     i("targetLowPrice"),
            "recommendationMean": i("recommendationMean"),
        },
        "defaultKeyStatistics": {
            "sharesOutstanding":    i("sharesOutstanding"),
            "enterpriseValue":      i("enterpriseValue"),
            "forwardPE":            i("forwardPE"),
            "priceToBook":          i("priceToBook"),
            "enterpriseToEbitda":   i("enterpriseToEbitda"),
            "enterpriseToRevenue":  i("enterpriseToRevenue"),
            "pegRatio":             i("pegRatio"),
            "beta":                 i("beta"),
        },
        "summaryDetail": {
            "trailingPE":                      i("trailingPE"),
            "priceToSalesTrailing12Months":    i("priceToSalesTrailing12Months"),
            "forwardPE":                       i("forwardPE"),
        },
        "price": {
            "marketCap":           i("marketCap"),
            "regularMarketPrice":  i("regularMarketPrice"),
            "shortName":           info.get("shortName", ticker),
            "longName":            info.get("longName", ticker),
            "currency":            info.get("currency", "USD"),
            "exchangeName":        info.get("exchange", ""),
        },
        "assetProfile": {
            "sector":               info.get("sector", ""),
            "industry":             info.get("industry", ""),
            "longBusinessSummary":  info.get("longBusinessSummary", ""),
            "country":              info.get("country", ""),
        },
        "incomeStatementHistory": {
            "incomeStatementHistory": is_rows,
        },
        "balanceSheetHistory": {
            "balanceSheetHistory": bs_rows,
        },
        "cashflowStatementHistory": {
            "cashflowStatements": cf_rows,
        },
    }

    return {"quoteSummary": {"result": [result], "error": None}}


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE, **kwargs)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Accept, Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/quote":
            params = urllib.parse.parse_qs(parsed.query)
            ticker = (params.get("ticker") or params.get("t") or [""])[0].strip().upper()
            if not ticker:
                self._json_error(400, "Missing ticker parameter")
                return
            try:
                data = fetch_quote(ticker)
                self._json_ok(data)
            except Exception as e:
                self._json_error(500, str(e))
        else:
            super().do_GET()

    def _json_ok(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json_error(self, code, msg):
        body = json.dumps({
            "quoteSummary": {
                "result": None,
                "error": {"code": str(code), "description": msg}
            }
        }).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)


if __name__ == "__main__":
    os.chdir(BASE)
    with http.server.HTTPServer(("", PORT), Handler) as httpd:
        print(f"Serving at http://localhost:{PORT}", flush=True)
        httpd.serve_forever()
