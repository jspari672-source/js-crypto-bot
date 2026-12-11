import os
import json
import time
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
import requests
import ccxt

TELEGRAM_TOKEN = "8676684186:AAFcyF0HtTs1OJ5B6IJSZKC6s4XjmvJKJP8"
TELEGRAM_CHAT_ID = "8614440597"

CFG = {
    "bot_name": "JS CRYPTO BOT",
    "tf_sniper": "5m",
    "tf_swing": "15m",
    "tf_mid": "30m",
    "start_hour": 10,
    "end_hour": 18,
    "max_daily_signals": 10,
    "max_open": 8,
    "max_daily_sl": 4,
    "cooldown_min": 90,
    "expiry_h": 24,
    "capital": 1000.0,
    "risk_pct": 1.0,
    "telegram_token": (os.getenv("TELEGRAM_TOKEN") or TELEGRAM_TOKEN).strip(),
    "telegram_chat_id": (os.getenv("TELEGRAM_CHAT_ID") or TELEGRAM_CHAT_ID).strip(),
    "state_file": "crypto_simple_state.json",
}

# A-to-Z All CoinDCX & CoinSwitch Liquid USDT Pairs (Futures & Spot)
PAIRS = [
    # 1000-Multiplier Meme / Micro Pairs
    "1000BONK/USDT", "1000CAT/USDT", "1000FLOKI/USDT", "1000LUNC/USDT",
    "1000PEPE/USDT", "1000RATS/USDT", "1000SATS/USDT", "1000SHIB/USDT",
    "1000WHY/USDT", "1000X/USDT", "1000XEC/USDT",
    # A
    "AAVE/USDT", "ACE/USDT", "ACH/USDT", "ACT/USDT", "ADA/USDT", "AEVO/USDT",
    "AGLD/USDT", "AI/USDT", "ALGO/USDT", "ALICE/USDT", "ALPHA/USDT", "ALT/USDT",
    "ANKR/USDT", "APE/USDT", "API3/USDT", "APT/USDT", "AR/USDT", "ARB/USDT",
    "ARKM/USDT", "ASTR/USDT", "ATOM/USDT", "AUCTION/USDT", "AVAX/USDT", "AXL/USDT", "AXS/USDT",
    # B
    "BANANA/USDT", "BAND/USDT", "BAT/USDT", "BCH/USDT", "BEAMX/USDT",
    "BEL/USDT", "BICO/USDT", "BIGTIME/USDT", "BLUR/USDT", "BNB/USDT", "BOME/USDT",
    "BONK/USDT", "BRETT/USDT", "BSV/USDT", "BTC/USDT",
    # C
    "C98/USDT", "CAKE/USDT", "CATI/USDT", "CELO/USDT", "CELR/USDT", "CFX/USDT",
    "CHR/USDT", "CHZ/USDT", "CKB/USDT", "COMP/USDT", "CORE/USDT", "COTI/USDT",
    "CRV/USDT", "CTSI/USDT", "CYBER/USDT",
    # D
    "DASH/USDT", "DENT/USDT", "DOGE/USDT", "DOGS/USDT", "DOT/USDT", "DYDX/USDT", "DYM/USDT",
    # E
    "EDU/USDT", "EGLD/USDT", "EIGEN/USDT", "ENA/USDT", "ENJ/USDT", "ENS/USDT",
    "ETC/USDT", "ETH/USDT", "ETHFI/USDT",
    # F
    "FET/USDT", "FIL/USDT", "FLOKI/USDT", "FLOW/USDT", "FXS/USDT",
    # G
    "GALA/USDT", "GAS/USDT", "GLM/USDT", "GMT/USDT", "GMX/USDT", "GOAT/USDT",
    "GRASS/USDT", "GRT/USDT",
    # H
    "HBAR/USDT", "HIFI/USDT", "HIGH/USDT", "HMSTR/USDT", "HOOK/USDT", "HOT/USDT",
    # I
    "ICP/USDT", "ICX/USDT", "ID/USDT", "IMX/USDT", "INJ/USDT", "IO/USDT",
    "IOST/USDT", "IOTA/USDT", "IOTX/USDT",
    # J
    "JASMY/USDT", "JTO/USDT", "JUP/USDT",
    # K
    "KAS/USDT", "KAVA/USDT", "KNC/USDT", "KSM/USDT",
    # L
    "LDO/USDT", "LINK/USDT", "LISTA/USDT", "LPT/USDT", "LQTY/USDT", "LRC/USDT",
    "LTC/USDT", "LUNA2/USDT",
    # M
    "MAGIC/USDT", "MANA/USDT", "MANTA/USDT", "MASK/USDT", "ME/USDT",
    "MEME/USDT", "METIS/USDT", "MEW/USDT", "MINA/USDT", "MKR/USDT", "MOODENG/USDT", "MOVE/USDT",
    # N
    "NEAR/USDT", "NEIRO/USDT", "NEO/USDT", "NFP/USDT", "NOT/USDT", "NTRN/USDT",
    # O
    "OM/USDT", "ONDO/USDT", "ONE/USDT", "ONT/USDT", "OP/USDT", "ORDI/USDT",
    # P
    "PENDLE/USDT", "PEOPLE/USDT", "PEPE/USDT", "PIXEL/USDT", "PNUT/USDT", "POL/USDT",
    "POPCAT/USDT", "PORTAL/USDT", "PYTH/USDT",
    # Q - R
    "QNT/USDT", "QTUM/USDT", "RARE/USDT", "RDNT/USDT", "RENDER/USDT", "REZ/USDT",
    "RLC/USDT", "ROSE/USDT", "RSR/USDT", "RUNE/USDT", "RVN/USDT",
    # S
    "S/USDT", "SAGA/USDT", "SAND/USDT", "SCR/USDT", "SEI/USDT", "SFP/USDT", "SHIB/USDT",
    "SKL/USDT", "SNX/USDT", "SOL/USDT", "SPELL/USDT", "SSV/USDT", "STORJ/USDT",
    "STRK/USDT", "STX/USDT", "SUI/USDT", "SUN/USDT", "SUPER/USDT", "SUSHI/USDT", "SXP/USDT",
    # T
    "TAO/USDT", "THETA/USDT", "TIA/USDT", "TLM/USDT", "TON/USDT", "TRB/USDT",
    "TRU/USDT", "TRX/USDT", "TURBO/USDT", "TWT/USDT",
    # U - V - W - X - Y - Z
    "UMA/USDT", "UNI/USDT", "USTC/USDT", "VANRY/USDT", "VET/USDT", "VIRTUAL/USDT",
    "W/USDT", "WIF/USDT", "WLD/USDT", "WOO/USDT", "XAI/USDT", "XLM/USDT",
    "XRP/USDT", "XTZ/USDT", "YFI/USDT", "YGG/USDT", "ZEC/USDT", "ZEN/USDT",
    "ZETA/USDT", "ZIL/USDT", "ZK/USDT", "ZRO/USDT", "ZRX/USDT"
]

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

