import os, json, time, datetime as dt
import numpy as np
import pandas as pd
import requests
import ccxt

CFG = {
    "exchange": "kucoin",
    "top_n": 30,
    "timeframe": "15m",
    "lookback": 12,
    "vol_mult": 1.2,
    "atr_sl": 1.5,
    "rr": (1.5, 3.0, 5.0),
    "capital": 1000.0,
    "risk_pct": 1.0,
    "expiry_h": 24,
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
    d["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    d["vavg"] = d.volume.rolling(20).mean()
    d["res"], d["sup"] = d.high.rolling(L).max().shift(1), d.low.rolling(L).min().shift(1)
    return d

def signal_at(d, i):
    if i < CFG["lookback"] + 20:
        return None
    r = d.iloc[i]
    if pd.isna(r["res"]) or pd.isna(r["vavg"]) or r["vavg"] == 0:
        return None
    vol_x = r["volume"] / r["vavg"]
    if vol_x < CFG["vol_mult"]:
        return None
    if r["close"] > r["res"] and r["rsi"] < 80:
        return {"dir": 1, "name": "BREAKOUT BUY", "level": r["res"], "vol_x": vol_x, "rsi": r["rsi"]}
    if r["close"] < r["sup"] and r["rsi"] > 20:
        return {"dir": -1, "name": "BREAKDOWN SELL", "level": r["sup"], "vol_x": vol_x, "rsi": r["rsi"]}
    return None

def fp(x):
    return f"{x:,.2f}" if x >= 100 else (f"{x:.4f}" if x >= 1 else f"{x:.6f}")

def build(pair, info, sg, r, ts):
    d, risk = sg["dir"], CFG["atr_sl"] * r["atr"]
    e = float(r["close"])
    qty = CFG["capital"] * CFG["risk_pct"] / 100 / risk
    s = {
        "id": f"{pair}|{d}|{ts}", "pair": pair, "name": info["name"], "rank": info.get("market_cap_rank"),
        "dir": d, "title": sg["name"], "entry": e, "level": float(sg["level"]), "risk": float(risk),
        "sl": e - d * risk, "stage": 0, "vol_x": float(sg["vol_x"]), "rsi": float(sg["rsi"]),
        "qty": float(qty), "ts": str(ts), "born": time.time()
    }
    for n, m in enumerate(CFG["rr"], 1):
        s[f"t{n}"] = e + d * m * risk
    return s

def fmt(s):
    pct = s["risk"] / s["entry"] * 100
    lv = "pichle high (resistance)" if s["dir"] > 0 else "pichle low (support)"
    return (
        f"{'🟢' if s['dir'] > 0 else '🔴'} {s['title']} | {s['pair']} ({s['name']}, Rank #{s['rank']})\n"
        f"Entry: {fp(s['entry'])} | Level: {fp(s['level'])} ({lv})\n"
        f"STOP-LOSS: {fp(s['sl'])} (-{pct:.1f}%)\n"
        f"T1: {fp(s['t1'])} | T2: {fp(s['t2'])} | T3: {fp(s['t3'])}\n"
        f"Volume: {s['vol_x']:.1f}x avg | RSI: {s['rsi']:.0f} | TF: {CFG['timeframe']}\n"
        f"Size ({CFG['risk_pct']}% risk): {s['qty']:.5g} {s['pair'].split('/')[0]} (~{s['qty'] * s['entry']:.0f} USDT)"
    )

def notify(msg):
    print(f"[{now_ist():%d-%b %H:%M}] {msg}\n")
    try:
        requests.post(
            f"https://api.telegram.org/bot{CFG['telegram_token']}/sendMessage",
            data={"chat_id": CFG["telegram_chat_id"], "text": msg},
            timeout=10
        )
    except Exception as e:
        print("Telegram error:", e)

def new_state():
    return {"sent": [], "open": [], "history": [], "bucket": 0, "hb": 0, "init": False}

def load_state():
    if os.path.exists(CFG["state_file"]):
        try:
            with open(CFG["state_file"]) as f:
                return {**new_state(), **json.load(f)}
        except Exception:
            pass
    return new_state()

def save_state(s):
    with open(CFG["state_file"], "w") as f:
        json.dump(s, f, indent=1)

def scan(state):
    coins = get_top(CFG["top_n"])
    for info in coins:
        pair = f"{info['symbol'].upper()}/USDT"
        try:
            if not has_pair(pair):
                continue
            d = prep(ohlcv(pair, CFG["timeframe"]).iloc[:-1])
        except Exception as e:
            print(f"{pair} error: {e}")
            continue
        sg = signal_at(d, len(d) - 1)
        if not sg:
            continue
        s = build(pair, info, sg, d.iloc[-1], d.index[-1])
        if s["id"] not in state["sent"] and not any(o["pair"] == pair for o in state["open"]):
            state["sent"] = (state["sent"] + [s["id"]])[-500:]
            state["open"].append(s)
            notify(fmt(s))

def close_sig(state, s, note):
    state["open"] = [o for o in state["open"] if o["id"] != s["id"]]
    state["history"] = (state["history"] + [{"pair": s["pair"], "result": note, "at": str(now_ist())}])[-200:]

def track(state):
    for s in list(state["open"]):
        try:
            px = last_price(s["pair"])
        except Exception as e:
            print("price error", s["pair"], e)
            continue
        d, p = s["dir"], s["pair"]
        if px * d <= s["sl"] * d:
            msg = {0: "🛑 CRYPTO STOP-LOSS HIT", 1: "🟡 CRYPTO BREAKEVEN EXIT", 2: "🟢 CRYPTO TRAILING SL HIT (Profit Lock)"}[s["stage"]]
            notify(f"{msg} | {p} | Price ~{fp(px)} | Position band karein.")
            close_sig(state, s, {0: "SL", 1: "breakeven", 2: "T1+ profit"}[s["stage"]])
            continue
        while s["stage"] < 3 and px * d >= s[f"t{s['stage'] + 1}"] * d:
            s["stage"] += 1
            n = s["stage"]
            if n == 1:
                s["sl"] = s["entry"]
            elif n == 2:
                s["sl"] = s["t1"]
            todo = {1: "kuch profit book karein, SL entry par layein", 2: "aur profit book karein, SL T1 par layein", 3: "baaki poora exit"}[n]
            notify(f"🎯 CRYPTO TARGET {n} HIT | {p} | Price ~{fp(px)} | {todo}.")
        if s["stage"] == 3:
            close_sig(state, s, "T3")
        elif time.time() - s["born"] > CFG["expiry_h"] * 3600:
            notify(f"⏰ CRYPTO TIME EXIT | {p} | 24h poore hue, position review karein.")
            close_sig(state, s, "expired")

def main():
    state = load_state()
    now = time.time()
    if not state.get("init"):
        state["init"] = True
        notify(f"🪙 Crypto Breakout Bot (Top {CFG['top_n']} Coins | 15m Fast Mode) Chalu! SL zaroor lagayein.")
    b = int(now // TFSEC[CFG["timeframe"]])
    if b != state["bucket"]:
        state["bucket"] = b
        scan(state)
    track(state)
    if now - state["hb"] > 3 * 3600:
        state["hb"] = now
        notify(f"✅ Crypto Bot Active ({now_ist():%I:%M %p}) | Open Signals: {len(state['open'])} | Top {CFG['top_n']} ({CFG['timeframe']})")
    save_state(state)

if __name__ == "__main__":
    main()
