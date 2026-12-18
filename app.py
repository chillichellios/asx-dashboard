import html
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

# ---------------------------------------------------------------------------
# Page Config & Theme-Safe CSS
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="ASX Strategy & Scanner",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
.asx-card {
    background: rgba(128, 128, 128, 0.08);
    border: 1px solid rgba(128, 128, 128, 0.22);
    border-radius: 12px;
    padding: 14px 16px;
    margin-bottom: 12px;
}
.asx-badge {
    display: inline-block;
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    margin-right: 6px;
    margin-bottom: 4px;
}
.badge-bull { background: rgba(34, 197, 94, 0.18); color: #22c55e; border: 1px solid rgba(34, 197, 94, 0.45); }
.badge-bear { background: rgba(239, 68, 68, 0.18); color: #ef4444; border: 1px solid rgba(239, 68, 68, 0.45); }
.badge-neut { background: rgba(234, 179, 8, 0.18); color: #eab308; border: 1px solid rgba(234, 179, 8, 0.45); }
.badge-info { background: rgba(59, 130, 246, 0.18); color: #3b82f6; border: 1px solid rgba(59, 130, 246, 0.45); }
.badge-src  { background: rgba(168, 85, 247, 0.16); color: #a855f7; border: 1px solid rgba(168, 85, 247, 0.40); }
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
</style>
""",
    unsafe_allow_html=True,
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
    "User-Agent": "ASXStrategyScanner/2.1 (Educational Streamlit Dashboard; +https://github.com/chillichellios/asx-dashboard)"
}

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
# Helpers: Ticker Normalization, TradingView Embed & Technical Indicators
# ---------------------------------------------------------------------------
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


def render_tradingview_widget(ticker: str, interval: str = "D", height: int = 530) -> None:
    tv_symbol = to_tradingview_symbol(ticker)
    widget_config = {
        "autosize": True,
        "symbol": tv_symbol,
        "interval": interval,
        "timezone": "Australia/Sydney",
        "theme": "dark",
        "style": "1",
        "locale": "en",
        "enable_publishing": False,
        "allow_symbol_change": True,
        "calendar": False,
        "hide_volume": False,
        "studies": ["STD;SMA", "STD;RSI", "STD;MACD"],
        "support_host": "https://www.tradingview.com",
    }
    config_json = json.dumps(widget_config)
    tv_html = f"""
    <div class="tradingview-widget-container" style="height:{height}px;width:100%;">
      <div class="tradingview-widget-container__widget" style="height:calc(100% - 24px);width:100%;"></div>
      <div class="tradingview-widget-copyright" style="font-size:11px;opacity:0.7;text-align:right;margin-top:4px;">
        <a href="https://www.tradingview.com/symbols/{html.escape(tv_symbol.replace(':', '-'))}/" rel="noopener nofollow" target="_blank" style="color:#60a5fa;text-decoration:none;">
          Track {html.escape(tv_symbol)} on TradingView ↗
        </a>
      </div>
      <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" async>
      {config_json}
      </script>
    </div>
    """
    components.html(tv_html, height=height + 10)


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

    prev_close = close.shift(1)
    tr = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
        axis=1,
    ).max(axis=1)
    d["ATR14"] = tr.rolling(14).mean()
    return d


@st.cache_data(ttl=1800, show_spinner=False)
def load_data(ticker: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame:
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
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        needed = {"Open", "High", "Low", "Close", "Volume"}
        if not needed.issubset(set(df.columns)):
            return pd.DataFrame()
        df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
        if df.empty:
            return pd.DataFrame()
        return add_indicators(df)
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
            bb_pos = f"Upper Band ({pct_b*100:.0f}%)"
        elif pct_b <= 0.15:
            bb_pos = f"Lower Band ({pct_b*100:.0f}%)"
        else:
            bb_pos = f"Mid Channel ({pct_b*100:.0f}%)"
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


def badge_html(label: str) -> str:
    low = (label or "").lower()
    if "bull" in low:
        cls = "badge-bull"
    elif "bear" in low:
        cls = "badge-bear"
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
# Header
# ---------------------------------------------------------------------------
st.title("📈 ASX Strategy, Scanner & Research Hub")
st.caption("Educational technical scanner using delayed Yahoo Finance & public feed data. Not financial advice.")

tab1, tab2, tab3, tab4 = st.tabs(
    [
        "🔍 Watchlist & Hail Marys",
        "📊 Deep-Dive Ticker Analysis",
        "💬 Reddit & /biz/ Contenders",
        "🧪 $1,000 Backtester",
    ]
)

# ===========================================================================
# TAB 1: WATCHLIST & HAIL MARYS
# ===========================================================================
with tab1:
    top_bar_l, top_bar_r = st.columns([3, 1])
    with top_bar_l:
        custom_scan_raw = st.text_input(
            "Add custom ASX ticker(s) to scan (comma-separated, e.g. FMG, RIO, XRO)",
            value="",
            placeholder="e.g. FMG, RIO, WES",
            key="custom_scan_input",
        )
    with top_bar_r:
        st.write("")
        st.write("")
        if st.button("🔄 Refresh Market Scan", use_container_width=True):
            st.cache_data.clear()

    extra_custom = [
        normalize_asx_ticker(x) for x in custom_scan_raw.split(",") if normalize_asx_ticker(x)
    ]
    scan_universe = list(dict.fromkeys(ALL_TICKERS + extra_custom))

    rows = []
    hail_marys = []

    with st.spinner("Scanning ASX watchlist & computing Daily/Weekly signals..."):
        for t in scan_universe:
            df = load_data(t, period="1y")
            if df.empty or len(df) < 25:
                continue
            wdf = resample_weekly(df)
            d_sig = compute_timeframe_signals(df)
            w_sig = compute_timeframe_signals(wdf)

            last_close = float(df["Close"].iloc[-1])
            chg_1m = ((last_close / float(df["Close"].iloc[-21])) - 1.0) * 100.0
            rsi_now = float(df["RSI"].iloc[-1]) if pd.notna(df["RSI"].iloc[-1]) else np.nan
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
                    "Ticker": t.replace(".AX", ""),
                    "Name": TICKER_NAMES.get(t, t.replace(".AX", "")),
                    "Group": cat,
                    "Price ($)": round(last_close, 2),
                    "1M %": round(chg_1m, 1),
                    "RSI": round(rsi_now, 1) if pd.notna(rsi_now) else None,
                    "Daily": d_sig["label"],
                    "Weekly": w_sig["label"],
                    "Patterns": ", ".join(sigs) if sigs else "-",
                }
            )
            if score > 0:
                hail_marys.append((score, t, last_close, rsi_now, d_sig["label"], w_sig["label"], sigs))

    summary_df = pd.DataFrame(rows)

    if summary_df.empty:
        st.warning("Unable to fetch Yahoo Finance data right now. Try clicking Refresh Market Scan in a moment.")
    else:
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Tickers Scanned", len(summary_df))
        k2.metric("Hail Mary Setups", len(hail_marys))
        k3.metric("Bullish Daily", int((summary_df["Daily"] == "Bullish").sum()))
        k4.metric("Bullish Weekly", int((summary_df["Weekly"] == "Bullish").sum()))

        st.subheader("🚀 Top 3 Hail Mary Setups (Live Pattern Scan)")
        hail_marys.sort(key=lambda x: (x[0], -(x[3] if pd.notna(x[3]) else 50)), reverse=True)
        if hail_marys:
            hm_cols = st.columns(min(3, len(hail_marys)))
            for idx, (score, t, price, rsi, d_lbl, w_lbl, sigs) in enumerate(hail_marys[:3]):
                with hm_cols[idx]:
                    rsi_txt = f"{rsi:.1f}" if pd.notna(rsi) else "N/A"
                    pats = "".join(f'<span class="asx-badge badge-info">{html.escape(s)}</span>' for s in sigs)
                    st.markdown(
                        f"""
                        <div class="asx-card">
                            <div style="font-size:1.1rem;font-weight:700;">{t.replace('.AX', '')} <span class="small-muted">({TICKER_NAMES.get(t, '')})</span></div>
                            <div style="margin:6px 0;font-size:0.95rem;"><b>${price:.2f}</b> &nbsp;|&nbsp; RSI: <b>{rsi_txt}</b></div>
                            <div style="margin-bottom:6px;">Daily: {badge_html(d_lbl)} Weekly: {badge_html(w_lbl)}</div>
                            <div>{pats}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
        else:
            st.info("No strong Bollinger squeeze / RSI divergence / Wyckoff accumulation setups triggered today.")

        def style_watchlist(df_sub: pd.DataFrame):
            def _color_pct(val):
                if pd.isna(val):
                    return ""
                return "color: #22c55e; font-weight: 600;" if val > 0 else ("color: #ef4444; font-weight: 600;" if val < 0 else "")

            def _color_sig(val):
                if val == "Bullish":
                    return "color: #22c55e; font-weight: 600;"
                if val == "Bearish":
                    return "color: #ef4444; font-weight: 600;"
                return "color: #eab308; font-weight: 600;"

            def _color_rsi(val):
                if pd.isna(val):
                    return ""
                if val >= 70:
                    return "color: #ef4444;"
                if val <= 30:
                    return "color: #22c55e;"
                return ""

            styler = df_sub.style
            styler = _styler_map(styler, _color_pct, subset=["1M %"])
            styler = _styler_map(styler, _color_rsi, subset=["RSI"])
            styler = _styler_map(styler, _color_sig, subset=["Daily", "Weekly"])
            return styler.format({"Price ($)": "${:.2f}", "1M %": "{:+.1f}%", "RSI": "{:.1f}"}, na_rep="-")

        for grp_name, heading in [
            ("Top 10", "🏆 Top 10 ASX Leaders"),
            ("News 5", "📰 5 News-Cycle Contenders"),
            ("Scanner Pool", "🎯 Extra Scanner Pool"),
            ("Custom", "✨ Custom Tickers"),
        ]:
            sub_df = summary_df[summary_df["Group"] == grp_name].drop(columns=["Group"])
            if not sub_df.empty:
                st.subheader(heading)
                st.dataframe(style_watchlist(sub_df), use_container_width=True, hide_index=True)

# ===========================================================================
# TAB 2: DEEP-DIVE TICKER ANALYSIS
# ===========================================================================
with tab2:
    f1, f2, f3 = st.columns([1.2, 2.0, 1.5])
    group_filter = f1.selectbox("Group Filter", ["All Watchlist", "Top 10", "News 5", "Scanner Pool"])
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
    )
    custom_dd = f3.text_input("Or type any custom .AX ticker", value="", placeholder="e.g. FMG or RIO.AX")
    active_ticker = normalize_asx_ticker(custom_dd) if custom_dd.strip() else selected_dropdown

    st.markdown(
        f"### {active_ticker.replace('.AX', '')} — {TICKER_NAMES.get(active_ticker, active_ticker)} "
        f"<span class='small-muted'>({to_tradingview_symbol(active_ticker)})</span>",
        unsafe_allow_html=True,
    )

    sub_chart, sub_news, sub_hist, sub_pa = st.tabs(
        [
            "🕯️ Chart & Daily/Weekly Signals",
            "🗞️ News & Recent Intel",
            "📅 Historical Trends",
            "🔮 Future PA Scenarios (Speculative)",
        ]
    )

    df_5y = load_data(active_ticker, period="5y")
    if df_5y.empty:
        st.error(f"Could not load market data for `{active_ticker}`. Check the ticker symbol and try again.")
    else:
        df_weekly_5y = resample_weekly(df_5y)
        daily_sig = compute_timeframe_signals(df_5y)
        weekly_sig = compute_timeframe_signals(df_weekly_5y)

        # ---- Sub-Tab 2.1: Chart & Daily/Weekly Signals ----
        with sub_chart:
            ctrl1, ctrl2 = st.columns([2.2, 1.2])
            chart_engine = ctrl1.radio(
                "Chart View",
                ["TradingView Live Chart", "Python Technical Chart (Signals)"],
                horizontal=True,
            )
            candle_freq = ctrl2.radio("Candle Interval", ["Daily", "Weekly"], horizontal=True)

            if chart_engine == "TradingView Live Chart":
                tv_interval = "D" if candle_freq == "Daily" else "W"
                render_tradingview_widget(active_ticker, interval=tv_interval, height=530)
                st.caption(
                    f"Showing TradingView Advanced Chart for **{to_tradingview_symbol(active_ticker)}** "
                    f"(SMA, RSI, MACD & Volume preloaded). If TradingView delays or restricts a small-cap ASX ticker, "
                    f"switch to **Python Technical Chart (Signals)** above for instant Yahoo Finance candlesticks."
                )
            else:
                c_tf, c_bb = st.columns([1.5, 1.5])
                tf_choice = c_tf.selectbox("Chart Timeframe", ["3mo", "6mo", "1y", "3y", "5y"], index=2)
                show_bb = c_bb.checkbox("Show Bollinger Bands", value=True)

                tf_days = {"3mo": 65, "6mo": 130, "1y": 252, "3y": 756, "5y": 1260}[tf_choice]
                plot_src = df_5y.tail(tf_days) if candle_freq == "Daily" else df_weekly_5y.tail(max(13, tf_days // 5))

                fig = make_subplots(
                    rows=2,
                    cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.04,
                    row_heights=[0.75, 0.25],
                )
                fig.add_trace(
                    go.Candlestick(
                        x=plot_src.index,
                        open=plot_src["Open"],
                        high=plot_src["High"],
                        low=plot_src["Low"],
                        close=plot_src["Close"],
                        name=active_ticker,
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
                    height=520,
                    xaxis_rangeslider_visible=False,
                    margin=dict(l=10, r=10, t=25, b=10),
                    legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
                    yaxis_title="Price ($ AUD)",
                    yaxis2_title="Vol",
                )
                st.plotly_chart(fig, use_container_width=True)

            st.markdown("#### Daily vs. Weekly Technical Signal Dashboard")
            d_col, w_col = st.columns(2)
            for col_box, title_tf, sig in [(d_col, "Daily Timeframe", daily_sig), (w_col, "Weekly Timeframe", weekly_sig)]:
                with col_box:
                    sma20_s = f"${sig['sma20']:.2f}" if pd.notna(sig["sma20"]) else "N/A"
                    sma50_s = f"${sig['sma50']:.2f}" if pd.notna(sig["sma50"]) else "N/A"
                    sma200_s = f"${sig['sma200']:.2f}" if pd.notna(sig["sma200"]) else "N/A"
                    rsi_s = f"{sig['rsi']:.1f}" if pd.notna(sig["rsi"]) else "N/A"
                    macd_s = f"{sig['macd']:.3f} / {sig['macd_sig']:.3f}" if pd.notna(sig["macd"]) else "N/A"
                    reasons_html = " · ".join(html.escape(r) for r in sig["reasons"][:5])
                    st.markdown(
                        f"""
                        <div class="asx-card">
                            <div style="display:flex;justify-content:space-between;align-items:center;">
                                <span style="font-size:1.05rem;font-weight:700;">{title_tf}</span>
                                <span>{badge_html(sig['label'])}</span>
                            </div>
                            <div style="margin-top:8px;font-size:0.9rem;">
                                <b>SMAs (20 / 50 / 200):</b> {sma20_s} / {sma50_s} / {sma200_s}<br/>
                                <b>RSI-14:</b> {rsi_s} &nbsp;|&nbsp; <b>MACD / Sig:</b> {macd_s}<br/>
                                <b>Bollinger:</b> {html.escape(sig['bb_pos'])} &nbsp;|&nbsp; <b>OBV Trend:</b> {html.escape(sig['obv_trend'])}
                            </div>
                            <div class="small-muted" style="margin-top:6px;">{reasons_html}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        # ---- Sub-Tab 2.2: News & Recent Intel ----
        with sub_news:
            with st.spinner(f"Fetching recent headlines for {active_ticker}..."):
                news_items = fetch_ticker_news(active_ticker)
            if news_items:
                st.caption("Prioritising Australian & major financial outlets (AFR, ABC, Reuters, Bloomberg, SMH, Market Index, Yahoo Finance, Guardian).")
                for item in news_items:
                    date_str = f" · {item['date']}" if item["date"] else ""
                    st.markdown(
                        f"""
                        <div class="asx-card">
                            <span class="asx-badge badge-src">{html.escape(item['source'])}</span>
                            <span class="small-muted">{html.escape(date_str)}</span>
                            <div style="margin-top:6px;font-size:1.0rem;font-weight:600;">
                                <a href="{html.escape(item['link'])}" target="_blank" rel="noopener noreferrer">{html.escape(item['title'])}</a>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            else:
                short = active_ticker.replace(".AX", "")
                st.info(
                    f"No live headlines returned right now. Browse directly on "
                    f"[Google News AU](https://news.google.com/search?q={short}+ASX&hl=en-AU&gl=AU&ceid=AU:en) or "
                    f"[Market Index](https://www.marketindex.com.au/asx/{short.lower()})."
                )

        # ---- Sub-Tab 2.3: Historical Trends ----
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
            st.markdown("#### Trailing Performance (%)")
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

            st.markdown("#### 52-Week Price Range")
            st.markdown(
                f"""
                <div class="asx-card">
                    <div style="display:flex;justify-content:space-between;font-size:0.9rem;">
                        <span>52W Low: <b>${lo_52:.2f}</b></span>
                        <span>Current: <b>${last_px:.2f}</b> ({pos_52:.0f}% of range)</span>
                        <span>52W High: <b>${hi_52:.2f}</b></span>
                    </div>
                    <div class="range-bar-bg">
                        <div class="range-bar-fill" style="width:100%;"></div>
                        <div class="range-marker" style="left:{pos_52:.1f}%;"></div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            r1, r2, r3 = st.columns(3)
            r1.metric("Annualised Volatility (1Y)", f"{ann_vol:.1f}%" if pd.notna(ann_vol) else "N/A")
            r2.metric("Max Drawdown (1Y)", f"{max_dd_1y:.1f}%")
            r3.metric(
                "Volume vs 20D Avg",
                f"{cur_vol:,.0f}",
                f"{vol_ratio:.2f}x avg" if pd.notna(vol_ratio) else None,
            )

            try:
                monthly = df_5y["Close"].resample("ME").last().pct_change().dropna().tail(18) * 100.0
            except ValueError:
                monthly = df_5y["Close"].resample("M").last().pct_change().dropna().tail(18) * 100.0

            if not monthly.empty:
                st.markdown("#### Monthly Returns (Last 18 Months)")
                m_colors = ["#22c55e" if v >= 0 else "#ef4444" for v in monthly.values]
                m_fig = go.Figure(
                    go.Bar(
                        x=[d.strftime("%b %Y") for d in monthly.index],
                        y=monthly.values,
                        marker_color=m_colors,
                        text=[f"{v:+.1f}%" for v in monthly.values],
                        textposition="outside",
                    )
                )
                m_fig.update_layout(height=320, margin=dict(l=10, r=10, t=20, b=10), yaxis_title="Return (%)")
                st.plotly_chart(m_fig, use_container_width=True)

        # ---- Sub-Tab 2.4: Future PA Scenarios (Speculative) ----
        with sub_pa:
            st.warning(
                "**Speculative Technical Scenarios Only:** Projected Bull / Base / Bear zones are derived mechanically "
                "from historical volatility (ATR-14 & daily return standard deviation), recent 60-day swing pivots, and "
                "trend slope. They are **not** price forecasts, guarantees, or financial advice."
            )
            horizon = st.slider("Projection Horizon (trading days)", 30, 90, 60, step=15)
            scen = build_pa_scenarios(df_5y, horizon_days=horizon)
            if not scen:
                st.info("Not enough historical bars to build scenario cones for this ticker.")
            else:
                lp = scen["last_price"]
                bull_end = float(scen["bull"][-1])
                base_end = float(scen["base"][-1])
                bear_end = float(scen["bear"][-1])

                sc1, sc2, sc3 = st.columns(3)
                with sc1:
                    st.markdown(
                        f"""
                        <div class="asx-card">
                            {badge_html("Bull Scenario")}
                            <div style="font-size:1.35rem;font-weight:700;margin-top:6px;">${bull_end:.2f}
                                <span style="font-size:0.9rem;color:#22c55e;">({(bull_end/lp - 1)*100:+.1f}%)</span>
                            </div>
                            <div class="small-muted" style="margin-top:4px;">Upside volatility expansion above recent resistance (${scen['swing_high']:.2f}).</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with sc2:
                    st.markdown(
                        f"""
                        <div class="asx-card">
                            {badge_html("Base Scenario")}
                            <div style="font-size:1.35rem;font-weight:700;margin-top:6px;">${base_end:.2f}
                                <span style="font-size:0.9rem;color:#eab308;">({(base_end/lp - 1)*100:+.1f}%)</span>
                            </div>
                            <div class="small-muted" style="margin-top:4px;">Continuation along capped 20D/60D trend slope (Daily Vol: {scen['daily_vol_pct']:.2f}%).</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with sc3:
                    st.markdown(
                        f"""
                        <div class="asx-card">
                            {badge_html("Bear Scenario")}
                            <div style="font-size:1.35rem;font-weight:700;margin-top:6px;">${bear_end:.2f}
                                <span style="font-size:0.9rem;color:#ef4444;">({(bear_end/lp - 1)*100:+.1f}%)</span>
                            </div>
                            <div class="small-muted" style="margin-top:4px;">Downside volatility drawdown toward/below swing support (${scen['swing_low']:.2f}).</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                hist_tail = df_5y.tail(90)
                pa_fig = go.Figure()
                pa_fig.add_trace(
                    go.Scatter(x=hist_tail.index, y=hist_tail["Close"], name="Historical Close", line=dict(width=2, color="#3b82f6"))
                )
                pa_fig.add_trace(
                    go.Scatter(x=scen["dates"], y=scen["bull"], name="Bull Zone", line=dict(width=2, dash="dash", color="#22c55e"))
                )
                pa_fig.add_trace(
                    go.Scatter(x=scen["dates"], y=scen["base"], name="Base Path", line=dict(width=2, dash="dot", color="#eab308"))
                )
                pa_fig.add_trace(
                    go.Scatter(
                        x=scen["dates"],
                        y=scen["bear"],
                        name="Bear Zone",
                        line=dict(width=2, dash="dash", color="#ef4444"),
                        fill="tonexty",
                        fillcolor="rgba(239,68,68,0.06)",
                    )
                )
                pa_fig.add_hline(y=scen["swing_high"], line_dash="dot", line_color="rgba(34,197,94,0.5)", annotation_text="60D High")
                pa_fig.add_hline(y=scen["swing_low"], line_dash="dot", line_color="rgba(239,68,68,0.5)", annotation_text="60D Low")
                pa_fig.update_layout(
                    height=400,
                    margin=dict(l=10, r=10, t=25, b=10),
                    yaxis_title="Price ($ AUD)",
                    legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
                )
                st.plotly_chart(pa_fig, use_container_width=True)

# ===========================================================================
# TAB 3: REDDIT & /biz/ CONTENDERS
# ===========================================================================
with tab3:
    st.warning(
        "**High-Risk Speculation Disclaimer:** Social media and anonymous forum chatter is unverified, noisy, and "
        "frequently wrong or promotional. Use strictly for awareness—never as financial advice."
    )

    if st.button("🔄 Refresh Social Feeds"):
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
        st.subheader("🔥 Most Mentioned Tickers Across Live Feeds")
        top_mentions = ticker_counts.most_common(12)
        chips_html = "".join(
            f'<span class="asx-badge badge-info">${html.escape(tk)} ({cnt})</span>' for tk, cnt in top_mentions
        )
        st.markdown(f'<div class="asx-card">{chips_html}</div>', unsafe_allow_html=True)

    if feed_warnings:
        st.caption("Some public feeds rate-limit cloud IPs—use the direct links below to browse them anytime:")
        fb_cols = st.columns(len(feed_warnings))
        for idx, (name, url, msg) in enumerate(feed_warnings):
            with fb_cols[idx]:
                st.markdown(
                    f"""
                    <div class="asx-card">
                        <span class="asx-badge badge-src">{html.escape(name)}</span>
                        <div class="small-muted" style="margin:6px 0;">{html.escape(msg)}</div>
                        <a href="{html.escape(url)}" target="_blank" rel="noopener noreferrer">Open {html.escape(name)} ↗</a>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    if all_posts:
        src_filter = st.multiselect(
            "Filter Sources",
            ["r/ASX_Bets", "r/AusFinance", "r/investing", "/biz/"],
            default=["r/ASX_Bets", "r/AusFinance", "r/investing", "/biz/"],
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
            st.markdown(
                f"""
                <div class="asx-card">
                    <span class="asx-badge badge-src">{html.escape(p['source'])}</span>
                    {tk_badges}
                    <span class="small-muted" style="float:right;">{html.escape(meta_str)}</span>
                    <div style="margin-top:6px;font-size:0.98rem;font-weight:600;">
                        <a href="{html.escape(p['url'])}" target="_blank" rel="noopener noreferrer">{html.escape(p['title'])}</a>
                    </div>
                    {snippet_html}
                </div>
                """,
                unsafe_allow_html=True,
            )
    elif not feed_warnings:
        st.info("No finance threads found in the current snapshot. Try refreshing in a moment.")

# ===========================================================================
# TAB 4: $1,000 BACKTESTER
# ===========================================================================
with tab4:
    st.subheader("Test a $1,000 SMA Crossover Strategy vs. Buy & Hold VAS.AX")
    b1, b2, b3 = st.columns([2, 1.5, 1])
    bt_select = b1.selectbox("Select ASX Stock", ALL_TICKERS, index=0, key="bt_ticker")
    bt_custom = b2.text_input("Or custom .AX ticker", value="", placeholder="e.g. FMG", key="bt_custom")
    period = b3.selectbox("Timeframe", ["1y", "3y", "5y"], index=1, key="bt_period")
    bt_ticker = normalize_asx_ticker(bt_custom) if bt_custom.strip() else bt_select

    c1, c2, c3, c4 = st.columns(4)
    sma_fast = c1.slider("Fast MA (days)", 5, 50, 20)
    sma_slow = c2.slider("Slow MA (days)", 20, 200, 50)
    stop_pct = c3.slider("Stop-Loss %", 1, 15, 5) / 100.0
    brokerage = c4.slider("Brokerage / trade ($ AUD)", 0.0, 10.0, 3.0, 0.5)

    if sma_fast >= sma_slow:
        st.warning("Fast MA should be smaller than Slow MA for a standard crossover strategy.")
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
                    height=380,
                    margin=dict(l=10, r=10, t=25, b=10),
                    yaxis_title="Portfolio Value ($ AUD)",
                    legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
                )
                st.plotly_chart(bt_fig, use_container_width=True)
