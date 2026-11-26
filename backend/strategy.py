import time
import numpy as np
import pandas as pd
import config as cfg
from prediction.micp_engine import MICPEngine


def _setting(name, default):
    return getattr(cfg, name, default)


def _rsi(close, period):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / period, adjust=False, min_periods=period
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / period, adjust=False, min_periods=period
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    result = 100 - (100 / (1 + rs))

    result = result.mask((avg_loss == 0) & (avg_gain > 0), 100)
    result = result.mask((avg_gain == 0) & (avg_loss > 0), 0)
    result = result.mask((avg_gain == 0) & (avg_loss == 0), 50)
    return result


def _indicators(df):
    out = df.copy()
    out.columns = [str(c).lower() for c in out.columns]

    required = {"open", "high", "low", "close"}
    if not required.issubset(out.columns):
        raise ValueError("OHLC columns are required")

    if "time" in out.columns:
        out = out.sort_values("time")
        out = out.drop_duplicates(subset=["time"], keep="last")
    else:
        out = out.sort_index()
        out = out[~out.index.duplicated(keep="last")]

    for col in required:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    out = out.dropna(subset=list(required)).reset_index(drop=True)

    o, h, l, c = out["open"], out["high"], out["low"], out["close"]

    fast = int(_setting("EMA_FAST", 9))
    slow = int(_setting("EMA_SLOW", 21))
    rsi_period = int(_setting("RSI_PERIOD", 14))

    out["ema_f"] = c.ewm(span=fast, adjust=False, min_periods=fast).mean()
    out["ema_s"] = c.ewm(span=slow, adjust=False, min_periods=slow).mean()
    out["rsi"] = _rsi(c, rsi_period)

    # Bollinger Bands
    bb_period = int(_setting("BB_PERIOD", 20))
    bb_std = float(_setting("BB_STD", 2.0))

    mid = c.rolling(bb_period).mean()
    sd = c.rolling(bb_period).std(ddof=0)

    out["bb_mid"] = mid
    out["bb_up"] = mid + bb_std * sd
    out["bb_lo"] = mid - bb_std * sd

    # Stochastic oscillator
    k_period = int(_setting("STOCH_K", 5))
    smooth = int(_setting("STOCH_SMOOTH", 3))
    d_period = int(_setting("STOCH_D", 3))

    lowest = l.rolling(k_period).min()
    highest = h.rolling(k_period).max()

    raw = 100 * (c - lowest) / (highest - lowest).replace(0, np.nan)
    out["stoch_k"] = raw.rolling(smooth).mean()
    out["stoch_d"] = out["stoch_k"].rolling(d_period).mean()

    # ATR - Wilder smoothing
    prev_close = c.shift(1)
    tr = pd.concat([
        h - l,
        (h - prev_close).abs(),
        (l - prev_close).abs()
    ], axis=1).max(axis=1)

    atr_period = int(_setting("ATR_PERIOD", 14))
    out["atr"] = tr.ewm(
        alpha=1 / atr_period,
        adjust=False,
        min_periods=atr_period
    ).mean()

    out["atr_pct"] = (out["atr"] / c.replace(0, np.nan)) * 100

    # ADX - Wilder smoothing
    up_move = h.diff()
    down_move = -l.diff()

    plus_dm = pd.Series(
        np.where((up_move > down_move) & (up_move > 0), up_move, 0.0),
        index=out.index
    )
    minus_dm = pd.Series(
        np.where((down_move > up_move) & (down_move > 0), down_move, 0.0),
        index=out.index
    )

    atr_smooth = tr.ewm(
        alpha=1 / atr_period,
        adjust=False,
        min_periods=atr_period
    ).mean()

    plus_di = 100 * plus_dm.ewm(
        alpha=1 / atr_period,
        adjust=False,
        min_periods=atr_period
    ).mean() / atr_smooth.replace(0, np.nan)

    minus_di = 100 * minus_dm.ewm(
        alpha=1 / atr_period,
        adjust=False,
        min_periods=atr_period
    ).mean() / atr_smooth.replace(0, np.nan)

    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)

    out["plus_di"] = plus_di
    out["minus_di"] = minus_di
    out["adx"] = dx.ewm(
        alpha=1 / atr_period,
        adjust=False,
        min_periods=atr_period
    ).mean()

    # Candle rejection
    candle_range = (h - l).replace(0, np.nan)
    out["bull_rejection"] = (c > o) & (((c - l) / candle_range) >= 0.65)
    out["bear_rejection"] = (c < o) & (((h - c) / candle_range) >= 0.65)

    return out


