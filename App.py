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
        "%Y-%m-%dT%H:%M:%SZ",
        "%a, %d %b %Y %H:%M:%S %Z",
        "%a, %d %b %Y %H:%M:%S %z",
    ):
        try:
            return datetime.strptime(s[:29], fmt).strftime("%Y-%m-%d")
        except Exception:
            continue
    return s[:16]


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_ticker_news(ticker: str) -> list:
    items = []
    seen_titles = set()
    short_code = ticker.replace(".AX", "")
    company = TICKER_NAMES.get(ticker, short_code)

    try:
        raw_news = yf.Ticker(ticker).news or []
        for entry in raw_news[:12]:
            content = entry.get("content") if isinstance(entry.get("content"), dict) else entry
            title = (content.get("title") or "").strip()
            if not title or title.lower() in seen_titles:
                continue
            link = (
                content.get("link")
                or (content.get("canonicalUrl") or {}).get("url")
                or (content.get("clickThroughUrl") or {}).get("url")
                or ""
            )
            source = (
                content.get("publisher")
                or (content.get("provider") or {}).get("displayName")
                or "Yahoo Finance"
            )
            pub_date = _parse_pub_date(content.get("pubDate") or content.get("providerPublishTime"))
            if link:
                seen_titles.add(title.lower())
                items.append(
                    {
                        "title": title,
                        "source": source,
                        "date": pub_date,
                        "link": link,
                        "priority": _outlet_priority(source),
                    }
                )
    except Exception:
        pass

    try:
        query = requests.utils.quote(f'"{company}" OR "{short_code}" ASX')
        rss_url = f"https://news.google.com/rss/search?q={query}&hl=en-AU&gl=AU&ceid=AU:en"
        resp = requests.get(rss_url, headers=HTTP_HEADERS, timeout=8)
        if resp.status_code == 200 and resp.content:
            root = ET.fromstring(resp.content)
            for item in root.findall(".//item")[:15]:
                title_raw = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                source_el = item.find("source")
                source = (source_el.text or "Google News").strip() if source_el is not None else "Google News"
                pub_date = _parse_pub_date(item.findtext("pubDate") or "")
                title = title_raw.rsplit(" - ", 1)[0].strip() if " - " in title_raw else title_raw
                if not title or not link or title.lower() in seen_titles:
                    continue
                seen_titles.add(title.lower())
                items.append(
                    {
                        "title": title,
                        "source": source,
                        "date": pub_date,
                        "link": link,
                        "priority": _outlet_priority(source),
                    }
                )
    except Exception:
        pass

    items.sort(
        key=lambda x: (
            x["priority"],
            -(int(x["date"].replace("-", "")) if re.match(r"^\d{4}-\d{2}-\d{2}$", x["date"]) else 0),
        )
    )
    return items[:12]


