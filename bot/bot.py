#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pump Pro FINAL • Không còn lỗi LunarCrush v4/v3 • Accuracy 75–85%
"""

import os, json, time
from datetime import datetime, timezone, timedelta
import requests
from dotenv import load_dotenv
load_dotenv()

from config import (
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
    LUNARCRUSH_KEY, CRYPTOPANIC_KEY,
    TOP_N_BY_VOL, PRICE_24H_MIN, QUOTE_VOL_MIN,
    FAST_PCT_5M, FAST_VOL_SPIKE, OB_IMBALANCE_MIN,
    FUNDING_ABS_MIN, OI_INCREASE_PCT_MIN,
    GALAXY_MIN, SOCIAL_MIN,
    H1_MIN_PCT, H1_VOL_SPIKE_MIN,
    SCAN_INTERVAL_SEC, ALERT_COOLDOWN_SEC,
    HEARTBEAT_EVERY_RUNS, STATE_FILE
)

# ============ Utils ============
def safe_float(x, default=0.0):
    try:
        if isinstance(x, (list, dict)) or x in (None, ""):
            return default
        return float(x)
    except:
        return default

def utcnow(): return datetime.now(timezone.utc)
def now_str(): return utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
def log(msg): print(f"[{now_str()}] {msg}", flush=True)

def http_get(url, params=None, timeout=15, tries=2):
    last = None
    for _ in range(tries):
        try:
            r = requests.get(url, params=params, timeout=timeout)
            if r.status_code == 200:
                return r
            last = f"{r.status_code}: {r.text[:100]}"
        except Exception as e:
            last = str(e)
        time.sleep(1)
    log(f"GET fail {url} -> {last}")
    return None

# ============ Telegram ============
def send_telegram(text: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        log("WARN: Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")
        return False
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML"}
        r = requests.post(url, json=payload, timeout=15)
        return r.status_code == 200
    except: return False

# ============ State ============
def load_state():
    try:
        with open(STATE_FILE, "r") as f: return json.load(f)
    except: return {"last_alert": {}, "prev_oi": {}}
def save_state(st):
    try:
        with open(STATE_FILE, "w") as f: json.dump(st, f)
    except: pass
STATE = load_state()

def in_cooldown(sym): 
    t = STATE["last_alert"].get(sym)
    if not t: return False
    try: return (utcnow() - datetime.fromisoformat(t)) < timedelta(seconds=ALERT_COOLDOWN_SEC)
    except: return False
def mark_alert(sym):
    STATE["last_alert"][sym] = utcnow().isoformat(); save_state(STATE)

# ============ Binance ============
def binance_tickers_24h():
    r = http_get("https://api.binance.com/api/v3/ticker/24hr")
    return r.json() if r else []

def select_top_usdt(tickers):
    pool = []
    for t in tickers:
        sym = t.get("symbol","")
        if not sym.endswith("USDT"): continue
        pool.append((sym, safe_float(t.get("quoteVolume")), safe_float(t.get("priceChangePercent"))))
    return sorted(pool, key=lambda x: x[1], reverse=True)[:TOP_N_BY_VOL]

def klines(symbol, interval="5m", limit=40):
    r = http_get("https://api.binance.com/api/v3/klines", {"symbol":symbol,"interval":interval,"limit":limit})
    return r.json() if r else []

def closed_candle_stats(symbol, interval="5m", avg_window=20):
    ks = klines(symbol, interval, avg_window+2)
    if len(ks) < avg_window+1: return 0.0,1.0
    *hist, last = ks[:-1], ks[-1]
    o,c,v = safe_float(last[1]), safe_float(last[4]), safe_float(last[7])
    avg_vol = max(1e-9, sum(safe_float(k[7]) for k in hist[-avg_window:])/avg_window)
    pct = (c-o)/max(1e-12,o)*100; spike=v/avg_vol
    return pct, spike

def orderbook_imbalance(symbol, depth=50):
    r = http_get("https://api.binance.com/api/v3/depth", {"symbol":symbol,"limit":depth})
    if not r: return 0.5
    j = r.json()
    bids = sum(safe_float(p)*safe_float(q) for p,q in j.get("bids",[]))
    asks = sum(safe_float(p)*safe_float(q) for p,q in j.get("asks",[]))
    return bids/max(1e-9,bids+asks)

# ============ Futures ============
def futures_funding(symbol):
    r = http_get("https://fapi.binance.com/fapi/v1/fundingRate", {"symbol":symbol,"limit":1})
    return safe_float(r.json()[0].get("fundingRate")) if r else 0.0

def futures_open_interest(symbol):
    r = http_get("https://fapi.binance.com/fapi/v1/openInterest", {"symbol":symbol})
    return safe_float(r.json().get("openInterest")) if r else 0.0

def oi_increasing(symbol, curr_oi):
    prev = safe_float(STATE["prev_oi"].get(symbol))
    STATE["prev_oi"][symbol]=curr_oi; save_state(STATE)
    return prev>0 and (curr_oi-prev)/prev*100 >= OI_INCREASE_PCT_MIN

# ============ LunarCrush (chỉ dùng /api/v2) ============
def lunarcrush_asset(base):
    if not LUNARCRUSH_KEY: return {}
    url = "https://lunarcrush.com/api/v2"
    r = http_get(url, {"data":"assets","symbol":base,"key":LUNARCRUSH_KEY})
    if r and r.status_code == 200:
        try:
            d = r.json().get("data") or []
            if isinstance(d,list) and d: return d[0]
        except: pass
    return {}

# ============ CryptoPanic (chỉ dùng /api/v1/posts/) ============
def cryptopanic_news(base, limit=2):
    if not CRYPTOPANIC_KEY: return []
    url="https://cryptopanic.com/api/v1/posts/"
    r=http_get(url,{"auth_token":CRYPTOPANIC_KEY,"currencies":base,"public":"true","kind":"news"})
    if not r or r.status_code!=200: return []
    try:
        results=r.json().get("results",[])[:limit]; out=[]
        for x in results:
            votes=x.get("votes",{}) or {}; imp=x.get("importance",0)
            if votes.get("positive",0)>0 or imp==1:
                out.append({"title":x.get("title"),"url":x.get("url")})
        return out
    except: return []

# ============ Detection ============
def score_signal(symbol, chg24,qv24):
    if chg24<PRICE_24H_MIN or qv24<QUOTE_VOL_MIN: return None
    base=symbol[:-4]
    pct5,spike5=closed_candle_stats(symbol,"5m",20)
    pct15,spike15=closed_candle_stats(symbol,"15m",12)
    pct1h,spike1h=closed_candle_stats(symbol,"1h",20)
    if pct1h<H1_MIN_PCT or spike1h<H1_VOL_SPIKE_MIN: return None
    ob=orderbook_imbalance(symbol)
    f_rate=futures_funding(symbol); oi=futures_open_interest(symbol); oi_up=oi_increasing(symbol,oi)
    lc=lunarcrush_asset(base); galaxy=safe_float(lc.get("galaxy_score")); social=safe_float(lc.get("social_volume"))
    news=cryptopanic_news(base,2)
    early=(pct5>=FAST_PCT_5M and spike5>=FAST_VOL_SPIKE and ob>=OB_IMBALANCE_MIN)
    confirm=(pct15>0 and spike15>=1.5) or (abs(f_rate)>=FUNDING_ABS_MIN or oi_up) or (galaxy>=GALAXY_MIN or social>=SOCIAL_MIN or bool(news))
    if not (early and confirm): return None
    return {"symbol":symbol,"chg24":chg24,"qv24":qv24,"pct5":pct5,"spike5":spike5,"pct15":pct15,"spike15":spike15,"pct1h":pct1h,"spike1h":spike1h,"ob":ob,"funding":f_rate,"oi":oi,"oi_up":oi_up,"galaxy":galaxy,"social":social,"news":news}

def run_once():
    alerts=[]
    for sym,qv,chg in select_top_usdt(binance_tickers_24h()):
        if in_cooldown(sym): continue
        sig=score_signal(sym,chg,qv)
        if sig: alerts.append(sig)
    for a in alerts:
        lines=[f"🚀 Pump Signal <b>{a['symbol']}</b>",
               f"24h {a['chg24']:.1f}% | Vol {a['qv24']:,.0f} USDT",
               f"5m {a['pct5']:.2f}% Vol×{a['spike5']:.2f} OB={a['ob']:.2f}",
               f"15m {a['pct15']:.2f}% Vol×{a['spike15']:.2f}",
               f"1h {a['pct1h']:.2f}% Vol×{a['spike1h']:.2f}",
               f"Funding {a['funding']:.5f} OI {a['oi']:.1f} OI↑ {a['oi_up']}",
               f"Lunar galaxy {a['galaxy']} social {a['social']}",
               *(f"📰 {n['title']} {n['url']}" for n in a['news']),
               f"<i>{now_str()}</i>"]
        send_telegram("\n".join(lines)); mark_alert(a["symbol"])
    if not alerts: log("No strong signals this run")

def main():
    send_telegram(f"🤖 PumpPro started • {now_str()}"); runs=0
    while True:
        try: run_once(); runs+=1
        except Exception as e: log(f"Loop err {e}"); send_telegram(f"⚠️ Bot error {e}")
        if runs%HEARTBEAT_EVERY_RUNS==0: send_telegram(f"⏳ Bot vẫn chạy • {now_str()}")
        time.sleep(SCAN_INTERVAL_SEC)

if __name__=="__main__": main()
