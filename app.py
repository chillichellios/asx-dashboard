import html
import json
import re
import textwrap
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, time as dt_time, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

# ---------------------------------------------------------------------------
# Page Config & Safe HTML Renderer
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Snakes Sneaky Trade Snatcher",
    page_icon="🐍",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def render_html(markup: str) -> None:
    """Dedent and strip leading whitespace per line so Markdown never turns HTML into a code block."""
    cleaned = "\n".join(
        line.lstrip() for line in textwrap.dedent(markup).splitlines() if line.strip()
    )
    st.markdown(cleaned, unsafe_allow_html=True)


render_html(
    """
<style>
.block-container {
    max-width: 1120px;
    padding-top: 1.3rem;
    padding-bottom: 2.5rem;
}
.asx-card {
    background: rgba(128, 128, 128, 0.07);
    border: 1px solid rgba(128, 128, 128, 0.20);
    border-radius: 12px;
    padding: 13px 15px;
    margin-bottom: 10px;
}
.asx-badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    margin-right: 5px;
    margin-bottom: 4px;
}
.badge-bull { background: rgba(34, 197, 94, 0.16); color: #22c55e; border: 1px solid rgba(34, 197, 94, 0.42); }
.badge-bear { background: rgba(239, 68, 68, 0.16); color: #ef4444; border: 1px solid rgba(239, 68, 68, 0.42); }
.badge-neut { background: rgba(234, 179, 8, 0.16); color: #eab308; border: 1px solid rgba(234, 179, 8, 0.42); }
.badge-info { background: rgba(59, 130, 246, 0.16); color: #3b82f6; border: 1px solid rgba(59, 130, 246, 0.42); }
.badge-src  { background: rgba(168, 85, 247, 0.15); color: #a855f7; border: 1px solid rgba(168, 85, 247, 0.38); }
.badge-warn { background: rgba(249, 115, 22, 0.16); color: #f97316; border: 1px solid rgba(249, 115, 22, 0.42); }
.range-bar-bg {
    width: 100%;
    height: 10px;
    background: rgba(128, 128, 128, 0.22);
    border-radius: 999px;
    position: relative;
    margin: 8px 0;
}
.range-bar-fill {
    height: 10px;
    border-radius: 999px;
    background: linear-gradient(90deg, #ef4444, #eab308, #22c55e);
}
.range-marker {
    position: absolute;
    top: -4px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #3b82f6;
    border: 2px solid #ffffff;
    transform: translateX(-50%);
}
.small-muted {
    font-size: 0.82rem;
    opacity: 0.78;
}
.tv-open-link {
    display: inline-block;
    margin-top: 2px;
    margin-bottom: 10px;
    font-size: 0.85rem;
    font-weight: 600;
    text-decoration: none;
}
.card-header-flex {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
}
@media (max-width: 768px) {
    .block-container {
        padding-left: 0.75rem !important;
        padding-right: 0.75rem !important;
        padding-top: 0.9rem !important;
    }
    h1 { font-size: 1.5rem !important; }
    h2, h3 { font-size: 1.12rem !important; }
    .asx-card {
        padding: 10px 12px;
        border-radius: 10px;
    }
    .asx-badge {
        font-size: 0.72rem;
        padding: 1px 7px;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.22rem !important;
    }
    [data-testid="stExpander"] summary p {
        font-size: 0.86rem !important;
        line-height: 1.35 !important;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        padding-left: 10px;
        padding-right: 10px;
        font-size: 0.85rem;
    }
}
</style>
"""
)

# ---------------------------------------------------------------------------
# Constants & Watchlists
# ---------------------------------------------------------------------------
TOP_10 = [
    "WDS.AX", "YAL.AX", "STO.AX", "CSL.AX", "BHP.AX",
    "CBA.AX", "WBC.AX", "NAB.AX", "MQG.AX", "APA.AX",
]
NEWS_5 = ["WOW.AX", "NXT.AX", "WTC.AX", "DRO.AX", "DTL.AX"]
EXTRA_SCAN = ["4DX.AX", "TLX.AX", "MIN.AX", "PLS.AX"]
ALL_TICKERS = list(dict.fromkeys(TOP_10 + NEWS_5 + EXTRA_SCAN))

