from flask import Flask, jsonify, render_template
from flask_cors import CORS
import yfinance as yf
import requests
import threading
from datetime import datetime, timezone

app = Flask(__name__)
CORS(app)

INDICES = {
    "US": [
        {"symbol": "^GSPC",  "name": "S&P 500"},
        {"symbol": "^DJI",   "name": "Dow Jones"},
        {"symbol": "^IXIC",  "name": "NASDAQ"},
        {"symbol": "^NDX",   "name": "NASDAQ-100"},
        {"symbol": "XLK",    "name": "S&P 500 IT"},
        {"symbol": "PSCT",   "name": "Tech Small Cap"},
        {"symbol": "^RUT",   "name": "Russell 2000"},
        {"symbol": "^VIX",   "name": "VIX"},
    ],
    "KRX": [
        {"symbol": "^KS11",  "name": "KOSPI"},
        {"symbol": "^KQ11",  "name": "KOSDAQ"},
    ],
    "India": [
        {"symbol": "^NSEI",        "name": "NIFTY 50"},
        {"symbol": "^BSESN",       "name": "SENSEX"},
        {"symbol": "^NSEBANK",     "name": "NIFTY Bank"},
        {"symbol": "^CNXIT",       "name": "NIFTY IT"},
        {"symbol": "^CNXAUTO",     "name": "NIFTY Auto"},
        {"symbol": "GIFT_NIFTY",   "name": "GIFT Nifty", "custom": "gift_nifty"},
    ],
    "Commodities": [
        {"symbol": "GC=F",  "name": "Gold"},
        {"symbol": "SI=F",  "name": "Silver"},
        {"symbol": "CL=F",  "name": "WTI Crude"},
        {"symbol": "BZ=F",  "name": "Brent Crude"},
        {"symbol": "NG=F",  "name": "Natural Gas"},
    ],
    "Bonds": [
        {"symbol": "^TNX",          "name": "US 10Y Yield",    "unit": "%"},
        {"symbol": "^FVX",          "name": "US 5Y Yield",     "unit": "%"},
        {"symbol": "^IRX",          "name": "US 3M T-Bill",    "unit": "%"},
        {"symbol": "EBBETF0430.NS", "name": "IN Bond ETF 2030"},
        {"symbol": "EBBETF0431.NS", "name": "IN Bond ETF 2031"},
    ],
}

# ── NSE session for GIFT Nifty ───────────────────────────────────────────────
_nse_session = None
_nse_lock = threading.Lock()

def _get_nse_session():
    global _nse_session
    with _nse_lock:
        if _nse_session is None:
            s = requests.Session()
            s.headers.update({
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
                "Accept": "application/json",
                "Referer": "https://www.nseindia.com/",
            })
            try:
                s.get("https://www.nseindia.com/", timeout=10)
            except Exception:
                pass
            _nse_session = s
        return _nse_session

def fetch_gift_nifty():
    try:
        session = _get_nse_session()
        r = session.get(
            "https://www.nseindia.com/api/liveEquity-derivatives?index=nse50_fut",
            timeout=10,
        )
        contracts = [d for d in r.json()["data"] if d.get("instrumentType") == "FUTIDX"]
        if not contracts:
            return None
        c = contracts[0]
        price = float(c["lastPrice"])
        prev  = float(c.get("previousClose") or c.get("prevClose") or price)
        chg   = float(c.get("change") or (price - prev))
        chg_p = float(c.get("pChange") or ((chg / prev * 100) if prev else 0))
        return {
            "price": round(price, 2),
            "change": round(chg, 2),
            "change_pct": round(chg_p, 2),
            "market_time": None,  # NSE doesn't expose this in the futures API
            "note": c.get("contract", ""),
        }
    except Exception:
        global _nse_session
        _nse_session = None  # reset session on failure
        return None


# ── yfinance fetcher ─────────────────────────────────────────────────────────
def fetch_index(symbol):
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="2d")
        if len(hist) >= 2:
            price     = float(hist["Close"].iloc[-1])
            prev_close = float(hist["Close"].iloc[-2])
        elif len(hist) == 1:
            price = prev_close = float(hist["Close"].iloc[-1])
        else:
            return None

        change     = price - prev_close
        change_pct = (change / prev_close) * 100 if prev_close else 0

        market_time = None
        try:
            market_time = ticker.history_metadata.get("regularMarketTime")
        except Exception:
            pass

        return {
            "price":      round(price, 2),
            "change":     round(change, 2),
            "change_pct": round(change_pct, 2),
            "market_time": market_time,
        }
    except Exception:
        return None


# ── Routes ───────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/markets")
def markets():
    result = {}
    for region, indices in INDICES.items():
        result[region] = []
        for idx in indices:
            if idx.get("custom") == "gift_nifty":
                data = fetch_gift_nifty()
            else:
                data = fetch_index(idx["symbol"])
            result[region].append({
                "symbol": idx["symbol"],
                "name":   idx["name"],
                "unit":   idx.get("unit", ""),
                "data":   data,
            })
    return jsonify({
        "markets": result,
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    })


@app.route("/api/history")
def history():
    result = {}
    for region, indices in INDICES.items():
        for idx in indices:
            symbol = idx["symbol"]
            if idx.get("custom"):
                result[symbol] = []
                continue
            try:
                ticker = yf.Ticker(symbol)
                hist = ticker.history(period="10d", interval="1d")
                if not hist.empty:
                    result[symbol] = [
                        {
                            "date":  str(hist.index[i].date()),
                            "close": round(float(hist["Close"].iloc[i]), 2),
                        }
                        for i in range(len(hist))
                    ][-7:]
                else:
                    result[symbol] = []
            except Exception:
                result[symbol] = []
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
