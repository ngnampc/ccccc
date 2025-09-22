# -*- coding: utf-8 -*-
import os

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID")

# APIs
LUNARCRUSH_KEY     = os.getenv("LUNARCRUSH_KEY")
CRYPTOPANIC_KEY    = os.getenv("CRYPTOPANIC_KEY")

# --- Thresholds / Tuning ---
TOP_N_BY_VOL            = int(os.getenv("TOP_N_BY_VOL", "200"))     # quét top N USDT theo quoteVolume
PRICE_24H_MIN          = float(os.getenv("PRICE_24H_MIN", "5"))     # 24h change tối thiểu
QUOTE_VOL_MIN          = float(os.getenv("QUOTE_VOL_MIN", "100000"))# USDT

# Fast signals (5m)
FAST_PCT_5M            = float(os.getenv("FAST_PCT_5M", "2.5"))     # +% trong 5m
FAST_VOL_SPIKE         = float(os.getenv("FAST_VOL_SPIKE", "2.0"))  # vol nến 5m >= 2x trung bình
OB_IMBALANCE_MIN       = float(os.getenv("OB_IMBALANCE_MIN", "0.60"))

# Futures
FUNDING_ABS_MIN        = float(os.getenv("FUNDING_ABS_MIN", "0.0001"))
OI_INCREASE_PCT_MIN    = float(os.getenv("OI_INCREASE_PCT_MIN", "3.0"))

# Sentiment
GALAXY_MIN             = float(os.getenv("GALAXY_MIN", "65"))
SOCIAL_MIN             = float(os.getenv("SOCIAL_MIN", "800"))

# NEW: 1H confirm
H1_MIN_PCT             = float(os.getenv("H1_MIN_PCT", "0.3"))      # nến 1h >= +0.3%
H1_VOL_SPIKE_MIN       = float(os.getenv("H1_VOL_SPIKE_MIN", "1.2"))# vol 1h >= 1.2x

# Loop & control
SCAN_INTERVAL_SEC      = int(os.getenv("SCAN_INTERVAL_SEC", "300")) # 5 phút
ALERT_COOLDOWN_SEC     = int(os.getenv("ALERT_COOLDOWN_SEC", "1800")) # 30 phút/coin
HEARTBEAT_EVERY_RUNS   = int(os.getenv("HEARTBEAT_EVERY_RUNS", "3"))

# Files & whitelist
STATE_FILE             = os.getenv("STATE_FILE", "state.json")
LIST_FILE              = os.getenv("LIST_FILE", "listed_coins.txt")
USE_WHITELIST_ONLY     = os.getenv("USE_WHITELIST_ONLY", "0") in ("1","true","TRUE","yes","YES")