TICKER_NAMES = {
    "WDS.AX": "Woodside Energy",
    "YAL.AX": "Yancoal Australia",
    "STO.AX": "Santos",
    "CSL.AX": "CSL Limited",
    "BHP.AX": "BHP Group",
    "CBA.AX": "Commonwealth Bank",
    "WBC.AX": "Westpac",
    "NAB.AX": "National Australia Bank",
    "MQG.AX": "Macquarie Group",
    "APA.AX": "APA Group",
    "WOW.AX": "Woolworths Group",
    "NXT.AX": "NEXTDC",
    "WTC.AX": "WiseTech Global",
    "DRO.AX": "DroneShield",
    "DTL.AX": "Data#3",
    "4DX.AX": "4DMedical",
    "TLX.AX": "Telix Pharmaceuticals",
    "MIN.AX": "Mineral Resources",
    "PLS.AX": "Pilbara Minerals",
    "VAS.AX": "Vanguard Australian Shares ETF",
}

REPUTABLE_OUTLETS = [
    "afr", "australian financial review", "abc", "reuters", "bloomberg",
    "smh", "sydney morning herald", "market index", "yahoo finance", "guardian",
]

HTTP_HEADERS = {
    "User-Agent": "SnakesSneakyTradeSnatcher/2.3 (Educational Streamlit Dashboard; +https://github.com/chillichellios/asx-dashboard)"
}

LOW_LIQ_THRESHOLD_AUD = 200_000.0

TICKER_STOPWORDS = {
    "THE", "AND", "FOR", "ARE", "BUT", "NOT", "YOU", "ALL", "CAN", "HER", "WAS",
    "ONE", "OUR", "OUT", "DAY", "GET", "HAS", "HIM", "HIS", "HOW", "MAN", "NEW",
    "NOW", "OLD", "SEE", "TWO", "WAY", "WHO", "BOY", "DID", "ITS", "LET", "PUT",
    "SAY", "SHE", "TOO", "USE", "ASX", "AUD", "USD", "ETF", "IPO", "CEO", "CFO",
    "EPS", "ATH", "ATL", "DD", "YOLO", "FOMO", "HODL", "BUY", "SELL", "HOLD",
    "LONG", "SHORT", "CALL", "PUTS", "BULL", "BEAR", "MOON", "DIP", "DCA", "IMO",
    "FYI", "PSA", "TLDR", "LMAO", "HAHA", "WHAT", "WHEN", "WILL", "WITH", "THIS",
    "THAT", "FROM", "HAVE", "BEEN", "MORE", "JUST", "LIKE", "SOME", "TIME", "VERY",
    "YOUR", "THEY", "THEM", "THAN", "THEN", "INTO", "OVER", "ONLY", "ALSO", "BACK",
    "EVEN", "GOOD", "MOST", "MUCH", "NEED", "NEXT", "REAL", "SAID", "SAME", "TAKE",
    "WEEK", "YEAR", "NEWS", "POST", "HTTP", "HTTPS", "COM", "ORG", "NET", "WWW",
    "AUS", "USA", "FED", "RBA", "CPI", "GDP", "AI", "EV", "UK", "EU", "NZ", "NSW",
    "QLD", "VIC", "WA", "SA", "SUPER", "HELP", "FREE", "BEST", "HIGH", "LOW",
    "OPEN", "CASH", "DEBT", "BANK", "FUND", "RATE", "TAX", "CGT", "SMSF",
}


# ---------------------------------------------------------------------------
# Helpers: Market Status, Formatting, Ticker Normalization & Indicators
# ---------------------------------------------------------------------------
def get_asx_market_status() -> tuple:
    """Return (is_open, badge_label, sydney_time_str) for ASX normal trading hours (10:00-16:10 Mon-Fri Sydney)."""
    try:
        now_syd = datetime.now(ZoneInfo("Australia/Sydney"))
        is_weekday = now_syd.weekday() < 5
        in_hours = dt_time(10, 0) <= now_syd.time() <= dt_time(16, 10)
        is_open = is_weekday and in_hours
        tz_abbr = now_syd.tzname() or "AEST"
        return is_open, ("ASX Open" if is_open else "ASX Closed"), now_syd.strftime(f"%a %H:%M {tz_abbr}")
    except Exception:
        return False, "ASX Status N/A", ""