def now_ist():
    return dt.datetime.now(IST).replace(tzinfo=None)

def today_str():
    return now_ist().strftime("%Y-%m-%d")

# ============================================================
# EXCHANGE & MARKET DATA (MULTI-EXCHANGE FALLBACK)
# ============================================================

EXCHANGES = [
    ("KuCoin", ccxt.kucoinfutures({"enableRateLimit": True, "timeout": 12000})),
    ("OKX", ccxt.okx({"enableRateLimit": True, "timeout": 12000, "options": {"defaultType": "swap"}})),
    ("Binance", ccxt.binanceusdm({"enableRateLimit": True, "timeout": 12000})),
]

def _map_symbol(ex_name, symbol):
    if ex_name in ("KuCoin", "OKX"):
        return symbol.replace("/USDT", "/USDT:USDT")
    return symbol

def fetch_ohlcv(pair, tf, limit=90, pref_ex=None):
    ordered = EXCHANGES
    if pref_ex:
        ordered = [x for x in EXCHANGES if x[0] == pref_ex] + [x for x in EXCHANGES if x[0] != pref_ex]

    for ex_name, ex in ordered:
        try:
            mapped = _map_symbol(ex_name, pair)
            rows = ex.fetch_ohlcv(mapped, tf, limit=limit)
            if not rows or len(rows) < 60:
                continue
            df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
            df.index = pd.to_datetime(df.pop("ts"), unit="ms")
            df = df.iloc[:-1].dropna()
            if len(df) >= 55:
                return df, ex_name
        except Exception:
            continue
    return None, None

