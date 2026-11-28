import os, json, time, datetime as dt
import numpy as np
import pandas as pd
import requests
import ccxt

CFG = {
    "exchange": "kucoin",
    "top_n": 30,                  # Top 30 coins scan honge
    "timeframe": "15m",           # 15m candle (har 15 min mein fast scan!)
    "lookback": 12,               # 12 candles ka high/low breakout
    "vol_mult": 1.2,              # 1.2x volume surge
    "atr_sl": 1.5,                # SL = 1.5 x ATR
    "rr": (1.5, 3.0, 5.0),        # Target 1, Target 2, Target 3
    "capital": 1000.0,            # USDT
    "risk_pct": 1.0,              # 1% risk per trade
    "expiry_h": 24,               # 24 ghante max hold
    "telegram_token": "8676684186:AAFcyF0HtTs1OJ5B6IJSZKC6s4XjmvJKJP8",
    "telegram_chat_id": "8614440597",
    "state_file": "crypto_simple_state.json",
}

TFSEC = {"15m": 900, "1h": 3600, "4h": 14400}
STABLES = {"USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "USDS", "PYUSD", "BUSD", "USDD", "USDP", "FRAX", "USD1"}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

def now_ist():
    return dt.datetime.now(IST).replace(tzinfo=None)

def cg(path, **params):
    r = requests.get("https://api.coingecko.com/api/v3" + path, params=params, timeout=15)
    r.raise_for_status()
    return r.json()

def get_top(n):
    rows = cg("/coins/markets", vs_currency="usd", order="market_cap_desc", per_page=min(n + 30, 250), page=1)
    out = [
        r for r in rows
        if r["symbol"].upper() not in STABLES
        and not any(w in r["id"] for w in ("wrapped", "staked", "bridged", "wsteth", "weth"))
    ]
    return out[:n]

_ex = None
def exchange():
    global _ex
    if _ex is None:
        _ex = getattr(ccxt, CFG["exchange"])({"enableRateLimit": True})
        _ex.load_markets()
    return _ex

def ohlcv(pair, tf, limit=120):
    rows = exchange().fetch_ohlcv(pair, tf, limit=limit)
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
    df.index = pd.to_datetime(df.pop("ts"), unit="ms")
    return df

def last_price(pair):
    return float(exchange().fetch_ticker(pair)["last"])

def has_pair(pair):
    return pair in exchange().markets

def prep(df):
    d, c, L = df.copy(), df["close"], CFG["lookback"]
    dl = c.diff()
    g = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    l = (-dl.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    d["rsi"] = 100 - 100 / (1 + g / l.replace(0, np.nan))
    tr = pd.concat([d.high - d.low, (d.high - c.shift()).abs(), (d.low - c.shift()).abs()], axis=1).max(axis=1)
    d["atr
