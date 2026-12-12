import os
import sys
import json
import time
import logging
from pathlib import Path
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor

import ccxt
import numpy as np
import pandas as pd
import requests

# ============================================================
# BEST 5-INDICATOR CRYPTO BOT (Fast & Confirm)
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "coinpulse_state.json"

# --- NAYA TELEGRAM TOKEN AUR CHAT ID ---
TOKEN = "8676684186:AAFcyF0HtTs1OJ5B6IJSZKC6s4XjmvJKJP8"
CHAT_ID = "8614440597"

IST = timezone(timedelta(hours=5, minutes=30))

TIMEFRAME_ENTRY = "5m"
TIMEFRAME_CONF = "15m"

MAX_OPEN_TRADES = 5
COOLDOWN_MINUTES = 30 # 30 min gap taaki zyada signals na aayein
MAX_DAILY_LOSSES = 4
SCAN_INTERVAL = 60
LAST_UPDATE_ID = 0

# A to Z Top Liquid Coins (200+)
PAIRS = [
    "BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT", "ADA/USDT", "AVAX/USDT", 
    "DOGE/USDT", "DOT/USDT", "LINK/USDT", "MATIC/USDT", "TON/USDT", "SHIB/USDT", "LTC/USDT", 
    "BCH/USDT", "UNI/USDT", "ATOM/USDT", "ETC/USDT", "XLM/USDT", "FIL/USDT", "APT/USDT", 
    "ARB/USDT", "OP/USDT", "SUI/USDT", "NEAR/USDT", "INJ/USDT", "TIA/USDT", "SEI/USDT", 
    "RUNE/USDT", "AAVE/USDT", "MKR/USDT", "LDO/USDT", "FET/USDT", "RNDR/USDT", "AR/USDT", 
    "PEPE/USDT", "WIF/USDT", "BONK/USDT", "FLOKI/USDT", "ORDI/USDT", "1000SATS/USDT", 
    "FTM/USDT", "GALA/USDT", "SAND/USDT", "MANA/USDT", "AXS/USDT", "IMX/USDT", "STX/USDT",
    "ALGO/USDT", "VET/USDT", "GRT/USDT", "EGLD/USDT", "THETA/USDT", "RPL/USDT", "FLOW/USDT",
    "CHZ/USDT", "APE/USDT", "CRV/USDT", "SNX/USDT", "COMP/USDT", "DYDX/USDT", "ENS/USDT",
    "1INCH/USDT", "CAKE/USDT", "SUSHI/USDT", "YFI/USDT", "BAL/USDT", "KNC/USDT", "ZRX/USDT",
    "BAT/USDT", "OMG/USDT", "REN/USDT", "KSM/USDT", "WAVES/USDT", "ZEC/USDT", "DASH/USDT",
    "XMR/USDT", "NEO/USDT", "IOTA/USDT", "QTUM/USDT", "ONT/USDT", "ICX/USDT", "ZIL/USDT",
    "HBAR/USDT", "ONE/USDT", "CELO/USDT", "KAVA/USDT", "BAND/USDT", "OCEAN/USDT", "ANKR/USDT"
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

EXCHANGES = [
    ("KuCoin", ccxt.kucoinfutures({"enableRateLimit": True, "timeout": 12000})),
    ("OKX", ccxt.okx({"enableRateLimit": True, "timeout": 12000, "options": {"defaultType": "swap"}})),
    ("Binance", ccxt.binanceusdm({"enableRateLimit": True, "timeout": 12000})),
]

def now(): return datetime.now(IST)

def default_state():
    return {"date": now().strftime("%Y-%m-%d"), "daily_losses": 0, "total_signals": 0, "cooldowns": {}, "open_trades": [], "closed_trades": []}

def load_state():
    if not STATE_FILE.exists(): return default_state()
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        base = default_state()
        base.update(state)
        if base["date"] != now().strftime("%Y-%m-%d"):
            base["date"] = now().strftime("%Y-%m-%d")
            base["daily_losses"] = 0
        return base
    except Exception: return default_state()

def _json_safe(obj):
    if isinstance(obj, np.bool_): return bool(obj)
    if isinstance(obj, np.integer): return int(obj)
    if isinstance(obj, np.floating): return float(obj)
    return str(obj)

def save_state(state):
    temp = STATE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2, default=_json_safe), encoding="utf-8")
    temp.replace(STATE_FILE)