def last_price(pair, pref_ex=None):
    ordered = EXCHANGES
    if pref_ex:
        ordered = [x for x in EXCHANGES if x[0] == pref_ex] + [x for x in EXCHANGES if x[0] != pref_ex]

    for ex_name, ex in ordered:
        try:
            mapped = _map_symbol(ex_name, pair)
            px = ex.fetch_ticker(mapped).get("last")
            if px:
                return float(px)
        except Exception:
            continue
    return None

# ============================================================
# INDICATORS & SMART MONEY CONCEPTS (SMC) KNOWLEDGE
# ============================================================

def prep(df):
    d = df.copy()
    c, h, l, v = d["close"], d["high"], d["low"], d["volume"]

    for p in (9, 15, 20, 21, 50):
        d[f"ema{p}"] = c.ewm(span=p, adjust=False).mean()

    d["macd"] = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    d["macd_sig"] = d["macd"].ewm(span=9, adjust=False).mean()

    dl = c.diff()
    g = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    ls = (-dl.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    d["rsi"] = 100 - 100 / (1 + g / ls.replace(0, np.nan))

    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    d["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()

    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0), index=d.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0), index=d.index)
    pdi = 100 * pdm.ewm(alpha=1 / 14).mean() / d["atr"].replace(0, np.nan)
    mdi = 100 * mdm.ewm(alpha=1 / 14).mean() / d["atr"].replace(0, np.nan)
    d["adx"] = (100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)).ewm(alpha=1 / 14).mean()

    d["vavg"] = v.rolling(20).mean()
    d["vol_x"] = v / d["vavg"].replace(0, np.nan)
    d["sup10"] = l.rolling(10).min().shift(1)
    d["res10"] = h.rolling(10).max().shift(1)

    # Supertrend (10, 3)
    hl2 = (h + l) / 2.0
    ub, lb = (hl2 + 3.0 * d["atr"]).copy(), (hl2 - 3.0 * d["atr"]).copy()
    st = pd.Series(1, index=d.index)
    for i in range(1, len(d)):
        if not (ub.iloc[i] < ub.iloc[i - 1] or c.iloc[i - 1] > ub.iloc[i - 1]):
            ub.iloc[i] = ub.iloc[i - 1]
        if not (lb.iloc[i] > lb.iloc[i - 1] or c.iloc[i - 1] < lb.iloc[i - 1]):
            lb.iloc[i] = lb.iloc[i - 1]
        if st.iloc[i - 1] == 1:
            st.iloc[i] = -1 if c.iloc[i] < lb.iloc[i] else 1
        else:
            st.iloc[i] = 1 if c.iloc[i] > ub.iloc[i] else -1
    d["st"] = st
    return d

def htf_bias(df, lookback=36):
    if df is None or len(df) < 52:
        return "NEUTRAL", None, None, None
    r = df.iloc[-1]
    if pd.isna(r["ema21"]) or pd.isna(r["ema50"]) or pd.isna(r["atr"]):
        return "NEUTRAL", None, None, None
    wall_hi = float(df["high"].iloc[-lookback:-1].max())
    wall_lo = float(df["low"].iloc[-lookback:-1].min())
    atr_v = float(r["atr"])
    if r["close"] > r["ema50"] and r["ema21"] > r["ema50"]:
        return "BULL", wall_hi, wall_lo, atr_v
    if r["close"] < r["ema50"] and r["ema21"] < r["ema50"]:
        return "BEAR", wall_hi, wall_lo, atr_v
    return "NEUTRAL", wall_hi, wall_lo, atr_v