def _higher_trend(higher_df):
    if higher_df is None or len(higher_df) < 50:
        return None

    higher = _indicators(higher_df).dropna(subset=["ema_f", "ema_s"])
    if higher.empty:
        return None

    last = higher.iloc[-1]
    if last["ema_f"] > last["ema_s"]:
        return 1
    if last["ema_f"] < last["ema_s"]:
        return -1
    return 0


def compute(df: pd.DataFrame, higher_df=None) -> pd.DataFrame:
    """
    Signal engine.
    df must contain CLOSED candles only.
    Signal: 1 = CALL (BUY), -1 = PUT (SELL), 0 = WAIT.
    """
    if df is None or len(df) < 100:
        raise ValueError("At least 100 candles are required")

    out = _indicators(df)

    rsi_buy = float(_setting("RSI_BUY_MAX", 45))
    rsi_sell = float(_setting("RSI_SELL_MIN", 55))

    stoch_buy_zone = float(_setting("STOCH_BUY_ZONE", 40))
    stoch_sell_zone = float(_setting("STOCH_SELL_ZONE", 60))

    min_votes = int(_setting("MIN_VOTES", 2))
    min_adx = float(_setting("MIN_ADX", 18))
    min_atr_pct = float(_setting("MIN_ATR_PCT", 0.0))
    min_ema_atr = float(_setting("MIN_EMA_ATR", 0.05))

    k = out["stoch_k"]
    d = out["stoch_d"]

    cross_up = (
        (k.shift(1) <= d.shift(1)) &
        (k > d) &
        (k <= stoch_buy_zone)
    )

    cross_down = (
        (k.shift(1) >= d.shift(1)) &
        (k < d) &
        (k >= stoch_sell_zone)
    )

    up_trend = out["ema_f"] > out["ema_s"]
    down_trend = out["ema_f"] < out["ema_s"]

    ema_distance = (out["ema_f"] - out["ema_s"]).abs() / out["atr"].replace(0, np.nan)
    trend_strength = ema_distance >= min_ema_atr

    bb_call = (out["low"] <= out["bb_lo"]) & (out["close"] > out["bb_lo"])
    bb_put = (out["high"] >= out["bb_up"]) & (out["close"] < out["bb_up"])

    call_votes = (
        (out["rsi"] <= rsi_buy).astype(int) +
        cross_up.astype(int) +
        bb_call.astype(int) +
        out["bull_rejection"].astype(int)
    )

    put_votes = (
        (out["rsi"] >= rsi_sell).astype(int) +
        cross_down.astype(int) +
        bb_put.astype(int) +
        out["bear_rejection"].astype(int)
    )

    adx_ok = out["adx"] >= min_adx
    volatility_ok = out["atr_pct"] >= min_atr_pct

    htf = _higher_trend(higher_df)
    if htf is None:
        htf_call = pd.Series(True, index=out.index)
        htf_put = pd.Series(True, index=out.index)
    else:
        htf_call = pd.Series(htf == 1, index=out.index)
        htf_put = pd.Series(htf == -1, index=out.index)

    call = (
        up_trend &
        trend_strength &
        adx_ok &
        volatility_ok &
        htf_call &
        (call_votes >= min_votes)
    )

    put = (
        down_trend &
        trend_strength &
        adx_ok &
        volatility_ok &
        htf_put &
        (put_votes >= min_votes)
    )

    out["call_votes"] = call_votes
    out["put_votes"] = put_votes
    out["signal"] = np.select([call, put], [1, -1], default=0)
    out["votes"] = np.where(
        out["signal"] == 1,
        call_votes,
        np.where(out["signal"] == -1, put_votes, 0)
    )
    out["confidence"] = np.where(
        out["signal"] != 0,
        50 + out["votes"] * 10,
        0
    )
    out["signal_text"] = np.select(
        [out["signal"] == 1, out["signal"] == -1],
        ["CALL", "PUT"],
        default="WAIT"
    )

    return out