def telegram(message):
    print(message)
    if not TOKEN or not CHAT_ID: return
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", json={"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=15)
    except Exception as exc: logging.error("Telegram error: %s", exc)

def _map_symbol(ex_name, symbol):
    if ex_name in ("KuCoin", "OKX"): return symbol.replace("/USDT", "/USDT:USDT")
    return symbol

def fetch_ohlcv(symbol, timeframe, limit=100, preferred_ex=None):
    ordered = EXCHANGES
    if preferred_ex: ordered = [x for x in EXCHANGES if x[0] == preferred_ex] + [x for x in EXCHANGES if x[0] != preferred_ex]
    for ex_name, ex in ordered:
        try:
            mapped = _map_symbol(ex_name, symbol)
            raw = ex.fetch_ohlcv(mapped, timeframe=timeframe, limit=limit)
            if not raw or len(raw) < 60: continue
            df = pd.DataFrame(raw, columns=["timestamp", "open", "high", "low", "close", "volume"])
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
            for col in ["open", "high", "low", "close", "volume"]: df[col] = pd.to_numeric(df[col], errors="coerce")
            df = df.iloc[:-1].dropna().reset_index(drop=True)
            if len(df) >= 55: return df, ex_name
        except Exception: continue
    return None, None

def fetch_live_price(symbol):
    for ex_name, ex in EXCHANGES:
        try:
            ticker = ex.fetch_ticker(_map_symbol(ex_name, symbol))
            if ticker and ticker.get("last"): return float(ticker["last"])
        except Exception: continue
    return None

def add_indicators(df):
    df = df.copy()
    c, h, l, v = df["close"], df["high"], df["low"], df["volume"]
    
    # 1, 2, 3: EMAs (9, 21, 50)
    df["ema9"] = c.ewm(span=9, adjust=False).mean()
    df["ema21"] = c.ewm(span=21, adjust=False).mean()
    df["ema50"] = c.ewm(span=50, adjust=False).mean()
    
    # 4: RSI
    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    df["rsi"] = 100 - (100 / (1 + gain / loss.replace(0, np.nan)))
    
    # 5: ATR (For SL/TP)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1/14, adjust=False).mean()
    
    return df

def get_trend(df):
    if df is None or len(df) < 50: return "NEUTRAL"
    c = df.iloc[-1]
    if c.close > c.ema50: return "BULL"
    if c.close < c.ema50: return "BEAR"
    return "NEUTRAL"