def detect_5m_smc(d5):
    c, p = d5.iloc[-1], d5.iloc[-2]
    pb, cb = abs(p.close - p.open), abs(c.close - c.open)

    bull_sweep = (((c.low < c.sup10 and c.close > c.sup10) or (p.low < p.sup10 and p.close > p.sup10)) and c.close > c.open)
    bear_sweep = (((c.high > c.res10 and c.close < c.res10) or (p.high > p.res10 and p.close < p.res10)) and c.close < c.open)

    bull_eng = (pb > 0 and p.close < p.open and c.close > c.open and c.open <= p.close and c.close >= p.open and cb >= 1.05 * pb)
    bear_eng = (pb > 0 and p.close > p.open and c.close < c.open and c.open >= p.close and c.close <= p.open and cb >= 1.05 * pb)

    bull_fvg = bear_fvg = False
    for idx in range(len(d5) - 7, len(d5) - 2):
        if idx >= 2:
            c1, c3 = d5.iloc[idx - 2], d5.iloc[idx]
            if c3.low > c1.high and c.low <= c3.low and c.close > c1.high and c.close > c.open:
                bull_fvg = True
            if c3.high < c1.low and c.high >= c3.high and c.close < c1.low and c.close < c.open:
                bear_fvg = True

    sh, sl = d5["high"].iloc[-20:-2].max(), d5["low"].iloc[-20:-2].min()
    bull_bos = (c.close > sh and p.close <= sh and c.close > c.open)
    bear_bos = (c.close < sl and p.close >= sl and c.close < c.open)

    ema_bull = (((p.ema9 <= p.ema15 and c.ema9 > c.ema15) or (c.ema9 > c.ema15 and c.low <= c.ema20 and c.close > c.ema9)) and c.close > c.open)
    ema_bear = (((p.ema9 >= p.ema15 and c.ema9 < c.ema15) or (c.ema9 < c.ema15 and c.high >= c.ema20 and c.close < c.ema9)) and c.close < c.open)

    bull_tags = [t for ok, t in [(bull_sweep, "SMC Sweep"), (bull_eng, "Engulfing"), (bull_fvg, "FVG Bounce"), (bull_bos, "5m BOS"), (ema_bull, "EMA Bounce")] if ok]
    bear_tags = [t for ok, t in [(bear_sweep, "SMC Sweep"), (bear_eng, "Engulfing"), (bear_fvg, "FVG Bounce"), (bear_bos, "5m BOS"), (ema_bear, "EMA Bounce")] if ok]
    return bull_tags, bear_tags

# ============================================================
# SIGNAL ENGINE (15M + 30M TREND -> 5M SNIPER + REVERSAL WALL)
# ============================================================

def analyze_pair(pair):
    df15, src = fetch_ohlcv(pair, CFG["tf_swing"], limit=80)
    if df15 is None:
        return None
    df30, _ = fetch_ohlcv(pair, CFG["tf_mid"], limit=75, pref_ex=src)
    if df30 is None:
        return None

    d15, d30 = prep(df15), prep(df30)
    b15, hi15, lo15, atr15 = htf_bias(d15, lookback=40)
    b30, hi30, lo30, _ = htf_bias(d30, lookback=32)

    if not ((b15 == "BULL" and b30 == "BULL") or (b15 == "BEAR" and b30 == "BEAR")):
        return None

    df5, _ = fetch_ohlcv(pair, CFG["tf_sniper"], limit=80, pref_ex=src)
    if df5 is None:
        return None
    d5 = prep(df5)
    c5 = d5.iloc[-1]

    req = ["ema9", "ema15", "ema20", "ema50", "macd", "macd_sig", "rsi", "atr", "adx", "vol_x", "st"]
    if any(pd.isna(c5[k]) for k in req) or c5.atr <= 0 or not atr15 or atr15 <= 0:
        return None

    # Anti-FOMO check
    rng, body = c5.high - c5.low, abs(c5.close - c5.open)
    if rng <= 0 or (body / rng) < 0.30 or body > 2.4 * c5.atr or abs(c5.close - c5.ema20) > 2.0 * c5.atr:
        return None

    bull_tags, bear_tags = detect_5m_smc(d5)

    is_long = (
        b15 == "BULL" and len(bull_tags) > 0 and c5.close > c5.open and c5.close > c5.ema50
        and c5.st == 1 and c5.macd > c5.macd_sig and (42 <= c5.rsi <= 70)
        and c5.adx >= 14 and c5.vol_x >= 1.05
    )
    is_short = (
        b15 == "BEAR" and len(bear_tags) > 0 and c5.close < c5.open and c5.close < c5.ema50
        and c5.st == -1 and c5.macd < c5.macd_sig and (30 <= c5.rsi <= 58)
        and c5.adx >= 14 and c5.vol_x >= 1.05
    )

    if not is_long and not is_short:
        return None

    d = 1 if is_long else -1
    e, atr5 = float(c5.close), float(c5.atr)

    if d == 1:
        walls = [w for w in (hi15, hi30) if w is not None and w > e]
        wall = min(walls) if walls else (e + 4.0 * atr15)
        room = wall - e
        if room < 1.05 * atr15:
            return None
        sl = max(e - 2.2 * atr5, e - 1.20 * atr15)
        t1 = e + 0.95 * atr15
        t2 = min(e + 1.80 * atr15, wall - 0.20 * atr15)
        t3 = min(e + 2.75 * atr15, wall - 0.05 * atr15)
        if t2 <= t1:
            t2 = e + 1.50 * atr15
        if t3 <= t2:
            t3 = t2 + 0.70 * atr15
    else:
        floors = [f for f in (lo15, lo30) if f is not None and f < e]
        wall = max(floors) if floors else (e - 4.0 * atr15)
        room = e - wall
        if room < 1.05 * atr15:
            return None
        sl = min(e + 2.2 * atr5, e + 1.20 * atr15)
        t1 = e - 0.95 * atr15
        t2 = max(e - 1.80 * atr15, wall + 0.20 * atr15)
        t3 = max(e - 2.75 * atr15, wall + 0.05 * atr15)
        if t2 >= t1:
            t2 = e - 1.50 * atr15
        if t3 >= t2:
            t3 = t2 - 0.70 * atr15

    t1_pct = abs(t1 - e) / e * 100
    t2_pct = abs(t2 - e) / e * 100
    t3_pct = abs(t3 - e) / e * 100
    sl_pct = abs(e - sl) / e * 100

    if t1_pct < 0.45:
        return None

    tags = bull_tags if d == 1 else bear_tags
    score = round(min(8.2 + (0.6 if len(tags) >= 2 else 0) + (0.4 if c5.vol_x >= 1.3 else 0) + (0.3 if room >= 2.2 * atr15 else 0), 10.0), 1)
    risk = abs(e - sl)
    qty = (CFG["capital"] * CFG["risk_pct"] / 100.0) / max(risk, 1e-9)

    return {
        "id": f"{pair}|{d}|{d5.index[-1]}",
        "pair": pair,
        "dir": d,
        "title": "SNIPER LONG" if d == 1 else "SNIPER SHORT",
        "entry": e,
        "sl": float(sl),
        "t1": float(t1),
        "t2": float(t2),
        "t3": float(t3),
        "wall": float(wall),
        "t1_pct": round(t1_pct, 2),
        "t2_pct": round(t2_pct, 2),
        "t3_pct": round(t3_pct, 2),
        "sl_pct": round(sl_pct, 2),
        "score": score,
        "trigger": " + ".join(tags[:3]),
        "vol_x": round(float(c5.vol_x), 1),
        "rsi": round(float(c5.rsi), 0),
        "qty": float(qty),
        "ex": src,
        "stage": 0,
        "date": today_str(),
        "born": time.time(),
    }