def format_aud_turnover(val: float) -> str:
    if pd.isna(val) or val <= 0:
        return "N/A"
    if val >= 1_000_000:
        return f"A${val / 1_000_000:.1f}M/d"
    if val >= 1_000:
        return f"A${val / 1_000:.0f}k/d"
    return f"A${val:.0f}/d"


def normalize_asx_ticker(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9.]", "", (raw or "").strip().upper())
    if not cleaned:
        return ""
    if not cleaned.endswith(".AX"):
        cleaned = f"{cleaned}.AX"
    return cleaned


def to_tradingview_symbol(ticker: str) -> str:
    clean = (ticker or "").strip().upper()
    if clean.endswith(".AX"):
        return f"ASX:{clean[:-3]}"
    return clean


def render_tradingview_widget(
    ticker: str,
    interval: str = "D",
    study_preset: str = "Clean Price + MAs",
    height: int = 470,
) -> None:
    tv_symbol = to_tradingview_symbol(ticker)
    studies = ["STD;SMA"] if study_preset == "Clean Price + MAs" else ["STD;SMA", "STD;RSI"]

    widget_config = {
        "autosize": False,
        "width": "100%",
        "height": height,
        "symbol": tv_symbol,
        "interval": interval,
        "timezone": "Australia/Sydney",
        "theme": "dark",
        "style": "1",
        "locale": "en",
        "enable_publishing": False,
        "allow_symbol_change": True,
        "hide_side_toolbar": True,
        "hide_legend": False,
        "withdateranges": True,
        "calendar": False,
        "hide_volume": False,
        "studies": studies,
        "support_host": "https://www.tradingview.com",
    }
    config_json = json.dumps(widget_config)
    tv_html = f"""
<div style="width:100%; height:{height}px; min-height:440px; overflow:hidden; border-radius:10px;">
<div class="tradingview-widget-container" style="width:100%; height:{height}px;">
<div class="tradingview-widget-container__widget" style="width:100%; height:{height}px;"></div>
<script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" async>
{config_json}
</script>
</div>
</div>
"""
    components.html(tv_html, height=height + 20, scrolling=False)

    encoded_sym = requests.utils.quote(tv_symbol, safe="")
    render_html(
        f'<a class="tv-open-link" href="https://www.tradingview.com/chart/?symbol={encoded_sym}" '
        f'target="_blank" rel="noopener noreferrer">Open full {html.escape(tv_symbol)} chart on TradingView ↗</a>'
    )


def _styler_map(styler, func, subset=None):
    if hasattr(styler, "map"):
        return styler.map(func, subset=subset)
    return styler.applymap(func, subset=subset)


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    d = df.copy()
    close = d["Close"]
    high = d["High"]
    low = d["Low"]
    vol = d["Volume"].fillna(0)

    d["SMA20"] = close.rolling(20).mean()
    d["SMA50"] = close.rolling(50).mean()
    d["SMA200"] = close.rolling(200).mean()

    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    d["RSI"] = 100 - (100 / (1 + rs))

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    d["MACD"] = ema12 - ema26
    d["MACD_Signal"] = d["MACD"].ewm(span=9, adjust=False).mean()
    d["MACD_Hist"] = d["MACD"] - d["MACD_Signal"]

    d["BB_Mid"] = close.rolling(20).mean()
    d["BB_Std"] = close.rolling(20).std()
    d["BB_Upper"] = d["BB_Mid"] + 2 * d["BB_Std"]
    d["BB_Lower"] = d["BB_Mid"] - 2 * d["BB_Std"]
    d["BB_Width"] = (d["BB_Upper"] - d["BB_Lower"]) / d["BB_Mid"].replace(0, np.nan)

    d["OBV"] = (np.sign(close.diff()).fillna(0) * vol).cumsum()
    d["Turnover"] = close * vol
    d["AvgTurnover20"] = d["Turnover"].rolling(20).mean()

    prev_close = close.shift(1)
    tr = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    d["ATR14"] = tr.rolling(14).mean()
    return d