def analyze(symbol):
    # 15m Trend Confirmation (Master Trend)
    df15, src = fetch_ohlcv(symbol, TIMEFRAME_CONF, limit=60)
    if df15 is None: return None
    df15 = add_indicators(df15)
    trend_15m = get_trend(df15)
    if trend_15m == "NEUTRAL": return None

    # 5m Entry
    df5, _ = fetch_ohlcv(symbol, TIMEFRAME_ENTRY, limit=80, preferred_ex=src)
    if df5 is None: return None
    df5 = add_indicators(df5)
    c5, p5 = df5.iloc[-1], df5.iloc[-2]
    
    if pd.isna(c5.atr) or c5.atr <= 0: return None

    # EMA 9/21 Crossover + RSI Filter
    bull_cross = p5.ema9 <= p5.ema21 and c5.ema9 > c5.ema21
    bear_cross = p5.ema9 >= p5.ema21 and c5.ema9 < c5.ema21

    direction = None
    if trend_15m == "BULL" and bull_cross and 45 <= c5.rsi <= 70 and c5.close > c5.open:
        direction = "LONG"
    elif trend_15m == "BEAR" and bear_cross and 30 <= c5.rsi <= 55 and c5.close < c5.open:
        direction = "SHORT"

    if not direction: return None

    lock_status = "BULLISH 🚀" if direction == "LONG" else "BEARISH 📉"

    entry = float(c5.close)
    atr_5 = float(c5.atr)

    # CHUTA SL, BADA PROFIT (Tight SL, Big Targets)
    if direction == "LONG":
        sl = entry - (0.5 * atr_5) # SL bahut paas
        t1 = entry + (1.2 * atr_5) # T1 bada
        t2 = entry + (2.5 * atr_5) # T2 bahut bada
        t3 = entry + (4.0 * atr_5) # T3 maha bada
    else:
        sl = entry + (0.5 * atr_5)
        t1 = entry - (1.2 * atr_5)
        t2 = entry - (2.5 * atr_5)
        t3 = entry - (4.0 * atr_5)

    t1_pct = abs((t1 - entry) / entry) * 100
    t2_pct = abs((t2 - entry) / entry) * 100
    t3_pct = abs((t3 - entry) / entry) * 100
    sl_pct = abs((sl - entry) / entry) * 100

    return {
        "symbol": symbol, "direction": direction, "entry": entry, "sl": sl, "t1": t1, "t2": t2, "t3": t3,
        "lock": lock_status, "t1_pct": round(t1_pct, 2), "t2_pct": round(t2_pct, 2), "t3_pct": round(t3_pct, 2), "sl_pct": round(sl_pct, 2),
        "source": src, "timestamp": float(time.time()), "hit1": False, "hit2": False
    }

def _safe_analyze(symbol):
    try: return analyze(symbol)
    except Exception: return None

def track_trades(state):
    for trade in list(state["open_trades"]):
        price = fetch_live_price(trade["symbol"])
        if price is None: continue
        is_long = trade["direction"] == "LONG"
        tag = f"<b>{trade['symbol']}</b> ({trade['direction']})"
        
        sl_hit = price <= trade["sl"] if is_long else price >= trade["sl"]
        if sl_hit:
            state["open_trades"].remove(trade)
            state["closed_trades"].append(trade)
            if trade.get("hit1"):
                state["daily_losses"] += 1 
                telegram(f"🟰 {tag}: T1 book ke baad SL hit @ <b>${format_price(price)}</b> (No Loss)!")
            else:
                state["daily_losses"] += 1
                telegram(f"❌ {tag}: SL HIT @ <b>${format_price(price)}</b> | Exit karein! (Aaj SL: {state['daily_losses']}/{MAX_DAILY_LOSSES})")
            continue
        
        if not trade["hit1"] and (price >= trade["t1"] if is_long else price <= trade["t1"]):
            trade["hit1"] = True
            trade["sl"] = trade["entry"]
            telegram(f"⚡ {tag}: <b>TARGET 1 HIT (+{trade['t1_pct']}%) @ ${format_price(price)}</b>!\n💰 50% profit book karein aur SL ko Entry par le aayein!")
        
        if trade["hit1"] and not trade["hit2"] and (price >= trade["t2"] if is_long else price <= trade["t2"]):
            trade["hit2"] = True
            telegram(f"✅ {tag}: <b>TARGET 2 HIT (+{trade['t2_pct']}%) @ ${format_price(price)}</b>!\n💰 25% aur book karein aur SL ko T1 par trail karein!")
            
            # Don't remove yet, let it run to T3
            trade["sl"] = trade["t1"] 

        if trade["hit2"] and (price >= trade["t3"] if is_long else price <= trade["t3"]):
            telegram(f"🏆 {tag}: <b>ALL TARGETS (T1, T2, T3 +{trade['t3_pct']}%) HIT @ ${format_price(price)}</b>!\n🎉 Poora profit book karke exit karein!")
            state["open_trades"].remove(trade)
            state["closed_trades"].append(trade)

