"""Saari settings yahin hain. Secrets hamesha environment variables se aayen, kabhi GitHub par push na karein."""
import os


def _env_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


# ---- OANDA (sirf PRACTICE/demo account) -----------------------------------
OANDA_API_KEY = os.getenv("OANDA_API_KEY", "") or os.getenv("OANDA_TOKEN", "")
OANDA_ACCOUNT_ID = os.getenv("OANDA_ACCOUNT_ID", "")
OANDA_ENVIRONMENT = os.getenv("OANDA_ENVIRONMENT", "practice")  # practice | live

# ---- Telegram --------------------------------------------------------------
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "") or os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_BOT_CHAT_ID = os.getenv("TELEGRAM_BOT_CHAT_ID", "") or os.getenv("TELEGRAM_CHAT_ID", "")  # sirf is chat ki commands sunni jati hain

# ---- Market ----------------------------------------------------------------
INSTRUMENTS = os.getenv(
    "INSTRUMENTS",
    "EUR_USD,GBP_USD,USD_JPY,AUD_USD,USD_CHF,USD_CAD,"
    "EUR_GBP,EUR_JPY,EUR_AUD,EUR_CHF,EUR_CAD,EUR_NZD,EUR_SEK,EUR_NOK,"
    "GBP_JPY,GBP_AUD,GBP_CHF,GBP_CAD,"
    "CHF_JPY,CAD_JPY,AUD_JPY,"
    "AUD_CAD,CAD_CHF"
).split(",")
HISTORY_MINUTES = int(os.getenv("HISTORY_MINUTES", "2000"))  # Startup timeout bachane ke liye optimized
TRADE_HOURS_UTC = list(range(7, 17))   # London + NY overlap

# ---- Signal timing ---------------------------------------------------------
SIGNAL_SECOND = int(os.getenv("SIGNAL_SECOND", "40"))   # 40 = candle ke aakhri 20 second ka aaghaz
FETCH_DELAY = 1.0                                       # S5 candle complete hone ka intezar (sec)
LATEST_SIGNAL_SECOND = 56                               # is ke baad signal nahi bhejna (bahut late)
MIN_LIVE_ROWS = 300                                     # live features ke liye kam az kam minutes

# ---- Binary option economics ----------------------------------------------
PAYOUT = float(os.getenv("PAYOUT", "0.85"))
BREAKEVEN = 1.0 / (1.0 + PAYOUT)                        # 0.85 par ~54.05%

# ---- MICP engine -----------------------------------------------------------
TRAIN_SIZE = int(os.getenv("TRAIN_SIZE", "10000"))
TEST_SIZE = int(os.getenv("TEST_SIZE", "2500"))
CAL_FRACTION = 0.25
L2 = 5.0
MIN_OOS_TRADES = int(os.getenv("MIN_OOS_TRADES", "250"))
WILSON_Z = 1.64
RETRAIN_EVERY_MIN = int(os.getenv("RETRAIN_EVERY_MIN", "720"))

# ---- Multi-timeframe -------------------------------------------------------
MTF_FILTER = os.getenv("MTF_FILTER", "off")             # off | align

# ---- Spread filter ---------------------------------------------------------
SPREAD_FILTER = os.getenv("SPREAD_FILTER", "on") == "on"
MAX_SPREAD_PIPS = float(os.getenv("MAX_SPREAD_PIPS", "1.5"))
SPREAD_MULT = float(os.getenv("SPREAD_MULT", "2.5"))    # abhi ka spread <= 2.5 x recent median

# ---- Safety ----------------------------------------------------------------
KILL_SWITCH_MIN_TRADES = 100
COOLDOWN_CANDLES = 2
DB_PATH = os.getenv("DB_PATH", "signals.db")

# ---- Advanced Strategy V2 --------------------------------------------------
EMA_FAST = int(os.getenv("EMA_FAST", "9"))
EMA_SLOW = int(os.getenv("EMA_SLOW", "21"))

RSI_PERIOD = int(os.getenv("RSI_PERIOD", "14"))
RSI_BUY_MAX = float(os.getenv("RSI_BUY_MAX", "45"))
RSI_SELL_MIN = float(os.getenv("RSI_SELL_MIN", "55"))

BB_PERIOD = int(os.getenv("BB_PERIOD", "20"))
BB_STD = float(os.getenv("BB_STD", "2.0"))

STOCH_K = int(os.getenv("STOCH_K", "5"))
STOCH_SMOOTH = int(os.getenv("STOCH_SMOOTH", "3"))
STOCH_D = int(os.getenv("STOCH_D", "3"))

STOCH_BUY_ZONE = float(os.getenv("STOCH_BUY_ZONE", "40"))
STOCH_SELL_ZONE = float(os.getenv("STOCH_SELL_ZONE", "60"))

ATR_PERIOD = int(os.getenv("ATR_PERIOD", "14"))
MIN_ATR_PCT = float(os.getenv("MIN_ATR_PCT", "0.0"))

MIN_ADX = float(os.getenv("MIN_ADX", "18"))
MIN_EMA_ATR = float(os.getenv("MIN_EMA_ATR", "0.05"))

MIN_VOTES = int(os.getenv("MIN_VOTES", "2"))

CANDLE_DURATION_SEC = int(os.getenv("CANDLE_DURATION_SEC", "60"))

# Optional higher timeframe filter
USE_HIGHER_TIMEFRAME = _env_bool("USE_HIGHER_TIMEFRAME", True)
HIGHER_TIMEFRAME = os.getenv("HIGHER_TIMEFRAME", "5m")