def _clean_ohlcv_df(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    needed = {"Open", "High", "Low", "Close", "Volume"}
    if not needed.issubset(set(df.columns)):
        return pd.DataFrame()
    cleaned = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    if cleaned.empty:
        return pd.DataFrame()
    return add_indicators(cleaned)


@st.cache_data(ttl=1800, show_spinner=False)
def load_batch_data(tickers: tuple, period: str = "5y") -> dict:
    """Download multiple tickers in one threaded batch call; returns {ticker: indicator_df}."""
    result = {}
    ticker_list = [t for t in tickers if t]
    if not ticker_list:
        return result
    try:
        raw = yf.download(
            ticker_list,
            period=period,
            group_by="ticker",
            threads=True,
            auto_adjust=True,
            progress=False,
        )
        if raw is None or raw.empty:
            return result

        if len(ticker_list) == 1:
            t = ticker_list[0]
            sub = raw[t] if isinstance(raw.columns, pd.MultiIndex) and t in raw.columns.get_level_values(0) else raw
            cleaned = _clean_ohlcv_df(sub)
            if not cleaned.empty:
                result[t] = cleaned
            return result

        if isinstance(raw.columns, pd.MultiIndex):
            lvl0 = set(raw.columns.get_level_values(0))
            for t in ticker_list:
                if t in lvl0:
                    cleaned = _clean_ohlcv_df(raw[t])
                    if not cleaned.empty:
                        result[t] = cleaned
    except Exception:
        pass
    return result


@st.cache_data(ttl=1800, show_spinner=False)
def load_data(ticker: str, period: str = "5y", interval: str = "1d") -> pd.DataFrame:
    """Single-ticker fetch for custom .AX symbols, deep-dive, or backtester."""
    try:
        try:
            df = yf.download(
                ticker,
                period=period,
                interval=interval,
                auto_adjust=True,
                multi_level_index=False,
                progress=False,
            )
        except TypeError:
            df = yf.download(
                ticker,
                period=period,
                interval=interval,
                auto_adjust=True,
                progress=False,
            )
        return _clean_ohlcv_df(df)
    except Exception:
        return pd.DataFrame()


def resample_weekly(daily_df: pd.DataFrame) -> pd.DataFrame:
    if daily_df is None or daily_df.empty:
        return pd.DataFrame()
    try:
        agg = {
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum",
        }
        wdf = daily_df.resample("W-FRI").agg(agg).dropna(subset=["Open", "High", "Low", "Close"])
        if wdf.empty:
            return pd.DataFrame()
        return add_indicators(wdf)
    except Exception:
        return pd.DataFrame()


def compute_timeframe_signals(df: pd.DataFrame) -> dict:
    if df is None or len(df) < 25:
        return {
            "label": "Neutral",
            "score": 0,
            "close": np.nan,
            "sma20": np.nan,
            "sma50": np.nan,
            "sma200": np.nan,
            "rsi": np.nan,
            "macd": np.nan,
            "macd_sig": np.nan,
            "bb_pos": "N/A",
            "obv_trend": "N/A",
            "reasons": ["Insufficient history"],
        }

    last = df.iloc[-1]
    score = 0
    reasons = []

    close = float(last["Close"])
    sma20 = float(last["SMA20"]) if pd.notna(last.get("SMA20")) else np.nan
    sma50 = float(last["SMA50"]) if pd.notna(last.get("SMA50")) else np.nan
    sma200 = float(last["SMA200"]) if pd.notna(last.get("SMA200")) else np.nan
    rsi = float(last["RSI"]) if pd.notna(last.get("RSI")) else np.nan
    macd = float(last["MACD"]) if pd.notna(last.get("MACD")) else np.nan
    macd_sig = float(last["MACD_Signal"]) if pd.notna(last.get("MACD_Signal")) else np.nan

    for sma_val, name in [(sma20, "SMA20"), (sma50, "SMA50"), (sma200, "SMA200")]:
        if pd.notna(sma_val):
            if close > sma_val:
                score += 1
                reasons.append(f"Price > {name}")
            else:
                score -= 1
                reasons.append(f"Price < {name}")

    if pd.notna(macd) and pd.notna(macd_sig):
        if macd > macd_sig:
            score += 1
            reasons.append("MACD > Signal")
        else:
            score -= 1
            reasons.append("MACD < Signal")

    if pd.notna(rsi):
        if 50 <= rsi <= 70:
            score += 1
            reasons.append(f"RSI bullish ({rsi:.1f})")
        elif rsi > 70:
            reasons.append(f"RSI overbought ({rsi:.1f})")
        elif rsi < 30:
            reasons.append(f"RSI oversold ({rsi:.1f})")
        else:
            score -= 1
            reasons.append(f"RSI weak ({rsi:.1f})")

    bb_up = last.get("BB_Upper", np.nan)
    bb_lo = last.get("BB_Lower", np.nan)
    if pd.notna(bb_up) and pd.notna(bb_lo) and (bb_up - bb_lo) > 0:
        pct_b = (close - bb_lo) / (bb_up - bb_lo)
        if pct_b >= 0.85:
            bb_pos = f"Upper Band ({pct_b * 100:.0f}%)"
        elif pct_b <= 0.15:
            bb_pos = f"Lower Band ({pct_b * 100:.0f}%)"
        else:
            bb_pos = f"Mid Channel ({pct_b * 100:.0f}%)"
    else:
        bb_pos = "N/A"

    lookback = min(10, len(df) - 1)
    obv_rising = df["OBV"].iloc[-1] > df["OBV"].iloc[-1 - lookback]
    obv_trend = "Rising" if obv_rising else "Falling"
    score += 1 if obv_rising else -1

    label = "Bullish" if score >= 2 else ("Bearish" if score <= -2 else "Neutral")

    return {
        "label": label,
        "score": score,
        "close": close,
        "sma20": sma20,
        "sma50": sma50,
        "sma200": sma200,
        "rsi": rsi,
        "macd": macd,
        "macd_sig": macd_sig,
        "bb_pos": bb_pos,
        "obv_trend": obv_trend,
        "reasons": reasons,
    }


def score_hail_mary(df: pd.DataFrame):
    if df is None or len(df) < 60:
        return 0, []
    signals = []
    recent = df.tail(20)
    prev = df.iloc[-40:-20]

    bb_q20 = df["BB_Width"].tail(120).quantile(0.20)
    bb_squeeze = pd.notna(recent["BB_Width"].iloc[-1]) and pd.notna(bb_q20) and recent["BB_Width"].iloc[-1] <= bb_q20
    bb_bounce = pd.notna(recent["BB_Lower"].iloc[-1]) and recent["Close"].iloc[-1] <= recent["BB_Lower"].iloc[-1] * 1.02
    if bb_squeeze:
        signals.append("BB Squeeze")
    elif bb_bounce:
        signals.append("Lower BB Tag")

    if recent["Low"].min() < prev["Low"].min() and recent["RSI"].min() > prev["RSI"].min():
        signals.append("RSI Bullish Div")

    mean_close = recent["Close"].mean()
    price_range_pct = (recent["High"].max() - recent["Low"].min()) / mean_close if mean_close > 0 else 1.0
    obv_rising = recent["OBV"].iloc[-1] > recent["OBV"].iloc[0]
    if price_range_pct < 0.12 and obv_rising:
        signals.append("Wyckoff Accum")

    return len(signals), signals


def badge_html(label: str, variant: str = "") -> str:
    if variant:
        cls = variant
    else:
        low = (label or "").lower()
        if "bull" in low or "open" in low:
            cls = "badge-bull"
        elif "bear" in low or "closed" in low:
            cls = "badge-bear"
        elif "low liq" in low:
            cls = "badge-warn"
        else:
            cls = "badge-neut"
    return f'<span class="asx-badge {cls}">{html.escape(label)}</span>'


# ---------------------------------------------------------------------------
# News Fetcher (yfinance + Google News AU RSS Fallback)
# ---------------------------------------------------------------------------
def _outlet_priority(source: str) -> int:
    s = (source or "").lower()
    for idx, outlet in enumerate(REPUTABLE_OUTLETS):
        if outlet in s:
            return idx
    return 99


def _parse_pub_date(raw) -> str:
    if raw is None or raw == "":
        return ""
    if isinstance(raw, (int, float)):
        try:
            return datetime.fromtimestamp(raw, tz=timezone.utc).strftime("%Y-%m-%d")
        except Exception:
            return ""
    s = str(raw).strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%