# ---------------------------------------------------------------------------
# Social / Public Feed Scanner: Reddit & 4chan /biz/
# ---------------------------------------------------------------------------
def strip_html_clean(raw_text: str) -> str:
    if not raw_text:
        return ""
    text = re.sub(r"<br\s*/?>", " ", raw_text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r">>\d+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_tickers(text: str) -> list:
    if not text:
        return []
    found = []
    for m in re.findall(r"(?:\$([A-Z0-9]{2,5})\b|\b([A-Z0-9]{2,5})\.AX\b)", text):
        tok = m[0] or m[1]
        if tok and tok not in TICKER_STOPWORDS and not tok.isdigit():
            found.append(tok)
    known_short = {t.replace(".AX", "") for t in ALL_TICKERS} | {
        "VAS", "VGS", "IVV", "NDQ", "FMG", "RIO", "ZIP", "LTR", "WES",
        "TLS", "QAN", "XRO", "REA", "GMG", "ALL", "BTC", "ETH", "SOL", "NVDA",
    }
    for tok in re.findall(r"\b([A-Z0-9]{3,4})\b", text):
        if tok in known_short and tok not in TICKER_STOPWORDS:
            found.append(tok)
    return list(dict.fromkeys(found))


@st.cache_data(ttl=900, show_spinner=False)
def fetch_reddit_subreddit(sub: str, limit: int = 10) -> tuple:
    posts = []
    try:
        url = f"https://www.reddit.com/r/{sub}/hot.json?limit={limit}"
        resp = requests.get(url, headers=HTTP_HEADERS, timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            for child in data.get("data", {}).get("children", []):
                p = child.get("data", {})
                if p.get("stickied") or p.get("over_18"):
                    continue
                title = (p.get("title") or "").strip()
                selftext = (p.get("selftext") or "")[:300]
                permalink = p.get("permalink") or ""
                if not title or not permalink:
                    continue
                posts.append(
                    {
                        "source": f"r/{sub}",
                        "title": title,
                        "snippet": strip_html_clean(selftext)[:180],
                        "url": f"https://www.reddit.com{permalink}",
                        "score": p.get("score", 0),
                        "comments": p.get("num_comments", 0),
                        "tickers": extract_tickers(f"{title} {selftext}"),
                    }
                )
            if posts:
                return posts, None
    except Exception:
        pass

    try:
        rss_url = f"https://www.reddit.com/r/{sub}/hot/.rss"
        resp = requests.get(rss_url, headers=HTTP_HEADERS, timeout=8)
        if resp.status_code == 200 and resp.content:
            root = ET.fromstring(resp.content)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns)[:limit]:
                title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
                link_el = entry.find("atom:link", ns)
                link = link_el.attrib.get("href", "") if link_el is not None else ""
                if not title or not link:
                    continue
                posts.append(
                    {
                        "source": f"r/{sub}",
                        "title": title,
                        "snippet": "",
                        "url": link,
                        "score": None,
                        "comments": None,
                        "tickers": extract_tickers(title),
                    }
                )
            if posts:
                return posts, None
    except Exception:
        pass

    return [], f"r/{sub} feed temporarily rate-limited from cloud IP."


@st.cache_data(ttl=900, show_spinner=False)
def fetch_4chan_biz(limit: int = 10) -> tuple:
    posts = []
    finance_keywords = {
        "asx", "stock", "stocks", "share", "shares", "etf", "market", "bull", "bear",
        "earnings", "dividend", "lithium", "gold", "oil", "uranium", "copper", "mining",
        "btc", "bitcoin", "eth", "crypto", "nvda", "s&p", "spy", "qqq", "fed", "rba",
        "chart", "calls", "puts", "portfolio", "trade", "trading", "investing", "ticker",
    }
    block_words = {"nsfw", "porn", "nude", "gore", "slur", "discord.gg", "telegram", "t.me/"}
    try:
        resp = requests.get("https://a.4cdn.org/biz/catalog.json", headers=HTTP_HEADERS, timeout=8)
        if resp.status_code != 200:
            return [], "/biz/ catalog temporarily unavailable from cloud IP."
        pages = resp.json()
        for page in pages[:4]:
            for thread in page.get("threads", []):
                no = thread.get("no")
                sub = strip_html_clean(thread.get("sub", ""))
                com = strip_html_clean(thread.get("com", ""))
                combined = f"{sub} {com}".strip()
                low = combined.lower()
                if not no or not combined or any(bw in low for bw in block_words):
                    continue
                tickers = extract_tickers(combined)
                if not any(kw in low for kw in finance_keywords) and not tickers:
                    continue
                title = sub if sub else (com[:95] + ("..." if len(com) > 95 else ""))
                posts.append(
                    {
                        "source": "/biz/",
                        "title": title,
                        "snippet": com[:180],
                        "url": f"https://boards.4chan.org/biz/thread/{no}",
                        "score": None,
                        "comments": thread.get("replies", 0),
                        "tickers": tickers,
                    }
                )
        posts.sort(key=lambda x: x.get("comments") or 0, reverse=True)
        return posts[:limit], None
    except Exception:
        return [], "/biz/ catalog temporarily unavailable from cloud IP."


# ---------------------------------------------------------------------------
# Future Price Action Scenarios (Educational Technical Model)
# ---------------------------------------------------------------------------
def build_pa_scenarios(df: pd.DataFrame, horizon_days: int = 60) -> dict:
    if df is None or len(df) < 40:
        return {}
    close = df["Close"]
    last_price = float(close.iloc[-1])
    daily_rets = close.pct_change().dropna()
    daily_vol = float(daily_rets.tail(60).std()) if len(daily_rets) >= 20 else float(daily_rets.std())
    atr14 = float(df["ATR14"].iloc[-1]) if pd.notna(df["ATR14"].iloc[-1]) else last_price * daily_vol

    recent60 = df.tail(60)
    swing_low = float(recent60["Low"].min())
    swing_high = float(recent60["High"].max())

    slope_20 = (last_price / float(close.iloc[-min(21, len(close))]) - 1.0) / 20.0
    slope_60 = (last_price / float(close.iloc[-min(61, len(close))]) - 1.0) / 60.0
    blended_drift = float(np.clip(0.5 * slope_20 + 0.5 * slope_60, -0.0025, 0.0025))

    t = np.arange(1, horizon_days + 1)
    sigma_t = daily_vol * np.sqrt(t)
    atr_scale = (atr14 / last_price) * np.sqrt(t) * 0.45
    band = 0.6 * sigma_t + 0.4 * atr_scale

    base_path = last_price * (1.0 + blended_drift * t)
    bull_path = last_price * np.maximum(1.02, 1.0 + (max(blended_drift, 0.0005) * t) + 1.15 * band)
    bear_path = np.maximum(0.01, last_price * (1.0 + (min(blended_drift, -0.0003) * t) - 1.15 * band))

    future_dates = pd.bdate_range(start=df.index[-1] + pd.Timedelta(days=1), periods=horizon_days)
    return {
        "last_price": last_price,
        "daily_vol_pct": daily_vol * 100.0,
        "atr14": atr14,
        "swing_low": swing_low,
        "swing_high": swing_high,
        "dates": future_dates,
        "bull": bull_path,
        "base": base_path,
        "bear": bear_path,
    }


# ---------------------------------------------------------------------------
# Reusable Deep-Dive Renderer (Shared by Tab 1 Expanders & Tab 2)
# ---------------------------------------------------------------------------
def render_ticker_deep_dive(ticker: str, key_prefix: str, prefetched_5y: pd.DataFrame = None) -> None:
    safe_tk = re.sub(r"[^A-Za-z0-9_]", "_", ticker)
    kp = f"{key_prefix}_{safe_tk}"
    short_code = ticker.replace(".AX", "")

    df_5y = prefetched_5y if (prefetched_5y is not None and not prefetched_5y.empty) else load_data(ticker, period="5y")
    if df_5y.empty:
        st.error(f"Could not load market data for `{ticker}`. Check the ticker symbol and try again.")
        return

    df_weekly_5y = resample_weekly(df_5y)
    daily_sig = compute_timeframe_signals(df_5y)
    weekly_sig = compute_timeframe_signals(df_weekly_5y)

    sub_chart, sub_news, sub_hist, sub_pa = st.tabs(
        [
            "🕯️ Chart & Signals",
            "🗞️ News & Intel",
            "📅 Historical",
            "🔮 PA Scenarios",
        ]
    )

    # ---- Sub-Tab 1: Chart & Daily/Weekly Signals ----
    with sub_chart:
        c1, c2, c3 = st.columns([1.8, 1.1, 1.3])
        chart_engine = c1.radio(
            "Chart Engine",
            ["TradingView Live Chart", "Python Technical Chart"],
            horizontal=True,
            key=f"{kp}_engine",
        )
        candle_freq = c2.radio(
            "Interval",
            ["Daily", "Weekly"],
            horizontal=True,
            key=f"{kp}_freq",
        )

        if chart_engine == "TradingView Live Chart":
            tv_preset = c3.selectbox(
                "Indicators",
                ["Clean Price + MAs", "Price + RSI"],
                index=0,
                key=f"{kp}_tv_preset",
            )
            tv_interval = "D" if candle_freq == "Daily" else "W"
            render_tradingview_widget(
                ticker,
                interval=tv_interval,
                study_preset=tv_preset,
                height=470,
            )
        else:
            tf_choice = c3.selectbox(
                "Timeframe",
                ["3mo", "6mo", "1y", "3y", "5y"],
                index=2,
                key=f"{kp}_tf",
            )
            show_bb = st.checkbox("Show Bollinger Bands", value=True, key=f"{kp}_bb")

            tf_days = {"3mo": 65, "6mo": 130, "1y": 252, "3y": 756, "5y": 1260}[tf_choice]
            plot_src = df_5y.tail(tf_days) if candle_freq == "Daily" else df_weekly_5y.tail(max(13, tf_days // 5))

            fig = make_subplots(
                rows=2,
                cols=1,
                shared_xaxes=True,
                vertical_spacing=0.04,
                row_heights=[0.76, 0.24],
            )
            fig.add_trace(
                go.Candlestick(
                    x=plot_src.index,
                    open=plot_src["Open"],
                    high=plot_src["High"],
                    low=plot_src["Low"],
                    close=plot_src["Close"],
                    name=ticker,
                ),
                row=1,
                col=1,
            )
            for col_name, color in [("SMA20", "#3b82f6"), ("SMA50", "#f59e0b"), ("SMA200", "#a855f7")]:
                if col_name in plot_src.columns and plot_src[col_name].notna().any():
                    fig.add_trace(
                        go.Scatter(
                            x=plot_src.index,
                            y=plot_src[col_name],
                            name=col_name,
                            line=dict(width=1.5, color=color),
                        ),
                        row=1,
                        col=1,
                    )
            if show_bb and "BB_Upper" in plot_src.columns:
                fig.add_trace(
                    go.Scatter(
                        x=plot_src.index,
                        y=plot_src["BB_Upper"],
                        name="BB Upper",
                        line=dict(width=1, dash="dot", color="rgba(148,163,184,0.7)"),
                    ),
                    row=1,
                    col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=plot_src.index,
                        y=plot_src["BB_Lower"],
                        name="BB Lower",
                        line=dict(width=1, dash="dot", color="rgba(148,163,184,0.7)"),
                        fill="tonexty",
                        fillcolor="rgba(148,163,184,0.08)",
                    ),
                    row=1,
                    col=1,
                )

            vol_colors = np.where(
                plot_src["Close"] >= plot_src["Open"],
                "rgba(34,197,94,0.55)",
                "rgba(239,68,68,0.55)",
            )
            fig.add_trace(
                go.Bar(x=plot_src.index, y=plot_src["Volume"], name="Volume", marker_color=vol_colors),
                row=2,
                col=1,
            )
            fig.update_layout(
                height=470,
                xaxis_rangeslider_visible=False,
                margin=dict(l=8, r=8, t=20, b=8),
                legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
                yaxis_title="Price ($ AUD)",
                yaxis2_title="Vol",
            )
            st.plotly_chart(fig, use_container_width=True, key=f"{kp}_plotly_main")

        # Side-by-side Daily vs Weekly Signal Dashboard
        d_col, w_col = st.columns(2)
        for col_box, title_tf, sig in [(d_col, "Daily Signals", daily_sig), (w_col, "Weekly Signals", weekly_sig)]:
            with col_box:
                sma20_s = f"${sig['sma20']:.2f}" if pd.notna(sig["sma20"]) else "N/A"
                sma50_s = f"${sig['sma50']:.2f}" if pd.notna(sig["sma50"]) else "N/A"
                sma200_s = f"${sig['sma200']:.2f}" if pd.notna(sig["sma200"]) else "N/A"
                rsi_s = f"{sig['rsi']:.1f}" if pd.notna(sig["rsi"]) else "N/A"
                macd_s = f"{sig['macd']:.3f} / {sig['macd_sig']:.3f}" if pd.notna(sig["macd"]) else "N/A"
                reasons_html = " · ".join(html.escape(r) for r in sig["reasons"][:4])
                render_html(
                    f"""
                    <div class="asx-card">
                        <div class="card-header-flex">
                            <span style="font-size:1.0rem;font-weight:700;">{html.escape(title_tf)}</span>
                            <span>{badge_html(sig['label'])}</span>
                        </div>
                        <div style="margin-top:6px;font-size:0.88rem;">
                            <b>SMAs (20/50/200):</b> {sma20_s} / {sma50_s} / {sma200_s}<br/>
                            <b>RSI-14:</b> {rsi_s} &nbsp;|&nbsp; <b>MACD:</b> {macd_s}<br/>
                            <b>BB:</b> {html.escape(sig['bb_pos'])} &nbsp;|&nbsp; <b>OBV:</b> {html.escape(sig['obv_trend'])}
                        </div>
                        <div class="small-muted" style="margin-top:5px;">{reasons_html}</div>
                    </div>
                    """
                )

    # ---- Sub-Tab 2: News & Recent Intel + ASX Announcements ----
    with sub_news:
        asx_code_url = f"https://www.asx.com.au/markets/company/{requests.utils.quote(short_code.upper(), safe='')}"
        render_html(
            f"""
            <div class="asx-card">
                <div class="card-header-flex">
                    <span><b>Official ASX Filings &amp; Price-Sensitive Announcements</b></span>
                    <a href="{html.escape(asx_code_url)}" target="_blank" rel="noopener noreferrer" style="font-weight:600;text-decoration:none;">
                        Open {html.escape(short_code)} on ASX.com.au ↗
                    </a>
                </div>
            </div>
            """
        )

        with st.spinner(f"Fetching headlines for {ticker}..."):
            news_items = fetch_ticker_news(ticker)
        if news_items:
            st.caption("Prioritising reputable outlets (AFR, ABC, Reuters, Bloomberg, SMH, Market Index, Yahoo Finance, Guardian).")
            for item in news_items:
                date_str = f" · {item['date']}" if item["date"] else ""
                render_html(
                    f"""
                    <div class="asx-card">
                        <span class="asx-badge badge-src">{html.escape(item['source'])}</span>
                        <span class="small-muted">{html.escape(date_str)}</span>
                        <div style="margin-top:5px;font-size:0.96rem;font-weight:600;">
                            <a href="{html.escape(item['link'])}" target="_blank" rel="noopener noreferrer">{html.escape(item['title'])}</a>
                        </div>
                    </div>
                    """
                )
        else:
            st.info(
                f"No live headlines returned right now. Browse directly on "
                f"[ASX Announcements]({asx_code_url}), "
                f"[Google News AU](https://news.google.com/search?q={requests.utils.quote(short_code)}+ASX&hl=en-AU&gl=AU&ceid=AU:en), or "
                f"[Market Index](https://www.marketindex.com.au/asx/{requests.utils.quote(short_code.lower())})."
            )

    # ---- Sub-Tab 3: Historical Trends ----
    with sub_hist:
        close_s = df_5y["Close"]
        last_px = float(close_s.iloc[-1])

        def _ret_over(days: int):
            if len(close_s) <= days:
                return np.nan
            return (last_px / float(close_s.iloc[-1 - days]) - 1.0) * 100.0

        ytd_slice = close_s[close_s.index.year == close_s.index[-1].year]
        ytd_ret = (last_px / float(ytd_slice.iloc[0]) - 1.0) * 100.0 if len(ytd_slice) > 1 else np.nan

        perf_df = pd.DataFrame(
            [
                {
                    "1W": _ret_over(5),
                    "1M": _ret_over(21),
                    "3M": _ret_over(63),
                    "6M": _ret_over(126),
                    "1Y": _ret_over(252),
                    "YTD": ytd_ret,
                }
            ]
        )
        perf_styler = _styler_map(
            perf_df.style,
            lambda v: "color:#22c55e;font-weight:600;" if pd.notna(v) and v > 0 else ("color:#ef4444;font-weight:600;" if pd.notna(v) and v < 0 else ""),
        )
        st.dataframe(perf_styler.format("{:+.1f}%", na_rep="-"), use_container_width=True, hide_index=True)

        df_1y = df_5y.tail(252)
        hi_52 = float(df_1y["High"].max())
        lo_52 = float(df_1y["Low"].min())
        pos_52 = float(np.clip(((last_px - lo_52) / (hi_52 - lo_52) * 100.0) if hi_52 > lo_52 else 50.0, 0.0, 100.0))

        rets_1y = df_1y["Close"].pct_change().dropna()
        ann_vol = float(rets_1y.std() * np.sqrt(252) * 100.0) if not rets_1y.empty else np.nan
        max_dd_1y = float(((df_1y["Close"] / df_1y["Close"].cummax()) - 1.0).min() * 100.0)
        avg_vol_20 = float(df_1y["Volume"].tail(20).mean())
        cur_vol = float(df_1y["Volume"].iloc[-1])
        vol_ratio = (cur_vol / avg_vol_20) if avg_vol_20 > 0 else np.nan
        avg_turn_20 = float(df_1y["AvgTurnover20"].iloc[-1]) if pd.notna(df_1y["AvgTurnover20"].iloc[-1]) else np.nan

        render_html(
            f"""
            <div class="asx-card">
                <div class="card-header-flex" style="font-size:0.86rem;">
                    <span>52W Low: <b>${lo_52:.2f}</b></span>
                    <span>Now: <b>${last_px:.2f}</b> ({pos_52:.0f}%)</span>
                    <span>52W High: <b>${hi_52:.2f}</b></span>
                </div>
                <div class="range-bar-bg">
                    <div class="range-bar-fill" style="width:100%;"></div>
                    <div class="range-marker" style="left:{pos_52:.1f}%;"></div>
                </div>
            </div>
            """
        )

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("1Y Volatility", f"{ann_vol:.1f}%" if pd.notna(ann_vol) else "N/A")
        r2.metric("1Y Max DD", f"{max_dd_1y:.1f}%")
        r3.metric("Vol vs 20D", f"{vol_ratio:.2f}x" if pd.notna(vol_ratio) else "N/A", f"{cur_vol:,.0f}")
        r4.metric("20D Avg Turnover", format_aud_turnover(avg_turn_20))

        try:
            monthly = df_5y["Close"].resample("ME").last().pct_change().dropna().tail(18) * 100.0
        except ValueError:
            monthly = df_5y["Close"].resample("M").last().pct_change().dropna().tail(18) * 100.0

        if not monthly.empty:
            m_colors = ["#22c55e" if v >= 0 else "#ef4444" for v in monthly.values]
            m_fig = go.Figure(
                go.Bar(
                    x=[d.strftime("%b %y") for d in monthly.index],
                    y=monthly.values,
                    marker_color=m_colors,
                    text=[f"{v:+.1f}%" for v in monthly.values],
                    textposition="outside",
                )
            )
            m_fig.update_layout(height=300, margin=dict(l=8, r=8, t=18, b=8), yaxis_title="Monthly %")
            st.plotly_chart(m_fig, use_container_width=True, key=f"{kp}_monthly")

    # ---- Sub-Tab 4: Future PA Scenarios (Speculative) ----
    with sub_pa:
        st.caption(
            "**Speculative Technical Scenarios Only:** Bull / Base / Bear cones are mechanically derived from "
            "ATR-14, historical volatility, 60D swing pivots, and capped trend slope—not price guarantees or financial advice."
        )
        horizon = st.slider(
            "Projection Horizon (trading days)",
            30,
            90,
            60,
            step=15,
            key=f"{kp}_horizon",
        )
        scen = build_pa_scenarios(df_5y, horizon_days=horizon)
        if not scen:
            st.info("Not enough historical bars to build scenario cones.")
        else:
            lp = scen["last_price"]
            bull_end = float(scen["bull"][-1])
            base_end = float(scen["base"][-1])
            bear_end = float(scen["bear"][-1])

            sc1, sc2, sc3 = st.columns(3)
            with sc1:
                render_html(
                    f"""
                    <div class="asx-card">
                        {badge_html("Bull")}
                        <div style="font-size:1.25rem;font-weight:700;margin-top:4px;">${bull_end:.2f}
                            <span style="font-size:0.86rem;color:#22c55e;">({(bull_end / lp - 1) * 100:+.1f}%)</span>
                        </div>
                        <div class="small-muted">60D High: ${scen['swing_high']:.2f}</div>
                    </div>
                    """
                )
            with sc2:
                render_html(
                    f"""
                    <div class="asx-card">
                        {badge_html("Base")}
                        <div style="font-size:1.25rem;font-weight:700;margin-top:4px;">${base_end:.2f}
                            <span style="font-size:0.86rem;color:#eab308;">({(base_end / lp - 1) * 100:+.1f}%)</span>
                        </div>
                        <div class="small-muted">Daily Vol: {scen['daily_vol_pct']:.2f}%</div>
                    </div>
                    """
                )
            with sc3:
                render_html(
                    f"""
                    <div class="asx-card">
                        {badge_html("Bear")}
                        <div style="font-size:1.25rem;font-weight:700;margin-top:4px;">${bear_end:.2f}
                            <span style="font-size:0.86rem;color:#ef4444;">({(bear_end / lp - 1) * 100:+.1f}%)</span>
                        </div>
                        <div class="small-muted">60D Low: ${scen['swing_low']:.2f}</div>
                    </div>
                    """
                )

            hist_tail = df_5y.tail(90)
            pa_fig = go.Figure()
            pa_fig.add_trace(go.Scatter(x=hist_tail.index, y=hist_tail["Close"], name="Close", line=dict(width=2, color="#3b82f6")))
            pa_fig.add_trace(go.Scatter(x=scen["dates"], y=scen["bull"], name="Bull", line=dict(width=2, dash="dash", color="#22c55e")))
            pa_fig.add_trace(go.Scatter(x=scen["dates"], y=scen["base"], name="Base", line=dict(width=2, dash="dot", color="#eab308")))
            pa_fig.add_trace(
                go.Scatter(
                    x=scen["dates"],
                    y=scen["bear"],
                    name="Bear",
                    line=dict(width=2, dash="dash", color="#ef4444"),
                    fill="tonexty",
                    fillcolor="rgba(239,68,68,0.06)",
                )
            )
            pa_fig.add_hline(y=scen["swing_high"], line_dash="dot", line_color="rgba(34,197,94,0.45)")
            pa_fig.add_hline(y=scen["swing_low"], line_dash="dot", line_color="rgba(239,68,68,0.45)")
            pa_fig.update_layout(
                height=360,
                margin=dict(l=8, r=8, t=20, b=8),
                yaxis_title="Price ($ AUD)",
                legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
            )
            st.plotly_chart(pa_fig, use_container_width=True, key=f"{kp}_pa_fig")


# ---------------------------------------------------------------------------
# Header with Live ASX Open/Closed Badge
# ---------------------------------------------------------------------------
is_asx_open, asx_lbl, syd_time = get_asx_market_status()
render_html(
    f"""
    <div class="card-header-flex" style="margin-bottom:4px;">
        <span style="font-size:1.65rem;font-weight:700;">🐍 Snakes Sneaky Trade Snatcher</span>
        <span>{badge_html(asx_lbl)}<span class="small-muted">{html.escape(syd_time)}</span></span>
    </div>
    """
)
st.caption("Educational technical scanner using delayed Yahoo Finance & public feed data. Not financial advice.")

tab1, tab2, tab3, tab4 = st.tabs(["Watchlist", "Deep-Dive", "Social", "Backtest"])

# ===========================================================================
# TAB 1: DECLUTTERED WATCHLIST + INLINE EXPANDABLE TICKERS
# ===========================================================================
with tab1:
    top_l, top_r = st.columns([3.2, 1])
    with top_l:
        custom_scan_raw = st.text_input(
            "Add custom ASX ticker(s)",
            value="",
            placeholder="Add custom tickers (e.g. FMG, RIO, WES)",
            label_visibility="collapsed",
            key="tab1_custom_scan",
        )
    with top_r:
        if st.button("🔄 Refresh", use_container_width=True, key="tab1_refresh"):
            load_batch_data.clear()
            load_data.clear()

    extra_custom = [
        normalize_asx_ticker(x) for x in custom_scan_raw.split(",") if normalize_asx_ticker(x)
    ]

    with st.spinner("Scanning ASX watchlist..."):
        # Single batched 5y download for ALL_TICKERS (ensures Weekly SMA200 is populated)
        data_map = dict(load_batch_data(tuple(ALL_TICKERS), period="5y"))
        # Single-ticker pulls only for user-entered custom symbols not already in batch
        for ct in extra_custom:
            if ct not in data_map:
                cdf = load_data(ct, period="5y")
                if not cdf.empty:
                    data_map[ct] = cdf

    scan_universe = list(dict.fromkeys(ALL_TICKERS + extra_custom))
    rows = []
    hail_marys = []

    for t in scan_universe:
        df = data_map.get(t)
        if df is None or df.empty or len(df) < 25:
            continue
        wdf = resample_weekly(df)
        d_sig = compute_timeframe_signals(df)
        w_sig = compute_timeframe_signals(wdf)

        last_close = float(df["Close"].iloc[-1])
        chg_1m = ((last_close / float(df["Close"].iloc[-21])) - 1.0) * 100.0
        rsi_now = float(df["RSI"].iloc[-1]) if pd.notna(df["RSI"].iloc[-1]) else np.nan
        avg_turn = float(df["AvgTurnover20"].iloc[-1]) if pd.notna(df["AvgTurnover20"].iloc[-1]) else np.nan
        low_liq = pd.notna(avg_turn) and avg_turn < LOW_LIQ_THRESHOLD_AUD
        score, sigs = score_hail_mary(df)

        if t in TOP_10:
            cat = "Top 10"
        elif t in NEWS_5:
            cat = "News 5"
        elif t in EXTRA_SCAN:
            cat = "Scanner Pool"
        else:
            cat = "Custom"

        rows.append(
            {
                "ticker": t,
                "short": t.replace(".AX", ""),
                "name": TICKER_NAMES.get(t, t.replace(".AX", "")),
                "group": cat,
                "price": last_close,
                "chg_1m": chg_1m,
                "rsi": rsi_now,
                "turnover": avg_turn,
                "low_liq": low_liq,
                "daily": d_sig["label"],
                "weekly": w_sig["label"],
                "patterns": sigs,
                "df_5y": df,
            }
        )
        if score > 0:
            hail_marys.append(
                (score, t, last_close, rsi_now, d_sig["label"], w_sig["label"], sigs, avg_turn, low_liq)
            )

    if not rows:
        st.warning("Unable to fetch Yahoo Finance data right now. Tap Refresh in a moment.")
    else:
        st.subheader("🚀 Top 3 Hail Mary Setups")
        hail_marys.sort(key=lambda x: (x[0], -(x[3] if pd.notna(x[3]) else 50)), reverse=True)
        if hail_marys:
            hm_cols = st.columns(min(3, len(hail_marys)))
            for idx, (score, t, price, rsi, d_lbl, w_lbl, sigs, avg_turn, low_liq) in enumerate(hail_marys[:3]):
                with hm_cols[idx]:
                    rsi_txt = f"{rsi:.0f}" if pd.notna(rsi) else "-"
                    pats_txt = " · ".join(sigs)
                    turn_txt = format_aud_turnover(avg_turn)
                    liq_badge = badge_html("Low Liq", "badge-warn") if low_liq else ""
                    render_html(
                        f"""
                        <div class="asx-card">
                            <div class="card-header-flex">
                                <span style="font-weight:700;font-size:1.0rem;">{html.escape(t.replace('.AX', ''))} — ${price:.2f}</span>
                                <span class="small-muted">{html.escape(turn_txt)}</span>
                            </div>
                            <div class="small-muted" style="margin:3px 0 6px 0;">RSI {rsi_txt} &nbsp;|&nbsp; {html.escape(pats_txt)}</div>
                            <div>{badge_html(f"D: {d_lbl}")}{badge_html(f"W: {w_lbl}")}{liq_badge}</div>
                        </div>
                        """
                    )
        else:
            st.caption("No strong squeeze, divergence, or accumulation setups triggered today.")

        st.caption("Tap any ticker below to expand, then toggle **Load full chart, news & analysis** on demand.")

        for grp_key, heading in [
            ("Top 10", "🏆 Top 10 ASX Leaders"),
            ("News 5", "📰 5 News-Cycle Contenders"),
            ("Scanner Pool", "🎯 Scanner Pool"),
            ("Custom", "✨ Custom Tickers"),
        ]:
            grp_rows = [r for r in rows if r["group"] == grp_key]
            if not grp_rows:
                continue
            st.subheader(heading)
            for r in grp_rows:
                rsi_lbl = f"{r['rsi']:.0f}" if pd.notna(r["rsi"]) else "-"
                turn_lbl = format_aud_turnover(r["turnover"])
                liq_tag = " · ⚠️ Low Liq" if r["low_liq"] else ""
                pat_tag = f" · ⚡ {', '.join(r['patterns'])}" if r["patterns"] else ""
                exp_label = (
                    f"{r['short']} — ${r['price']:.2f} | 1M: {r['chg_1m']:+.1f}% | "
                    f"RSI: {rsi_lbl} | {turn_lbl}{liq_tag} | D: {r['daily']} · W: {r['weekly']}{pat_tag}"
                )
                with st.expander(exp_label, expanded=False):
                    safe_tk = re.sub(r"[^A-Za-z0-9_]", "_", r["ticker"])
                    load_full = st.toggle(
                        "Load full chart, news & analysis",
                        value=False,
                        key=f"tab1_load_{safe_tk}",
                    )
                    if load_full:
                        render_ticker_deep_dive(r["ticker"], key_prefix="tab1_exp", prefetched_5y=r["df_5y"])
                    else:
                        st.caption(
                            f"{r['name']} ({to_tradingview_symbol(r['ticker'])}) · 20D Avg Turnover: {turn_lbl} — "
                            f"toggle on above to load TradingView chart, ASX announcements, headlines, and PA scenarios."
                        )

# ===========================================================================
# TAB 2: DEDICATED DEEP-DIVE TICKER ANALYSIS
# ===========================================================================
with tab2:
    f1, f2, f3 = st.columns([1.1, 2.0, 1.4])
    group_filter = f1.selectbox("Group", ["All Watchlist", "Top 10", "News 5", "Scanner Pool"], key="tab2_group")
    if group_filter == "Top 10":
        pool = TOP_10
    elif group_filter == "News 5":
        pool = NEWS_5
    elif group_filter == "Scanner Pool":
        pool = EXTRA_SCAN
    else:
        pool = ALL_TICKERS

    selected_dropdown = f2.selectbox(
        "Select ASX Ticker",
        pool,
        format_func=lambda x: f"{x.replace('.AX', '')} — {TICKER_NAMES.get(x, x)}",
        key="tab2_select",
    )
    custom_dd = f3.text_input("Custom .AX ticker", value="", placeholder="e.g. FMG or RIO.AX", key="tab2_custom")
    active_ticker = normalize_asx_ticker(custom_dd) if custom_dd.strip() else selected_dropdown

    active_short = active_ticker.replace(".AX", "")
    active_name = TICKER_NAMES.get(active_ticker, active_ticker)
    render_html(
        f"""
        <div style="font-size:1.25rem;font-weight:700;margin:6px 0 10px 0;">
            {html.escape(active_short)} — {html.escape(active_name)}
            <span class="small-muted">({html.escape(to_tradingview_symbol(active_ticker))})</span>
        </div>
        """
    )
    render_ticker_deep_dive(active_ticker, key_prefix="tab2_main", prefetched_5y=data_map.get(active_ticker))

# ===========================================================================
# TAB 3: REDDIT & /biz/ CONTENDERS
# ===========================================================================
with tab3:
    st.warning(
        "**High-Risk Speculation Disclaimer:** Social media and anonymous forum chatter is unverified, noisy, and "
        "frequently wrong or promotional. Use strictly for awareness—never as financial advice."
    )

    if st.button("🔄 Refresh Social Feeds", key="tab3_refresh"):
        fetch_reddit_subreddit.clear()
        fetch_4chan_biz.clear()

    all_posts = []
    feed_warnings = []

    with st.spinner("Scanning public Reddit & /biz/ feeds..."):
        for sub in ["ASX_Bets", "AusFinance", "investing"]:
            posts, warn = fetch_reddit_subreddit(sub, limit=10)
            all_posts.extend(posts)
            if warn:
                feed_warnings.append((f"r/{sub}", f"https://www.reddit.com/r/{sub}/", warn))

        biz_posts, biz_warn = fetch_4chan_biz(limit=10)
        all_posts.extend(biz_posts)
        if biz_warn:
            feed_warnings.append(("/biz/", "https://boards.4chan.org/biz/catalog", biz_warn))

    ticker_counts = Counter()
    for p in all_posts:
        for tk in p.get("tickers", []):
            ticker_counts[tk] += 1

    if ticker_counts:
        st.subheader("🔥 Most Mentioned Tickers")
        top_mentions = ticker_counts.most_common(12)
        chips_html = "".join(
            f'<span class="asx-badge badge-info">${html.escape(tk)} ({cnt})</span>' for tk, cnt in top_mentions
        )
        render_html(f'<div class="asx-card">{chips_html}</div>')

    # Cap fallback cards at max 2 columns per row for clean mobile/desktop readability
    if feed_warnings:
        st.caption("Some public feeds rate-limit cloud IPs—use the direct links below:")
        for start in range(0, len(feed_warnings), 2):
            row_items = feed_warnings[start:start + 2]
            fb_cols = st.columns(len(row_items))
            for col_box, (name, url, msg) in zip(fb_cols, row_items):
                with col_box:
                    render_html(
                        f"""
                        <div class="asx-card">
                            <span class="asx-badge badge-src">{html.escape(name)}</span>
                            <div class="small-muted" style="margin:5px 0;">{html.escape(msg)}</div>
                            <a href="{html.escape(url)}" target="_blank" rel="noopener noreferrer">Open {html.escape(name)} ↗</a>
                        </div>
                        """
                    )

    if all_posts:
        src_filter = st.multiselect(
            "Filter Sources",
            ["r/ASX_Bets", "r/AusFinance", "r/investing", "/biz/"],
            default=["r/ASX_Bets", "r/AusFinance", "r/investing", "/biz/"],
            key="tab3_src_filter",
        )
        filtered = [p for p in all_posts if p["source"] in src_filter]
        st.subheader(f"🗣️ Live Threads ({len(filtered)})")
        for p in filtered[:24]:
            tk_badges = "".join(
                f'<span class="asx-badge badge-info">${html.escape(tk)}</span>' for tk in p.get("tickers", [])[:5]
            )
            meta_parts = []
            if p.get("score") is not None:
                meta_parts.append(f"▲ {p['score']}")
            if p.get("comments") is not None:
                meta_parts.append(f"💬 {p['comments']}")
            meta_str = " · ".join(meta_parts)
            snippet_html = f'<div class="small-muted" style="margin-top:4px;">{html.escape(p["snippet"])}</div>' if p.get("snippet") else ""
            render_html(
                f"""
                <div class="asx-card">
                    <div class="card-header-flex">
                        <div><span class="asx-badge badge-src">{html.escape(p['source'])}</span>{tk_badges}</div>
                        <span class="small-muted">{html.escape(meta_str)}</span>
                    </div>
                    <div style="margin-top:5px;font-size:0.96rem;font-weight:600;">
                        <a href="{html.escape(p['url'])}" target="_blank" rel="noopener noreferrer">{html.escape(p['title'])}</a>
                    </div>
                    {snippet_html}
                </div>
                """
            )
    elif not feed_warnings:
        st.info("No finance threads found in the current snapshot. Try refreshing in a moment.")

# ===========================================================================
# TAB 4: $1,000 BACKTESTER
# ===========================================================================
with tab4:
    st.subheader("Test a $1,000 SMA Strategy vs. Buy & Hold VAS.AX")
    b1, b2, b3 = st.columns([2, 1.5, 1])
    bt_select = b1.selectbox("Select ASX Stock", ALL_TICKERS, index=0, key="bt_ticker")
    bt_custom = b2.text_input("Or custom .AX ticker", value="", placeholder="e.g. FMG", key="bt_custom")
    period = b3.selectbox("Timeframe", ["1y", "3y", "5y"], index=1, key="bt_period")
    bt_ticker = normalize_asx_ticker(bt_custom) if bt_custom.strip() else bt_select

    c1, c2, c3, c4 = st.columns(4)
    sma_fast = c1.slider("Fast MA (days)", 5, 50, 20, key="bt_fast")
    sma_slow = c2.slider("Slow MA (days)", 20, 200, 50, key="bt_slow")
    stop_pct = c3.slider("Stop-Loss %", 1, 15, 5, key="bt_stop") / 100.0
    brokerage = c4.slider("Brokerage / trade ($)", 0.0, 10.0, 3.0, 0.5, key="bt_brok")

    if sma_fast >= sma_slow:
        st.warning("Fast MA must be smaller than Slow MA for a valid crossover backtest.")
    else:
        stock = load_data(bt_ticker, period=period)
        bench = load_data("VAS.AX", period=period)

        if stock.empty or bench.empty:
            st.error(f"Could not load backtest data for `{bt_ticker}` or `VAS.AX`.")
        else:
            stock = stock.copy()
            stock["SMA_F"] = stock["Close"].rolling(sma_fast).mean()
            stock["SMA_S"] = stock["Close"].rolling(sma_slow).mean()
            stock = stock.dropna(subset=["SMA_F", "SMA_S"])
            common = stock.index.intersection(bench.index)
            stock, bench = stock.loc[common].copy(), bench.loc[common].copy()

            if len(stock) < 5:
                st.warning("Not enough overlapping trading days for this MA window and timeframe.")
            else:
                cash, shares, entry_price, cost_basis = 1000.0, 0.0, 0.0, 0.0
                trades, wins, fees = 0, 0, 0.0
                equity = []

                for i in range(len(stock)):
                    today = stock.iloc[i]
                    if i > 0:
                        yest = stock.iloc[i - 1]
                        buy_sig = yest["SMA_F"] > yest["SMA_S"]
                        sell_sig = yest["SMA_F"] < yest["SMA_S"]

                        if shares > 0:
                            stop_px = entry_price * (1 - stop_pct)
                            hit_stop = today["Low"] <= stop_px
                            if hit_stop or sell_sig:
                                raw_exit = min(today["Open"], stop_px) if hit_stop else today["Open"]
                                proceeds = (shares * raw_exit * 0.999) - brokerage
                                cash = max(0.0, proceeds)
                                fees += brokerage
                                trades += 1
                                if proceeds > cost_basis:
                                    wins += 1
                                shares = 0.0
                        elif buy_sig and cash > brokerage:
                            entry_price = today["Open"] * 1.001
                            cost_basis = cash
                            shares = (cash - brokerage) / entry_price
                            fees += brokerage
                            cash = 0.0
                    equity.append(cash + shares * today["Close"])

                stock["Bot"] = equity
                bench["VAS"] = (1000.0 / bench["Open"].iloc[0]) * bench["Close"]

                bot_final = float(stock["Bot"].iloc[-1])
                vas_final = float(bench["VAS"].iloc[-1])
                win_rate = (wins / trades * 100.0) if trades > 0 else 0.0
                bot_dd = float(((stock["Bot"] / stock["Bot"].cummax()) - 1.0).min() * 100.0)
                vas_dd = float(((bench["VAS"] / bench["VAS"].cummax()) - 1.0).min() * 100.0)

                m1, m2, m3, m4, m5 = st.columns(5)
                m1.metric("Bot Final ($)", f"${bot_final:.2f}", f"{(bot_final / 10 - 100):+.1f}%")
                m2.metric("Hold VAS ($)", f"${vas_final:.2f}", f"{(vas_final / 10 - 100):+.1f}%")
                m3.metric("Win Rate", f"{win_rate:.1f}%", f"{wins}/{trades} closed")
                m4.metric("Bot Max DD", f"{bot_dd:.1f}%", f"VAS: {vas_dd:.1f}%", delta_color="off")
                m5.metric("Trades / Fees", f"{trades}", f"-${fees:.0f} fees", delta_color="inverse")

                bt_fig = go.Figure()
                bt_fig.add_trace(
                    go.Scatter(
                        x=stock.index,
                        y=stock["Bot"],
                        name=f"Bot ({bt_ticker})",
                        line=dict(width=2.5, color="#3b82f6"),
                    )
                )
                bt_fig.add_trace(
                    go.Scatter(
                        x=bench.index,
                        y=bench["VAS"],
                        name="Buy & Hold VAS.AX",
                        line=dict(width=2, dash="dash", color="#94a3b8"),
                    )
                )
                bt_fig.update_layout(
                    height=360,
                    margin=dict(l=8, r=8, t=20, b=8),
                    yaxis_title="Portfolio Value ($ AUD)",
                    legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
                )
                st.plotly_chart(bt_fig, use_container_width=True, key="bt_equity_fig")