def _safe_analyze(pair):
    try:
        return analyze_pair(pair)
    except Exception:
        return None

# ============================================================
# FORMATTING, STATE & DAILY REPORT (10 AM - 6 PM IST)
# ============================================================

def fp(x):
    if x >= 1000:
        return f"{x:,.2f}"
    if x >= 1:
        return f"{x:.4f}"
    if x >= 0.01:
        return f"{x:.6f}"
    return f"{x:.8f}"

def fmt(s):
    wall_txt = "Resistance Wall" if s["dir"] > 0 else "Support Wall"
    trend_txt = "BULL" if s["dir"] > 0 else "BEAR"
    return (
        f"{'🟢' if s['dir'] > 0 else '🔴'} [{CFG['bot_name']}] {s['title']} | {s['pair']} (CoinDCX / CoinSwitch)\n"
        f"Score: {s['score']}/10 | 15m+30m: ALL {trend_txt} | 5m Entry\n"
        f"Entry: {fp(s['entry'])} | Leverage: 3x-5x Isolated\n"
        f"STOP-LOSS: {fp(s['sl'])} (-{s['sl_pct']:.2f}%)\n"
        f"T1: {fp(s['t1'])} (+{s['t1_pct']:.2f}%) | T2: {fp(s['t2'])} (+{s['t2_pct']:.2f}%) | T3: {fp(s['t3'])} (+{s['t3_pct']:.2f}%)\n"
        f"{wall_txt}: {fp(s['wall'])}\n"
        f"Trigger: {s['trigger']} | Vol: {s['vol_x']}x | RSI: {s['rsi']:.0f} | Data: {s['ex']}\n"
        f"Size ({CFG['risk_pct']}% risk): {s['qty']:.5g} {s['pair'].split('/')[0]} (~{s['qty'] * s['entry']:.0f} USDT)"
    )

