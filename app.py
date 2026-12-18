import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go

st.set_page_config(page_title="ASX Strategy & Scanner", page_icon="📈", layout="centered")

TOP_10 = ["WDS.AX", "YAL.AX", "STO.AX", "CSL.AX", "BHP.AX", "CBA.AX", "WBC.AX", "NAB.AX", "MQG.AX", "APA.AX"]
NEWS_5 = ["WOW.AX", "NXT.AX", "WTC.AX", "DRO.AX", "DTL.AX"]
EXTRA_SCAN = ["4DX.AX", "TLX.AX", "MIN.AX", "PLS.AX"]
ALL_TICKERS = list(dict.fromkeys(TOP_10 + NEWS_5 + EXTRA_SCAN))

@st.cache_data(ttl=1800)
def load_data(ticker, period="1y"):
    df = yf.download(ticker, period=period, auto_adjust=True, multi_level_index=False, progress=False)
    if df.empty:
        return df
    delta = df["Close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    df["BB_Mid"] = df["Close"].rolling(20).mean()
    df["BB_Std"] = df["Close"].rolling(20).std()
    df["BB_Upper"] = df["BB_Mid"] + (2 * df["BB_Std"])
    df["BB_Lower"] = df["BB_Mid"] - (2 * df["BB_Std"])
    df["BB_Width"] = (df["BB_Upper"] - df["BB_Lower"]) / df["BB_Mid"]

    df["OBV"] = (np.sign(df["Close"].diff()).fillna(0) * df["Volume"]).cumsum()
    return df

def score_hail_mary(df):
    if len(df) < 60:
        return 0, []
    signals = []
    recent = df.tail(20)
    prev = df.iloc[-40:-20]

    bb_squeeze = recent["BB_Width"].iloc[-1] <= df["BB_Width"].tail(120).quantile(0.20)
    bb_bounce = recent["Close"].iloc[-1] <= recent["BB_Lower"].iloc[-1] * 1.02
    if bb_squeeze:
        signals.append("BB Squeeze")
    elif bb_bounce:
        signals.append("Lower BB Tag")

    if recent["Low"].min() < prev["Low"].min() and recent["RSI"].min() > prev["RSI"].min():
        signals.append("RSI Bullish Div")

    price_range_pct = (recent["High"].max() - recent["Low"].min()) / recent["Close"].mean()
    obv_rising = recent["OBV"].iloc[-1] > recent["OBV"].iloc[0]
    if price_range_pct < 0.12 and obv_rising:
        signals.append("Wyckoff Accum")

    return len(signals), signals

st.title("📈 ASX Watchlist & Backtester")
tab1, tab2 = st.tabs(["🔍 Watchlist & Hail Marys", "🧪 $1,000 Backtester"])

with tab1:
    st.caption("Educational scanner using delayed Yahoo Finance data. Not financial advice.")
    if st.button("🔄 Refresh Market Scan"):
        st.cache_data.clear()

    rows = []
    hail_marys = []

    with st.spinner("Scanning ASX watchlist..."):
        for t in ALL_TICKERS:
            df = load_data(t, period="1y")
            if df.empty or len(df) < 25:
                continue
            last_close = df["Close"].iloc[-1]
            chg_1m = ((last_close / df["Close"].iloc[-21]) - 1) * 100
            rsi_now = df["RSI"].iloc[-1]
            score, sigs = score_hail_mary(df)

            cat = "Top 10" if t in TOP_10 else ("News 5" if t in NEWS_5 else "Scanner Pool")
            rows.append({
                "Ticker": t.replace(".AX", ""),
                "Group": cat,
                "Price ($)": round(last_close, 2),
                "1M %": round(chg_1m, 1),
                "RSI": round(rsi_now, 1),
                "Patterns": ", ".join(sigs) if sigs else "-"
            })
            if score > 0:
                hail_marys.append((score, t, last_close, rsi_now, sigs))

    summary_df = pd.DataFrame(rows)

    st.subheader("🚀 Top 3 Hail Mary Setups (Live Pattern Scan)")
    hail_marys.sort(key=lambda x: (x[0], -x[3]), reverse=True)
    if hail_marys:
        for score, t, price, rsi, sigs in hail_marys[:3]:
            st.info(f"**{t.replace('.AX', '')}** — ${price:.2f} | RSI: {rsi:.1f} | **Signals:** {', '.join(sigs)}")
    else:
        st.write("No strong divergence/accumulation setups triggered today.")

    st.subheader("🏆 Top 10 ASX Leaders")
    st.dataframe(summary_df[summary_df["Group"] == "Top 10"].drop(columns=["Group"]), use_container_width=True, hide_index=True)

    st.subheader("📰 5 News-Cycle Contenders")
    st.dataframe(summary_df[summary_df["Group"] == "News 5"].drop(columns=["Group"]), use_container_width=True, hide_index=True)

with tab2:
    st.subheader("Test a $1,000 Strategy vs. Buy & Hold VAS.AX")
    col1, col2 = st.columns(2)
    ticker = col1.selectbox("Select ASX Stock", ALL_TICKERS, index=0)
    period = col2.selectbox("Timeframe", ["1y", "3y", "5y"], index=1)

    c1, c2, c3 = st.columns(3)
    sma_fast = c1.slider("Fast MA (days)", 5, 50, 20)
    sma_slow = c2.slider("Slow MA (days)", 20, 200, 50)
    stop_pct = c3.slider("Stop-Loss %", 1, 15, 5) / 100.0
    brokerage = st.slider("Brokerage per trade ($ AUD)", 0.0, 10.0, 3.0, 0.5)

    stock = load_data(ticker, period=period)
    bench = load_data("VAS.AX", period=period)

    if not stock.empty and not bench.empty:
        stock["SMA_F"] = stock["Close"].rolling(sma_fast).mean()
        stock["SMA_S"] = stock["Close"].rolling(sma_slow).mean()
        stock = stock.dropna()
        common = stock.index.intersection(bench.index)
        stock, bench = stock.loc[common].copy(), bench.loc[common].copy()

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

        m1, m2, m3 = st.columns(3)
        m1.metric("Bot Final ($)", f"${stock['Bot'].iloc[-1]:.2f}", f"{(stock['Bot'].iloc[-1]/10 - 100):.1f}%")
        m2.metric("Hold VAS ($)", f"${bench['VAS'].iloc[-1]:.2f}", f"{(bench['VAS'].iloc[-1]/10 - 100):.1f}%")
        m3.metric("Trades / Fees", f"{trades}", f"-${fees:.0f} fees", delta_color="inverse")

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=stock.index, y=stock["Bot"], name=f"Bot ({ticker})", line=dict(width=2)))
        fig.add_trace(go.Scatter(x=bench.index, y=bench["VAS"], name="Buy & Hold VAS.AX", line=dict(dash="dash")))
        fig.update_layout(height=350, margin=dict(l=10, r=10, t=30, b=10), yaxis_title="Value ($ AUD)")
        st.plotly_chart(fig, use_container_width=True)