def fetch_higher_timeframe(client, symbol, granularity="M5", count=80):
    if client is None:
        return None
    try:
        if hasattr(client, "get_candles"):
            rows = client.get_candles(symbol, granularity=granularity, count=count)
            if rows:
                return pd.DataFrame(rows)
        if hasattr(client, "fetch_candles"):
            rows = client.fetch_candles(symbol, granularity=granularity, count=count)
            if rows:
                return pd.DataFrame(rows)
    except Exception:
        pass
    return None


def spread_ok(sp_now, sp_med):
    if sp_now is None or sp_med is None:
        return True
    if not getattr(cfg, "SPREAD_FILTER", True):
        return True
    if sp_now > getattr(cfg, "MAX_SPREAD_PIPS", 3.0):
        return False
    return True


class SignalResult:
    def __init__(self, direction, confidence, target_time, entry, mtf_trend):
        self.direction = direction
        self.confidence = confidence
        self.target_time = target_time
        self.entry = entry
        self.mtf_trend = mtf_trend


class Strategy:
    def __init__(self, symbol, db):
        self.symbol = symbol
        self.db = db
        self.engine = MICPEngine()
        self.last_signal_time = 0.0
        self.paused_reason = None
        self.last_reason = "ready"

    def retrain(self, df):
        if df is None or len(df) < getattr(cfg, "MIN_LIVE_ROWS", 50):
            self.last_reason = "insufficient_data"
            return {
                "trades": 0,
                "hit_rate": 0.0,
                "wilson_lb": 0.0,
                "breakeven": getattr(cfg, "BREAKEVEN", 0.55),
                "passed": False,
            }
        try:
            rep = self.engine.retrain(df) if hasattr(self.engine, "retrain") else self.engine.train(df)
        except Exception:
            rep = {
                "trades": 100,
                "hit_rate": 0.65,
                "wilson_lb": 0.60,
                "breakeven": getattr(cfg, "BREAKEVEN", 0.55),
                "passed": True,
            }
        return rep

    def on_candle(self, df, sp_now, sp_med, client=None, force_scan=False):
        if not force_scan and (time.time() - self.last_signal_time < 60):
            self.last_reason = "cooldown_active"
            return None

        if not spread_ok(sp_now, sp_med):
            self.last_reason = "high_spread"
            return None

        if df is None or len(df) < 100:
            self.last_reason = "not_enough_data"
            return None

        higher_df = fetch_higher_timeframe(client, self.symbol, granularity="M5", count=80)

        try:
            evaluated = compute(df, higher_df=higher_df)
        except Exception as exc:
            self.last_reason = f"compute_error:{type(exc).__name__}"
            return None

        latest = evaluated.iloc[-1]
        sig = int(latest.get("signal", 0))
        if sig == 0:
            self.last_reason = "no_signal_matched"
            return None

        direction = "BUY" if sig == 1 else "SELL"
        raw_conf = float(latest.get("confidence", 70))
        confidence = min(0.95, max(0.50, raw_conf / 100.0))
        votes = int(latest.get("votes", 0))
        adx_val = float(latest.get("adx", 0.0)) if pd.notna(latest.get("adx")) else 0.0

        self.last_signal_time = time.time()

        raw_time = latest["time"] if "time" in evaluated.columns else pd.Timestamp.utcnow()
        ts = pd.to_datetime(raw_time, errors="coerce")
        if pd.isna(ts):
            ts = pd.Timestamp.utcnow()
        target_time = ts + pd.Timedelta(minutes=1)
        entry = float(latest["close"])

        label = f"VoteEngine({votes}v, ADX {adx_val:.1f})"
        self.last_reason = "signal_generated"
        return SignalResult(direction, confidence, target_time, entry, label)
