from datetime import datetime, timedelta, timezone
import yfinance as yf

TR_TZ = timezone(timedelta(hours=3))

SYMBOL_ALIASES = {
    "dolar": "USDTRY=X",
    "usd": "USDTRY=X",
    "usdtry": "USDTRY=X",
    "euro": "EURTRY=X",
    "eur": "EURTRY=X",
    "eurtry": "EURTRY=X",
    "sterlin": "GBPTRY=X",
    "gbp": "GBPTRY=X",
    "altin": "GC=F",
    "altın": "GC=F",
    "ons altin": "GC=F",
    "gumus": "SI=F",
    "gümüş": "SI=F",
    "bist": "XU100.IS",
    "bist100": "XU100.IS",
    "bist 100": "XU100.IS",
    "xu100": "XU100.IS",
    "nasdaq": "^IXIC",
    "sp500": "^GSPC",
    "s&p500": "^GSPC",
    "bitcoin": "BTC-USD",
    "btc": "BTC-USD",
    "ethereum": "ETH-USD",
    "eth": "ETH-USD",
    "nvidia": "NVDA",
    "apple": "AAPL",
    "microsoft": "MSFT",
    "tesla": "TSLA",
    "amazon": "AMZN",
    "google": "GOOGL",
    "meta": "META",
}


def _resolve_symbol(raw: str) -> str:
    key = (raw or "").strip().lower()
    if key in SYMBOL_ALIASES:
        return SYMBOL_ALIASES[key]
    return raw.strip().upper()


def get_market_data(symbol: str) -> dict:
    """Yahoo Finance üzerinden güncel fiyat, günlük değişim ve 52 haftalık dip/tepe bilgisini döner."""
    sym = _resolve_symbol(symbol)
    if not sym:
        return {"ok": False, "error": "Sembol boş olamaz."}

    try:
        ticker = yf.Ticker(sym)
        hist = ticker.history(period="5d", interval="1d")
        if hist.empty:
            return {"ok": False, "error": f"'{sym}' için veri bulunamadı."}

        last_price = float(hist["Close"].iloc[-1])
        prev_close = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else last_price
        change = last_price - prev_close
        change_pct = (change / prev_close * 100) if prev_close else 0.0

        last_ts = hist.index[-1]
        if hasattr(last_ts, "to_pydatetime"):
            dt = last_ts.to_pydatetime()
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            as_of = dt.astimezone(TR_TZ).strftime("%d.%m.%Y %H:%M")
        else:
            as_of = str(last_ts)

        currency = ""
        week52_high = None
        week52_low = None
        try:
            fi = ticker.fast_info
            currency = getattr(fi, "currency", "") or ""
            last_fi = getattr(fi, "last_price", None)
            if last_fi is not None:
                last_price = float(last_fi)
                change = last_price - prev_close
                change_pct = (change / prev_close * 100) if prev_close else 0.0
            week52_high = getattr(fi, "year_high", None)
            week52_low = getattr(fi, "year_low", None)
        except Exception:
            pass

        return {
            "ok": True,
            "symbol": sym,
            "price": round(last_price, 4),
            "currency": currency,
            "previous_close": round(prev_close, 4),
            "change": round(change, 4),
            "change_pct": round(change_pct, 2),
            "week52_high": round(float(week52_high), 4) if week52_high is not None else None,
            "week52_low": round(float(week52_low), 4) if week52_low is not None else None,
            "as_of": as_of,
            "note": "BIST ve bazı borsalarda veri 15 dk gecikmeli veya son kapanış olabilir.",
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}