def notify(msg):
    print(f"[{now_ist():%d-%b %H:%M}] {msg}\n")
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{CFG['telegram_token']}/sendMessage",
            data={"chat_id": CFG["telegram_chat_id"], "text": msg},
            timeout=10
        )
        if not r.ok:
            print("Telegram API failed:", r.text)
    except Exception as e:
        print("Telegram error:", e)

def fresh_stats():
    return {
        "signals": 0,
        "t1": 0,
        "t2": 0,
        "t3": 0,
        "sl": 0,
        "be": 0,
        "net_pct": 0.0,
        "started_sent": False,
        "report_sent": False,
    }

def new_state():
    return {
        "date": today_str(),
        "stats": fresh_stats(),
        "sent": [],
        "open": [],
        "cooldowns": {},
        "history": [],
    }

def load_state():
    st = new_state()
    if os.path.exists(CFG["state_file"]):
        try:
            with open(CFG["state_file"]) as f:
                saved = json.load(f)
            st.update(saved)
        except Exception:
            pass
    if st.get("date") != today_str():
        st["date"] = today_str()
        st["stats"] = fresh_stats()
    else:
        st["stats"] = {**fresh_stats(), **st.get("stats", {})}
    return st

def save_state(st):
    with open(CFG["state_file"], "w") as f:
        json.dump(st, f, indent=1)

def record_exit(st, s, result_label, realized_pct):
    st["open"] = [o for o in st["open"] if o["id"] != s["id"]]
    st["history"] = (st["history"] + [{
        "pair": s["pair"],
        "result": result_label,
        "pnl_pct": round(realized_pct, 2),
        "at": str(now_ist())
    }])[-200:]
    st["stats"]["net_pct"] = round(st["stats"]["net_pct"] + realized_pct, 2)

def track(st):
    for s in list(st["open"]):
        px = last_price(s["pair"], s.get("ex"))
        if px is None:
            continue
        d, p = s["dir"], s["pair"]
        t1_pct = s.get("t1_pct", abs(s["t1"] - s["entry"]) / s["entry"] * 100)
        t2_pct = s.get("t2_pct", abs(s["t2"] - s["entry"]) / s["entry"] * 100)
        t3_pct = s.get("t3_pct", abs(s["t3"] - s["entry"]) / s["entry"] * 100)
        sl_pct = s.get("sl_pct", abs(s["entry"] - s["sl"]) / s["entry"] * 100)

        # Check Stop-Loss / Trailing SL
        if px * d <= s["sl"] * d:
            stg = s["stage"]
            if stg == 0:
                st["stats"]["sl"] += 1
                notify(f"🛑 [{CFG['bot_name']}] STOP-LOSS HIT | {p} | Price ~{fp(px)} (-{sl_pct:.2f}%) | Position band karein.")
                record_exit(st, s, "SL", -sl_pct)
            elif stg == 1:
                st["stats"]["be"] += 1
                locked = round(0.5 * t1_pct, 2)
                notify(f"🟡 [{CFG['bot_name']}] BREAKEVEN EXIT | {p} | Price ~{fp(px)} (T1 50% profit +{locked}% safe) | Exit karein.")
                record_exit(st, s, "T1 + BE", locked)
            else:
                locked = round(0.5 * t1_pct + 0.25 * t2_pct + 0.25 * t1_pct, 2)
                notify(f"🟢 [{CFG['bot_name']}] TRAILING SL HIT (Profit Lock) | {p} | Price ~{fp(px)} (+{locked}%) | Exit karein.")
                record_exit(st, s, "T2 + Trail SL", locked)
            continue

        # Check Targets T1 -> T2 -> T3
        while s["stage"] < 3 and px * d >= s[f"t{s['stage'] + 1}"] * d:
            s["stage"] += 1
            n = s["stage"]
            if n == 1:
                s["sl"] = s["entry"]
                st["stats"]["t1"] += 1
                notify(f"🎯 [{CFG['bot_name']}] TARGET 1 HIT (+{t1_pct:.2f}%) | {p} | Price ~{fp(px)} | 50% book karein, SL entry par layein.")
            elif n == 2:
                s["sl"] = s["t1"]
                st["stats"]["t2"] += 1
                notify(f"🎯 [{CFG['bot_name']}] TARGET 2 HIT (+{t2_pct:.2f}%) | {p} | Price ~{fp(px)} | 25% aur book karein, SL T1 par layein.")
            elif n == 3:
                st["stats"]["t3"] += 1
                total_gain = round(0.5 * t1_pct + 0.25 * t2_pct + 0.25 * t3_pct, 2)
                notify(f"🏆 [{CFG['bot_name']}] TARGET 3 HIT (+{t3_pct:.2f}%) | {p} | Price ~{fp(px)} | Reversal wall se pehle poora exit!")
                record_exit(st, s, "ALL T1-T3 HIT", total_gain)
                break

        if s["stage"] < 3 and time.time() - s["born"] > CFG["expiry_h"] * 3600:
            notify(f"⏰ [{CFG['bot_name']}] TIME EXIT | {p} | 24h poore hue, position review karein.")
            record_exit(st, s, "Expired", 0.0)