def format_price(price):
    if price >= 1000: return f"{price:,.2f}"
    if price >= 1: return f"{price:.4f}"
    if price >= 0.01: return f"{price:.6f}"
    return f"{price:.8f}"

def publish_signal(state, signal):
    symbol = signal["symbol"]
    if any(t["symbol"] == symbol for t in state["open_trades"]): return
    if len(state["open_trades"]) >= MAX_OPEN_TRADES: return
    last = state["cooldowns"].get(symbol, 0)
    if time.time() - last < COOLDOWN_MINUTES * 60: return
    
    state["total_signals"] += 1
    state["open_trades"].append(signal)
    state["cooldowns"][symbol] = time.time()
    
    emoji = "🟢" if signal["direction"] == "LONG" else "🔴"
    action_line = "📈 Action: <b>BUY / LONG</b>" if signal["direction"] == "LONG" else "📉 Action: <b>SELL / SHORT</b>"
    time_str = now().strftime("%I:%M %p IST")
    
    telegram(
        f"{emoji} <b>BEST 5-INDICATOR CRYPTO SIGNAL</b>\n\n"
        f"🪙 Pair: <b>{symbol}</b>\n"
        f"{action_line}\n"
        f"🔒 <b>15-Min Lock:</b> <b>{signal['lock']}</b>\n"
        f"🎯 Entry (5m): <b>${format_price(signal['entry'])}</b>\n\n"
        f"⚡ <b>TARGET 1: ${format_price(signal['t1'])}</b> (+{signal['t1_pct']}%)\n"
        f"✅ Target 2: <b>${format_price(signal['t2'])}</b> (+{signal['t2_pct']}%)\n"
        f"🏆 Target 3: <b>${format_price(signal['t3'])}</b> (+{signal['t3_pct']}%)\n"
        f"🛡️ Stop Loss: <b>${format_price(signal['sl'])}</b> (-{signal['sl_pct']}%)\n\n"
        f"📡 Data: {signal['source']} | ⏰ {time_str}\n"
        f"💡 <i>SL bahut chhota hai, T1 bada hai. T1 hit par 50% book karein!</i>"
    )

def run_scan(state):
    if state["daily_losses"] >= MAX_DAILY_LOSSES: return
    open_symbols = {t["symbol"] for t in state["open_trades"]}
    if len(open_symbols) >= MAX_OPEN_TRADES: return
    todo = [sym for sym in PAIRS if sym not in open_symbols and (time.time() - state["cooldowns"].get(sym, 0)) >= COOLDOWN_MINUTES * 60]
    
    with ThreadPoolExecutor(max_workers=4) as pool:
        candidates = [sig for sig in pool.map(_safe_analyze, todo) if sig]
        
    for signal in candidates[:3]:
        if len(state["open_trades"]) >= MAX_OPEN_TRADES: break
        publish_signal(state, signal)

def main():
    state = load_state()
    if "--once" in sys.argv:
        run_scan(state)
        save_state(state)
        return
    if "--loop" in sys.argv:
        telegram("🚀 <b>BEST 5-INDICATOR BOT STARTED</b>\nA to Z Coins. 5m Entry + 15m Trend.")
        start_time = time.time()
        while time.time() - start_time < 840:
            try:
                if now().strftime("%Y-%m-%d") != state["date"]:
                    state["date"] = now().strftime("%Y-%m-%d")
                    state["daily_losses"] = 0
                run_scan(state)
                save_state(state)
                time.sleep(SCAN_INTERVAL)
            except KeyboardInterrupt: break
            except Exception as e: 
                logging.error(f"Error: {e}")
                time.sleep(30)
        return

if __name__ == "__main__":
    main()