def scan(st):
    if st["stats"]["signals"] >= CFG["max_daily_signals"]:
        return
    if st["stats"]["sl"] >= CFG["max_daily_sl"]:
        return
    if len(st["open"]) >= CFG["max_open"]:
        return

    open_pairs = {o["pair"] for o in st["open"]}
    todo = [
        pair for pair in PAIRS
        if pair not in open_pairs
        and (time.time() - st["cooldowns"].get(pair, 0)) >= CFG["cooldown_min"] * 60
    ]

    with ThreadPoolExecutor(max_workers=4) as pool:
        candidates = [sig for sig in pool.map(_safe_analyze, todo) if sig and sig["id"] not in st["sent"]]

    print(f"[{now_ist():%H:%M}] Scanned {len(todo)} A-Z pairs | Found {len(candidates)} signals")
    candidates.sort(key=lambda x: x["score"], reverse=True)

    for s in candidates[:2]:
        if st["stats"]["signals"] >= CFG["max_daily_signals"] or len(st["open"]) >= CFG["max_open"]:
            break
        st["sent"] = (st["sent"] + [s["id"]])[-500:]
        st["open"].append(s)
        st["cooldowns"][s["pair"]] = time.time()
        st["stats"]["signals"] += 1
        notify(fmt(s))

def send_daily_report(st):
    x = st["stats"]
    net = x["net_pct"]
    status_emoji = "📈 PROFIT" if net > 0 else ("📉 LOSS" if net < 0 else "🟰 FLAT")
    open_list = ", ".join(o["pair"] for o in st["open"]) if st["open"] else "Koi nahi"
    notify(
        f"📊 {CFG['bot_name']} — DAILY REPORT CARD ({st['date']} | 10:00 AM - 6:00 PM IST)\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📡 Total Signals Sent: {x['signals']}/{CFG['max_daily_signals']}\n"
        f"🎯 Target 1 Hits: {x['t1']}\n"
        f"✅ Target 2 Hits: {x['t2']}\n"
        f"🏆 Target 3 Hits: {x['t3']}\n"
        f"🛑 Stop-Loss Hits: {x['sl']}\n"
        f"🟡 Breakeven Exits: {x['be']}\n"
        f"⏳ Abhi Open Trades: {len(st['open'])} ({open_list})\n"
        f"💰 Aaj Ka Net Result: {status_emoji} ({net:+.2f}% spot move)\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔒 6:00 PM ho gaye — Naye signals kal subah 10:00 AM IST par aayenge (open trades track hote rahenge)."
    )

def main():
    st = load_state()
    cur = now_ist()
    hr = cur.hour

    # 1. Purane open trades hamesha track honge
    track(st)

    # 2. Subah 10:00 AM IST par Daily Start Message
    if CFG["start_hour"] <= hr < CFG["end_hour"] and not st["stats"]["started_sent"]:
        st["stats"]["started_sent"] = True
        notify(
            f"🚀 {CFG['bot_name']} Active ({cur:%I:%M %p IST})!\n"
            f"🪙 Scanning {len(PAIRS)} A-Z CoinDCX/CoinSwitch Pairs\n"
            f"⏰ Time Window: 10:00 AM - 6:00 PM IST | Max Signals: {CFG['max_daily_signals']}/day"
        )

    # 3. 10:00 AM se 6:00 PM IST ke beech hi naye signals scan honge
    if CFG["start_hour"] <= hr < CFG["end_hour"]:
        scan(st)

    # 4. Shaam 6:00 PM IST hote hi Daily Report Card bhejega
    if hr >= CFG["end_hour"] and not st["stats"]["report_sent"]:
        st["stats"]["report_sent"] = True
        send_daily_report(st)

    save_state(st)

if __name__ == "__main__":
    main()
