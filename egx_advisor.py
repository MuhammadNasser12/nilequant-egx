import base64
import html
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf
from plotly.subplots import make_subplots

# ---------------------------------------------------------------------------
# 1. Page Configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="NILEQUANT",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CAIRO_TZ = ZoneInfo("Africa/Cairo")
TV_SCAN_URL = "https://scanner.tradingview.com/egypt/scan"
TV_COLUMNS = [
    "name", "description", "sector", "type",
    "close", "change", "open", "high", "low", "volume",
    "Value.Traded", "RSI", "MACD.macd", "MACD.signal",
    "SMA20", "SMA50", "ATR", "Recommend.All",
]

WATCHLIST_FILE = "watchlist.json"

FALLBACK_EGX_STOCKS = {
    "COMI.CA": ("Commercial International Bank (CIB)", "Finance"),
    "HRHO.CA": ("EFG Holding", "Finance"),
    "TMGH.CA": ("Talaat Moustafa Group Holding", "Finance"),
    "FWRY.CA": ("Fawry for Banking Technology", "Technology Services"),
    "ETEL.CA": ("Telecom Egypt", "Communications"),
    "EFIH.CA": ("e-finance for Digital Investments", "Technology Services"),
    "RAYA.CA": ("Raya Holding", "Commercial Services"),
    "SWDY.CA": ("Elsewedy Electric", "Producer Manufacturing"),
    "ABUK.CA": ("Abu Qir Fertilizers", "Process Industries"),
    "MFPC.CA": ("MOPCO Fertilizers", "Process Industries"),
    "SKPC.CA": ("Sidi Kerir Petrochemicals", "Process Industries"),
    "AMOC.CA": ("AMOC", "Energy Minerals"),
    "PHDC.CA": ("Palm Hills Developments", "Finance"),
    "EMFD.CA": ("Emaar Misr", "Finance"),
    "HELI.CA": ("Heliopolis Housing", "Finance"),
    "MASR.CA": ("Madinet Masr", "Finance"),
    "ADIB.CA": ("Abu Dhabi Islamic Bank Egypt", "Finance"),
    "CIEB.CA": ("Credit Agricole Egypt", "Finance"),
    "EFID.CA": ("Edita Food Industries", "Consumer Non-Durables"),
    "JUFO.CA": ("Juhayna Food Industries", "Consumer Non-Durables"),
    "ORWE.CA": ("Oriental Weavers", "Consumer Durables"),
    "ISPH.CA": ("Ibnsina Pharma", "Distribution Services"),
    "PHAR.CA": ("EIPICO", "Health Technology"),
}


def get_cloud_secret(key: str, default: str = "") -> str:
    val = os.environ.get(key)
    if val:
        return val
    try:
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


GITHUB_TOKEN = get_cloud_secret("GITHUB_TOKEN")
GITHUB_REPO = get_cloud_secret("GITHUB_REPO", "MuhammadNasser12/nilequant-egx")

# ---------------------------------------------------------------------------
# 2. Modern Obsidian Fintech CSS (Linear / Vercel / TradingView Inspired)
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {
    --bg: #09090B;
    --surface: #111114;
    --surface-hover: #18181B;
    --border: rgba(255, 255, 255, 0.08);
    --border-strong: rgba(255, 255, 255, 0.14);
    --text: #FAFAFA;
    --muted: #A1A1AA;
    --dim: #71717A;
    --green: #10B981;
    --red: #F43F5E;
    --amber: #F59E0B;
    --blue: #3B82F6;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background-color: var(--bg);
    color: var(--text);
}

.stApp {
    background:
        radial-gradient(900px 420px at 85% -12%, rgba(59, 130, 246, 0.09), transparent 60%),
        radial-gradient(700px 380px at 10% -10%, rgba(16, 185, 129, 0.06), transparent 55%),
        var(--bg);
}

/* Strip clutter & default Streamlit chrome */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="collapsedControl"], section[data-testid="stSidebar"] {
    display: none !important;
}
header[data-testid="stHeader"] {
    background: transparent !important;
    height: 0px !important;
}
.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1260px !important;
}

/* Minimal top navigation bar */
.topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding-bottom: 14px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 18px;
}
.brand {
    display: flex;
    align-items: baseline;
    gap: 10px;
}
.brand-name {
    font-size: 1.15rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: #FAFAFA;
}
.brand-dot {
    color: var(--blue);
}
.brand-sub {
    font-size: 0.72rem;
    color: var(--dim);
    letter-spacing: 0.06em;
    text-transform: uppercase;
}
.status-chip {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.71rem;
    color: var(--muted);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 999px;
    padding: 5px 11px;
    white-space: nowrap;
}
.dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
}
.dot-live {
    background: var(--green);
    box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.18);
}
.dot-closed {
    background: #71717A;
}

/* Modern Segmented Pill Tabs */
div[data-baseweb="tab-list"] {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 4px;
    gap: 4px;
    width: fit-content;
    margin-bottom: 16px;
}
button[data-baseweb="tab"] {
    background: transparent !important;
    border: none !important;
    border-radius: 7px !important;
    padding: 7px 18px !important;
    height: auto !important;
    color: var(--muted) !important;
    font-size: 0.84rem !important;
    font-weight: 500 !important;
    transition: all 0.15s ease;
}
button[data-baseweb="tab"]:hover {
    color: var(--text) !important;
    background: rgba(255, 255, 255, 0.04) !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    background: #27272A !important;
    color: #FAFAFA !important;
    font-weight: 600 !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.4);
}
div[data-baseweb="tab-highlight"],
div[data-baseweb="tab-border"] {
    display: none !important;
}

/* KPI Strip Cards */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 16px;
}
.kpi-grid-5 {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 16px;
}
@media (max-width: 900px) {
    .kpi-grid, .kpi-grid-5 {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
.kpi-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 16px;
    transition: border-color 0.15s ease;
}
.kpi-card:hover {
    border-color: var(--border-strong);
}
.kpi-label {
    font-size: 0.7rem;
    font-weight: 500;
    color: var(--dim);
    text-transform: uppercase;
    letter-spacing: 0.07em;
    margin-bottom: 6px;
}
.kpi-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.32rem;
    font-weight: 600;
    color: #FAFAFA;
    font-variant-numeric: tabular-nums;
    line-height: 1.2;
}
.kpi-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.73rem;
    margin-top: 5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
}
.pos { color: var(--green) !important; }
.neg { color: var(--red) !important; }
.amb { color: var(--amber) !important; }
.blu { color: #60A5FA !important; }

/* Watchlist Bento Cards */
.wl-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 10px;
    display: grid;
    grid-template-columns: 2.2fr 1.15fr 1.05fr 1.75fr;
    gap: 16px;
    align-items: center;
    transition: border-color 0.15s ease, background 0.15s ease;
}
.wl-card:hover {
    border-color: var(--border-strong);
    background: #141418;
}
@media (max-width: 860px) {
    .wl-card {
        grid-template-columns: 1fr 1fr;
    }
}
.wl-ticker {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.96rem;
    font-weight: 700;
    color: #FAFAFA;
    display: flex;
    align-items: center;
    gap: 8px;
}
.wl-company {
    font-size: 0.78rem;
    color: var(--dim);
    margin-top: 3px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.wl-price {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.06rem;
    font-weight: 600;
    color: #FAFAFA;
    font-variant-numeric: tabular-nums;
}
.wl-meta {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.73rem;
    color: var(--muted);
    margin-top: 3px;
    font-variant-numeric: tabular-nums;
}

/* Badges & Pills */
.badge {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.64rem;
    font-weight: 600;
    letter-spacing: 0.05em;
    padding: 2px 8px;
    border-radius: 999px;
    text-transform: uppercase;
}
.b-buy {
    background: rgba(16, 185, 129, 0.13);
    color: #34D399;
    border: 1px solid rgba(16, 185, 129, 0.28);
}
.b-sell {
    background: rgba(244, 63, 94, 0.13);
    color: #FB7185;
    border: 1px solid rgba(244, 63, 94, 0.28);
}
.b-warn {
    background: rgba(245, 158, 11, 0.13);
    color: #FBBF24;
    border: 1px solid rgba(245, 158, 11, 0.28);
}
.b-neut {
    background: rgba(161, 161, 170, 0.1);
    color: #A1A1AA;
    border: 1px solid rgba(161, 161, 170, 0.2);
}

/* Progress Track */
.prog-label {
    display: flex;
    justify-content: space-between;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    color: var(--muted);
    margin-bottom: 6px;
}
.prog-track {
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.07);
    overflow: hidden;
}
.prog-fill {
    height: 100%;
    border-radius: 999px;
}

/* Signal attribution chips */
.chip-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: 10px 0 14px 0;
}
.factor-chip {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 7px 11px;
    font-size: 0.78rem;
    color: #D4D4D8;
    display: inline-flex;
    align-items: center;
    gap: 8px;
}

/* Gold Verdict Strip */
.verdict-strip {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 12px 16px;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
}
.verdict-text {
    font-size: 0.84rem;
    color: #D4D4D8;
}

/* Subtle inputs & buttons */
.stButton > button, .stPopover > button, .stDownloadButton > button {
    border-radius: 8px !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    border: 1px solid var(--border) !important;
    background: var(--surface) !important;
    color: var(--text) !important;
    transition: all 0.15s ease;
}
.stButton > button:hover, .stPopover > button:hover, .stDownloadButton > button:hover {
    border-color: var(--border-strong) !important;
    background: var(--surface-hover) !important;
}
.stButton > button[kind="primary"] {
    background: #FAFAFA !important;
    color: #09090B !important;
    border: none !important;
    font-weight: 600 !important;
}
.stButton > button[kind="primary"]:hover {
    background: #E4E4E7 !important;
}
input, textarea {
    background-color: var(--surface) !important;
    border-color: var(--border) !important;
    border-radius: 8px !important;
    color: var(--text) !important;
    font-size: 0.84rem !important;
}
div[data-baseweb="select"] > div {
    background-color: var(--surface) !important;
    border-color: var(--border) !important;
    border-radius: 8px !important;
    font-size: 0.84rem !important;
}
[data-testid="stDataFrame"] {
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow: hidden;
}
.empty-state {
    background: var(--surface);
    border: 1px dashed var(--border-strong);
    border-radius: 12px;
    padding: 36px 20px;
    text-align: center;
    color: var(--muted);
    font-size: 0.88rem;
}
.section-note {
    font-size: 0.76rem;
    color: var(--dim);
    margin: 2px 0 10px 0;
}
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# 3. Persistence & GitHub Sync
# ---------------------------------------------------------------------------
def normalize_watchlist(raw) -> list:
    items = []
    if not isinstance(raw, list):
        return items
    for entry in raw:
        if isinstance(entry, str):
            t = entry.strip().upper()
            if t and not t.endswith(".CA"):
                t += ".CA"
            if t:
                items.append({
                    "ticker": t,
                    "entry_price": 0.0,
                    "target_price": 0.0,
                    "stop_loss": 0.0,
                    "buffer_pct": 2.0,
                    "alert_enabled": True,
                })
        elif isinstance(entry, dict) and entry.get("ticker"):
            t = str(entry["ticker"]).strip().upper()
            if not t.endswith(".CA"):
                t += ".CA"
            items.append({
                "ticker": t,
                "entry_price": float(entry.get("entry_price") or 0.0),
                "target_price": float(entry.get("target_price") or 0.0),
                "stop_loss": float(entry.get("stop_loss") or 0.0),
                "buffer_pct": float(entry.get("buffer_pct") if entry.get("buffer_pct") is not None else 2.0),
                "alert_enabled": bool(entry.get("alert_enabled", True)),
            })
    return items


def load_watchlist() -> list:
    if os.path.exists(WATCHLIST_FILE):
        try:
            with open(WATCHLIST_FILE, "r", encoding="utf-8") as f:
                return normalize_watchlist(json.load(f))
        except Exception:
            pass
    return normalize_watchlist(["COMI.CA", "FWRY.CA", "TMGH.CA"])


def save_watchlist_local(items: list):
    with open(WATCHLIST_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)


def sync_watchlist_to_github(items: list):
    if not GITHUB_TOKEN:
        return False, "GITHUB_TOKEN is not configured in Streamlit Secrets. Download watchlist.json instead."
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{WATCHLIST_FILE}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "nilequant-terminal",
    }
    try:
        sha = None
        get_resp = requests.get(url, headers=headers, timeout=8)
        if get_resp.status_code == 200:
            sha = get_resp.json().get("sha")
        encoded = base64.b64encode(json.dumps(items, indent=2).encode("utf-8")).decode("utf-8")
        body = {
            "message": "Update watchlist targets from NILEQUANT",
            "content": encoded,
            "branch": "main",
        }
        if sha:
            body["sha"] = sha
        put_resp = requests.put(url, headers=headers, json=body, timeout=10)
        if put_resp.status_code in (200, 201):
            return True, "Synced to GitHub. Cloud radar will pick up these targets automatically."
        return False, f"GitHub API error ({put_resp.status_code})."
    except Exception as exc:
        return False, f"Sync failed: {exc}"


# ---------------------------------------------------------------------------
# 4. Data Engine (TradingView Egypt Live + Yahoo History / Gold / FX)
# ---------------------------------------------------------------------------
def is_egx_market_open(now_cairo: datetime) -> bool:
    if now_cairo.weekday() not in (6, 0, 1, 2, 3):
        return False
    return (
        now_cairo.replace(hour=10, minute=0, second=0, microsecond=0)
        <= now_cairo
        <= now_cairo.replace(hour=14, minute=35, second=0, microsecond=0)
    )


def score_tv_row(close: float, rsi, sma20, sma50, macd, macd_sig):
    score = 0
    if rsi is not None:
        if rsi < 30:
            score += 2
        elif rsi < 45:
            score += 1
        elif rsi > 70:
            score -= 2

    if sma20 is not None and sma50 is not None:
        if close > sma20 and sma20 > sma50:
            score += 2
        elif close > sma20:
            score += 1
        elif close < sma20 and sma20 < sma50:
            score -= 2
    elif sma20 is not None and close > sma20:
        score += 1

    if macd is not None and macd_sig is not None:
        score += 1 if macd > macd_sig else -1

    if score >= 3:
        return "STRONG BUY", score
    if score >= 1:
        return "ACCUMULATE", score
    if score == 0:
        return "HOLD", score
    if score >= -2:
        return "REDUCE", score
    return "STRONG SELL", score


@st.cache_data(ttl=45)
def fetch_all_egx_quotes() -> tuple[dict, bool]:
    payload = {
        "options": {"lang": "en"},
        "markets": ["egypt"],
        "symbols": {"query": {"types": []}, "tickers": []},
        "columns": TV_COLUMNS,
        "sort": {"sortBy": "Value.Traded", "sortOrder": "desc"},
        "range": [0, 350],
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    }
    try:
        resp = requests.post(TV_SCAN_URL, json=payload, headers=headers, timeout=8)
        resp.raise_for_status()
        result = resp.json()
        quotes = {}
        for row in result.get("data", []):
            d = row.get("d", [])
            if len(d) < len(TV_COLUMNS) or not d[0] or d[4] is None:
                continue
            item_type = str(d[3] or "stock").lower()
            if item_type in ("fund", "etf"):
                continue
            name = str(d[0]).upper()
            ticker = f"{name}.CA"
            close = float(d[4])
            rsi = float(d[11]) if d[11] is not None else None
            macd = float(d[12]) if d[12] is not None else None
            macd_sig = float(d[13]) if d[13] is not None else None
            sma20 = float(d[14]) if d[14] is not None else None
            sma50 = float(d[15]) if d[15] is not None else None
            atr = float(d[16]) if d[16] is not None else close * 0.03
            signal, score = score_tv_row(close, rsi, sma20, sma50, macd, macd_sig)

            quotes[ticker] = {
                "ticker": ticker,
                "code": name,
                "company": str(d[1] or name),
                "sector": str(d[2] or "Other"),
                "close": close,
                "change": float(d[5]) if d[5] is not None else 0.0,
                "open": float(d[6]) if d[6] is not None else close,
                "high": float(d[7]) if d[7] is not None else close,
                "low": float(d[8]) if d[8] is not None else close,
                "volume": float(d[9]) if d[9] is not None else 0.0,
                "value_traded": float(d[10]) if d[10] is not None else 0.0,
                "rsi": round(rsi, 1) if rsi is not None else np.nan,
                "atr": float(atr),
                "signal": signal,
                "score": score,
                "stop_loss": round(close - 1.5 * atr, 2),
                "target_price": round(close + 3.0 * atr, 2),
            }
        if quotes:
            return quotes, True
    except Exception:
        pass
    return {}, False


@st.cache_data(ttl=60)
def fetch_history_with_live(ticker: str, period: str = "6mo", tv_quote: dict = None):
    try:
        df = yf.download(ticker, period=period, interval="1d", progress=False)
        if df is None or df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.dropna().copy()
        df.index = pd.to_datetime(df.index).tz_localize(None)

        today_date = datetime.now(CAIRO_TZ).date()
        live_close = live_open = live_high = live_low = None

        if tv_quote:
            live_close = tv_quote["close"]
            live_open = tv_quote["open"]
            live_high = tv_quote["high"]
            live_low = tv_quote["low"]
        else:
            try:
                intraday = yf.download(ticker, period="2d", interval="15m", progress=False)
                if intraday is not None and not intraday.empty:
                    if isinstance(intraday.columns, pd.MultiIndex):
                        intraday.columns = intraday.columns.get_level_values(0)
                    intraday = intraday.dropna()
                    if not intraday.empty:
                        if intraday.index.tz is None:
                            intraday.index = intraday.index.tz_localize("UTC").tz_convert(CAIRO_TZ)
                        else:
                            intraday.index = intraday.index.tz_convert(CAIRO_TZ)
                        today_bars = intraday[intraday.index.date == today_date]
                        if not today_bars.empty:
                            live_open = float(today_bars["Open"].iloc[0])
                            live_high = float(today_bars["High"].max())
                            live_low = float(today_bars["Low"].min())
                            live_close = float(today_bars["Close"].iloc[-1])
            except Exception:
                pass

        if live_close is not None:
            if df.index[-1].date() == today_date:
                df.iloc[-1, df.columns.get_loc("Close")] = live_close
                df.iloc[-1, df.columns.get_loc("High")] = max(float(df["High"].iloc[-1]), live_high)
                df.iloc[-1, df.columns.get_loc("Low")] = min(float(df["Low"].iloc[-1]), live_low)
            elif df.index[-1].date() < today_date:
                row = pd.DataFrame(
                    {"Open": [live_open], "High": [live_high], "Low": [live_low], "Close": [live_close], "Volume": [0.0]},
                    index=[pd.Timestamp(today_date)],
                )
                df = pd.concat([df, row])
        return df
    except Exception:
        return None


def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy()
    data["SMA20"] = data["Close"].rolling(window=20).mean()
    data["SMA50"] = data["Close"].rolling(window=50).mean()
    std20 = data["Close"].rolling(window=20).std()
    data["BB_Upper"] = data["SMA20"] + (2 * std20)
    data["BB_Lower"] = data["SMA20"] - (2 * std20)

    delta = data["Close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss.replace(0, np.nan)
    data["RSI"] = 100 - (100 / (1 + rs))

    ema12 = data["Close"].ewm(span=12, adjust=False).mean()
    ema26 = data["Close"].ewm(span=26, adjust=False).mean()
    data["MACD"] = ema12 - ema26
    data["Signal_Line"] = data["MACD"].ewm(span=9, adjust=False).mean()

    high_low = data["High"] - data["Low"]
    high_close = np.abs(data["High"] - data["Close"].shift())
    low_close = np.abs(data["Low"] - data["Close"].shift())
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    data["ATR"] = tr.rolling(window=14).mean()
    return data


def generate_detailed_signal(df: pd.DataFrame):
    if df is None or len(df) < 50:
        return "N/A", 0, [], 0.0, 0.0
    latest = df.iloc[-1]
    prev = df.iloc[-2]
    score = 0
    reasons = []

    rsi = float(latest["RSI"]) if pd.notna(latest["RSI"]) else 50.0
    prev_rsi = float(prev["RSI"]) if pd.notna(prev["RSI"]) else rsi
    close = float(latest["Close"])
    sma20 = float(latest["SMA20"]) if pd.notna(latest["SMA20"]) else close
    sma50 = float(latest["SMA50"]) if pd.notna(latest["SMA50"]) else close
    macd = float(latest["MACD"]) if pd.notna(latest["MACD"]) else 0.0
    sig = float(latest["Signal_Line"]) if pd.notna(latest["Signal_Line"]) else 0.0
    prev_macd = float(prev["MACD"]) if pd.notna(prev["MACD"]) else 0.0
    prev_sig = float(prev["Signal_Line"]) if pd.notna(prev["Signal_Line"]) else 0.0
    atr = float(latest["ATR"]) if pd.notna(latest["ATR"]) else close * 0.03

    if rsi < 30:
        score += 2
        reasons.append(("BULLISH", f"RSI oversold ({rsi:.1f})"))
    elif rsi < 45 and rsi > prev_rsi:
        score += 1
        reasons.append(("BULLISH", f"RSI recovering ({rsi:.1f})"))
    elif rsi > 70:
        score -= 2
        reasons.append(("BEARISH", f"RSI overbought ({rsi:.1f})"))
    else:
        reasons.append(("NEUTRAL", f"RSI neutral ({rsi:.1f})"))

    if close > sma20 and sma20 > sma50:
        score += 2
        reasons.append(("BULLISH", "Price > SMA20 > SMA50"))
    elif close > sma20:
        score += 1
        reasons.append(("BULLISH", "Price above SMA20"))
    elif close < sma20 and sma20 < sma50:
        score -= 2
        reasons.append(("BEARISH", "Price < SMA20 < SMA50"))

    if macd > sig and prev_macd <= prev_sig:
        score += 2
        reasons.append(("BULLISH", "MACD bullish crossover"))
    elif macd > sig:
        score += 1
        reasons.append(("BULLISH", "MACD above signal"))
    elif macd < sig and prev_macd >= prev_sig:
        score -= 2
        reasons.append(("BEARISH", "MACD bearish crossover"))
    else:
        score -= 1
        reasons.append(("BEARISH", "MACD below signal"))

    if pd.notna(latest["BB_Lower"]) and close <= float(latest["BB_Lower"]):
        reasons.append(("BULLISH", "Testing lower Bollinger band"))
    elif pd.notna(latest["BB_Upper"]) and close >= float(latest["BB_Upper"]):
        reasons.append(("BEARISH", "Testing upper Bollinger band"))

    if score >= 3:
        decision = "STRONG BUY"
    elif score >= 1:
        decision = "ACCUMULATE"
    elif score == 0:
        decision = "HOLD"
    elif score >= -2:
        decision = "REDUCE"
    else:
        decision = "STRONG SELL"

    return decision, score, reasons, close - 1.5 * atr, close + 3.0 * atr


@st.cache_data(ttl=60)
def fetch_fx_usdegp():
    try:
        df = yf.download("EGP=X", period="6mo", interval="1d", progress=False)
        if df is not None and not df.empty:
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df.dropna()
            df.index = pd.to_datetime(df.index).tz_localize(None)
            return float(df["Close"].iloc[-1]), df["Close"], True
    except Exception:
        pass
    return 50.0, None, False


def signal_badge_class(sig: str) -> str:
    if sig in ("STRONG BUY", "ACCUMULATE"):
        return "b-buy"
    if sig in ("STRONG SELL", "REDUCE"):
        return "b-sell"
    return "b-neut"


def style_market_table(df: pd.DataFrame):
    def color_sig(val):
        if val == "STRONG BUY":
            return "color: #34D399; font-weight: 700;"
        if val == "ACCUMULATE":
            return "color: #6EE7B7; font-weight: 600;"
        if val == "HOLD":
            return "color: #A1A1AA;"
        if val == "REDUCE":
            return "color: #FDA4AF; font-weight: 600;"
        if val == "STRONG SELL":
            return "color: #FB7185; font-weight: 700;"
        return ""

    def color_chg(val):
        if isinstance(val, (int, float)) and pd.notna(val):
            if val > 0:
                return "color: #34D399; font-weight: 600;"
            if val < 0:
                return "color: #FB7185; font-weight: 600;"
        return "color: #A1A1AA;"

    return df.style.map(color_sig, subset=["Signal"]).map(color_chg, subset=["Change %"])


def build_candlestick_fig(plot_df: pd.DataFrame, title: str, up_color: str = "#10B981", show_bb: bool = True) -> go.Figure:
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.74, 0.26],
    )
    fig.add_trace(
        go.Candlestick(
            x=plot_df.index,
            open=plot_df["Open"],
            high=plot_df["High"],
            low=plot_df["Low"],
            close=plot_df["Close"],
            name="Price",
            increasing_line_color=up_color,
            increasing_fillcolor=up_color,
            decreasing_line_color="#F43F5E",
            decreasing_fillcolor="#F43F5E",
            line_width=1,
        ),
        row=1,
        col=1,
    )
    if show_bb and "BB_Upper" in plot_df.columns:
        fig.add_trace(
            go.Scatter(
                x=plot_df.index, y=plot_df["BB_Upper"],
                line=dict(color="rgba(161,161,170,0.22)", width=1),
                name="BB Upper", showlegend=False, hoverinfo="skip",
            ),
            row=1, col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=plot_df.index, y=plot_df["BB_Lower"],
                line=dict(color="rgba(161,161,170,0.22)", width=1),
                fill="tonexty", fillcolor="rgba(255,255,255,0.025)",
                name="BB Lower", showlegend=False, hoverinfo="skip",
            ),
            row=1, col=1,
        )
    fig.add_trace(
        go.Scatter(x=plot_df.index, y=plot_df["SMA20"], line=dict(color="#3B82F6", width=1.4), name="SMA 20"),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(x=plot_df.index, y=plot_df["SMA50"], line=dict(color="#F59E0B", width=1.4), name="SMA 50"),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(x=plot_df.index, y=plot_df["RSI"], line=dict(color="#60A5FA", width=1.5), name="RSI 14"),
        row=2, col=1,
    )
    fig.add_hline(y=70, line_dash="dot", line_color="rgba(244,63,94,0.5)", row=2, col=1)
    fig.add_hline(y=30, line_dash="dot", line_color="rgba(16,185,129,0.5)", row=2, col=1)

    fig.update_layout(
        height=540,
        title=dict(text=title, font=dict(size=13, color="#A1A1AA"), x=0.01, y=0.98),
        paper_bgcolor="#111114",
        plot_bgcolor="#111114",
        font=dict(family="JetBrains Mono, Inter, sans-serif", color="#71717A", size=11),
        xaxis_rangeslider_visible=False,
        margin=dict(l=14, r=14, t=40, b=14),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=11, color="#A1A1AA")),
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.04)", zeroline=False, showline=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,0.04)", zeroline=False, showline=False, side="right")
    fig.update_yaxes(range=[0, 100], row=2, col=1)
    return fig


def render_kpis(items: list, cols: int = 4):
    cls = "kpi-grid-5" if cols == 5 else "kpi-grid"
    cards = []
    for label, val, sub, sub_cls in items:
        sub_html = f'<div class="kpi-sub {sub_cls}">{html.escape(str(sub))}</div>' if sub else ""
        cards.append(
            f'<div class="kpi-card">'
            f'<div class="kpi-label">{html.escape(str(label))}</div>'
            f'<div class="kpi-value">{html.escape(str(val))}</div>'
            f'{sub_html}'
            f'</div>'
        )
    st.markdown(f'<div class="{cls}">{"".join(cards)}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 5. State Initialization & Market Feed
# ---------------------------------------------------------------------------
if "watchlist_items" not in st.session_state:
    st.session_state["watchlist_items"] = load_watchlist()

tv_quotes, tv_live_ok = fetch_all_egx_quotes()

if tv_quotes:
    all_equity_meta = {t: (q["company"], q["sector"]) for t, q in tv_quotes.items()}
else:
    all_equity_meta = dict(FALLBACK_EGX_STOCKS)

all_ticker_options = sorted(
    all_equity_meta.keys(),
    key=lambda t: -(tv_quotes[t]["value_traded"] if t in tv_quotes else 0.0),
)

# ---------------------------------------------------------------------------
# 6. Minimal Top Header Bar
# ---------------------------------------------------------------------------
now_cairo = datetime.now(CAIRO_TZ)
is_open = is_egx_market_open(now_cairo)
dot_cls = "dot-live" if is_open else "dot-closed"
status_label = "LIVE" if is_open else "CLOSED"
feed_label = f"{len(tv_quotes)} EGX" if tv_live_ok else "FALLBACK"

hc1, hc2 = st.columns([6, 1])
with hc1:
    st.markdown(
        f'<div class="topbar">'
        f'<div class="brand">'
        f'<span class="brand-name">NILE<span class="brand-dot">QUANT</span></span>'
        f'<span class="brand-sub">EGX &amp; Gold Terminal</span>'
        f'</div>'
        f'<div class="status-chip">'
        f'<span class="dot {dot_cls}"></span>'
        f'{status_label} &middot; {feed_label} &middot; {now_cairo.strftime("%H:%M EET")}'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
with hc2:
    if st.button("↻ Refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# ---------------------------------------------------------------------------
# 7. Clean 4-Tab Navigation
# ---------------------------------------------------------------------------
tab_market, tab_watch, tab_chart, tab_gold = st.tabs([
    "Market",
    "Watchlist",
    "Chart",
    "Gold",
])

# ========================== TAB 1: MARKET ==========================
with tab_market:
    @st.fragment(run_every=120)
    def live_market_view():
        quotes, ok = fetch_all_egx_quotes()
        if not ok or not quotes:
            st.warning("Live TradingView feed unavailable. Try Refresh or inspect Watchlist / Chart tabs.")
            return

        mdf = pd.DataFrame([
            {
                "Ticker": q["code"],
                "Company": q["company"],
                "Sector": q["sector"],
                "Price": round(q["close"], 2),
                "Change %": round(q["change"], 2),
                "RSI": q["rsi"],
                "Signal": q["signal"],
                "Stop": q["stop_loss"],
                "Target": q["target_price"],
                "Value (M)": round(q["value_traded"] / 1_000_000.0, 2),
            }
            for q in quotes.values()
        ])

        avg_chg = float(mdf["Change %"].mean())
        strong_buys = int((mdf["Signal"] == "STRONG BUY").sum())
        accumulates = int((mdf["Signal"] == "ACCUMULATE").sum())
        oversold_cnt = int((mdf["RSI"] < 35).sum())

        render_kpis([
            ("Stocks Tracked", f"{len(mdf)}", "EGX live feed", ""),
            ("Strong Buy", f"{strong_buys}", f"{accumulates} accumulate", "pos"),
            ("Oversold (RSI < 35)", f"{oversold_cnt}", "Potential bounce setups", "amb"),
            ("Avg Session Move", f"{avg_chg:+.2f}%", "Equal-weighted", "pos" if avg_chg >= 0 else "neg"),
        ])

        fc1, fc2, fc3 = st.columns([3.2, 2.2, 1.1])
        search_q = fc1.text_input("Search", placeholder="Search ticker or company (e.g. COMI, FWRY)...", label_visibility="collapsed")
        sig_filter = fc2.multiselect(
            "Signal",
            options=["STRONG BUY", "ACCUMULATE", "HOLD", "REDUCE", "STRONG SELL"],
            placeholder="Filter by signal",
            label_visibility="collapsed",
        )
        with fc3:
            with st.popover("Filters", use_container_width=True):
                sectors = ["All Sectors"] + sorted(mdf["Sector"].unique().tolist())
                sel_sec = st.selectbox("Sector", sectors)
                oversold_only = st.checkbox("Oversold only (RSI < 35)", value=False)
                min_val = st.number_input("Min turnover (M EGP)", min_value=0.0, value=0.0, step=5.0)

        view_df = mdf.copy()
        if search_q.strip():
            sq = search_q.strip().lower()
            view_df = view_df[
                view_df["Ticker"].str.lower().str.contains(sq)
                | view_df["Company"].str.lower().str.contains(sq)
            ]
        if sig_filter:
            view_df = view_df[view_df["Signal"].isin(sig_filter)]
        if sel_sec != "All Sectors":
            view_df = view_df[view_df["Sector"] == sel_sec]
        if oversold_only:
            view_df = view_df[view_df["RSI"] < 35]
        if min_val > 0:
            view_df = view_df[view_df["Value (M)"] >= min_val]

        st.markdown(f'<div class="section-note">Showing {len(view_df)} stocks sorted by liquidity &middot; auto-refreshes every 2m</div>', unsafe_allow_html=True)

        display_cols = ["Ticker", "Company", "Price", "Change %", "RSI", "Signal", "Stop", "Target", "Value (M)"]
        st.dataframe(
            style_market_table(view_df[display_cols]),
            use_container_width=True,
            hide_index=True,
            height=500,
            column_config={
                "Ticker": st.column_config.TextColumn("Ticker", width="small"),
                "Company": st.column_config.TextColumn("Company", width="large"),
                "Price": st.column_config.NumberColumn("Price (EGP)", format="%.2f"),
                "Change %": st.column_config.NumberColumn("Daily %", format="%+.2f%%"),
                "RSI": st.column_config.ProgressColumn("RSI (14)", min_value=0, max_value=100, format="%.1f"),
                "Signal": st.column_config.TextColumn("Signal", width="small"),
                "Stop": st.column_config.NumberColumn("Stop Loss", format="%.2f"),
                "Target": st.column_config.NumberColumn("ATR Target", format="%.2f"),
                "Value (M)": st.column_config.NumberColumn("Turnover (M)", format="%.2f"),
            },
        )

    live_market_view()

# ========================== TAB 2: WATCHLIST ==========================
with tab_watch:
    current_items = st.session_state["watchlist_items"]
    sync_status = "GitHub Sync Active" if GITHUB_TOKEN else "Manual JSON Mode"

    wh1, wh2 = st.columns([4.5, 1.5])
    wh1.markdown(f'<div class="section-note" style="margin-top:10px;">{len(current_items)} tracked stocks &middot; Hourly radar alerts when price enters target zone &middot; {sync_status}</div>', unsafe_allow_html=True)

    with wh2:
        manage_open = st.popover("Edit Targets", use_container_width=True)

    with manage_open:
        st.markdown("**Manage Watchlist & Alert Targets**")
        merged_options = list(dict.fromkeys([x["ticker"] for x in current_items] + all_ticker_options))
        chosen_tickers = st.multiselect(
            "Stocks",
            options=merged_options,
            default=[x["ticker"] for x in current_items],
            format_func=lambda t: f"{t.replace('.CA', '')} — {all_equity_meta[t][0]}" if t in all_equity_meta else t,
            key="wl_picker",
        )

        existing_map = {x["ticker"]: x for x in current_items}
        synced_rows = []
        for t in chosen_tickers:
            old = existing_map.get(t, {"entry_price": 0.0, "target_price": 0.0, "stop_loss": 0.0, "buffer_pct": 2.0, "alert_enabled": True})
            q = tv_quotes.get(t)
            synced_rows.append({
                "ticker": t,
                "live": round(float(q["close"]), 2) if q else 0.0,
                "atr_tgt": round(float(q["target_price"]), 2) if q else 0.0,
                "entry_price": float(old["entry_price"]),
                "target_price": float(old["target_price"]),
                "stop_loss": float(old["stop_loss"]),
                "buffer_pct": float(old["buffer_pct"]),
                "alert_enabled": bool(old["alert_enabled"]),
            })

        if synced_rows:
            edited_df = st.data_editor(
                pd.DataFrame(synced_rows),
                hide_index=True,
                use_container_width=True,
                num_rows="fixed",
                column_config={
                    "ticker": st.column_config.TextColumn("Ticker", disabled=True),
                    "live": st.column_config.NumberColumn("Live", format="%.2f", disabled=True),
                    "atr_tgt": st.column_config.NumberColumn("ATR Tgt", format="%.2f", disabled=True),
                    "entry_price": st.column_config.NumberColumn("Entry", min_value=0.0, step=0.1, format="%.2f"),
                    "target_price": st.column_config.NumberColumn("Target", min_value=0.0, step=0.1, format="%.2f"),
                    "stop_loss": st.column_config.NumberColumn("Stop", min_value=0.0, step=0.1, format="%.2f"),
                    "buffer_pct": st.column_config.NumberColumn("Buffer %", min_value=0.0, max_value=20.0, step=0.5, format="%.1f"),
                    "alert_enabled": st.column_config.CheckboxColumn("Alert"),
                },
                key="wl_editor",
            )
            new_payload = [
                {
                    "ticker": str(r["ticker"]),
                    "entry_price": float(r["entry_price"] or 0.0),
                    "target_price": float(r["target_price"] or 0.0),
                    "stop_loss": float(r["stop_loss"] or 0.0),
                    "buffer_pct": float(r["buffer_pct"] if pd.notna(r["buffer_pct"]) else 2.0),
                    "alert_enabled": bool(r["alert_enabled"]),
                }
                for _, r in edited_df.iterrows()
            ]
            bc1, bc2 = st.columns([2, 1])
            if bc1.button("Save & Sync", type="primary", use_container_width=True):
                st.session_state["watchlist_items"] = new_payload
                save_watchlist_local(new_payload)
                ok_sync, msg_sync = sync_watchlist_to_github(new_payload)
                if ok_sync:
                    st.success(msg_sync)
                else:
                    st.warning(msg_sync)
                st.rerun()
            bc2.download_button(
                "JSON",
                data=json.dumps(new_payload, indent=2),
                file_name="watchlist.json",
                mime="application/json",
                use_container_width=True,
            )

    # Render Clean Watchlist Cards
    display_items = st.session_state["watchlist_items"]
    if not display_items:
        st.markdown('<div class="empty-state">Your watchlist is empty. Click <strong>Edit Targets</strong> above to add stocks.</div>', unsafe_allow_html=True)
    else:
        for item in display_items:
            t = item["ticker"]
            code = t.replace(".CA", "")
            q = tv_quotes.get(t)
            if not q:
                st.markdown(
                    f'<div class="wl-card">'
                    f'<div><div class="wl-ticker">{html.escape(code)}</div><div class="wl-company">Quote unavailable</div></div>'
                    f'<div class="wl-price">—</div><div class="wl-meta">—</div><div class="wl-meta">Waiting for live feed</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                continue

            px = q["close"]
            chg = q["change"]
            chg_cls = "pos" if chg > 0 else ("neg" if chg < 0 else "")
            sig = q["signal"]
            b_cls = signal_badge_class(sig)
            rsi_txt = f"{q['rsi']:.1f}" if pd.notna(q["rsi"]) else "—"
            entry = item["entry_price"]
            tgt = item["target_price"]
            buf = item["buffer_pct"]

            if entry > 0:
                pnl = ((px - entry) / entry) * 100.0
                p_cls = "pos" if pnl >= 0 else "neg"
                pnl_html = f'<div class="wl-price {p_cls}">{pnl:+.2f}%</div><div class="wl-meta">Entry {entry:.2f}</div>'
            else:
                pnl_html = f'<div class="wl-price" style="font-size:0.94rem;color:#A1A1AA;">{q["target_price"]:.2f}</div><div class="wl-meta">ATR Stop {q["stop_loss"]:.2f}</div>'

            if tgt > 0:
                trigger_px = tgt * (1.0 - buf / 100.0)
                base_px = entry if (0 < entry < tgt) else tgt * 0.85
                pct = max(0.0, min(100.0, ((px - base_px) / max(tgt - base_px, 0.01)) * 100.0))
                if px >= tgt:
                    status_lbl = "TARGET HIT"
                    status_cls = "pos"
                    bar_color = "#10B981"
                elif px >= trigger_px:
                    status_lbl = f"IN ZONE (≥ {trigger_px:.2f})"
                    status_cls = "amb"
                    bar_color = "#F59E0B"
                else:
                    rem = ((tgt - px) / tgt) * 100.0
                    status_lbl = f"{rem:.1f}% to target"
                    status_cls = ""
                    bar_color = "#3B82F6"
                prog_html = (
                    f'<div class="prog-label">'
                    f'<span class="{status_cls}">{status_lbl}</span>'
                    f'<span>Tgt {tgt:.2f}</span>'
                    f'</div>'
                    f'<div class="prog-track"><div class="prog-fill" style="width:{pct:.1f}%;background:{bar_color};"></div></div>'
                )
            else:
                prog_html = '<div class="wl-meta">No target set &middot; click Edit Targets</div>'

            alert_dot = "" if item["alert_enabled"] else ' <span class="badge b-neut">MUTED</span>'
            st.markdown(
                f'<div class="wl-card">'
                f'<div>'
                f'<div class="wl-ticker">{html.escape(code)} <span class="badge {b_cls}">{html.escape(sig)}</span>{alert_dot}</div>'
                f'<div class="wl-company">{html.escape(q["company"])}</div>'
                f'</div>'
                f'<div>'
                f'<div class="wl-price">{px:.2f} <span style="font-size:0.72rem;color:#71717A;">EGP</span></div>'
                f'<div class="wl-meta"><span class="{chg_cls}">{chg:+.2f}%</span> &middot; RSI {rsi_txt}</div>'
                f'</div>'
                f'<div>{pnl_html}</div>'
                f'<div>{prog_html}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

# ========================== TAB 3: CHART ==========================
with tab_chart:
    wl_first = [x["ticker"] for x in st.session_state["watchlist_items"]]
    dd_options = list(dict.fromkeys(wl_first + all_ticker_options))

    cc1, cc2 = st.columns([3.5, 1.5])
    selected_ticker = cc1.selectbox(
        "Ticker",
        options=dd_options,
        format_func=lambda t: f"{t.replace('.CA', '')} — {all_equity_meta[t][0]}" if t in all_equity_meta else t,
        label_visibility="collapsed",
        key="chart_ticker",
    )
    period_choice = cc2.segmented_control(
        "Range",
        options=["3mo", "6mo", "1y", "2y"],
        default="6mo",
        label_visibility="collapsed",
        key="chart_range",
    ) or "6mo"

    df_raw = fetch_history_with_live(selected_ticker, period=period_choice, tv_quote=tv_quotes.get(selected_ticker))
    if df_raw is not None and len(df_raw) >= 50:
        df_ind = calculate_indicators(df_raw)
        decision, score, reasons, sl, tp = generate_detailed_signal(df_ind)
        latest = df_ind.iloc[-1]
        prev = df_ind.iloc[-2]
        tv_q = tv_quotes.get(selected_ticker)
        pct_chg = tv_q["change"] if tv_q else ((float(latest["Close"]) - float(prev["Close"])) / float(prev["Close"])) * 100.0
        rsi_val = float(latest["RSI"]) if pd.notna(latest["RSI"]) else np.nan
        sig_cls = "pos" if decision in ("STRONG BUY", "ACCUMULATE") else ("neg" if decision in ("REDUCE", "STRONG SELL") else "")

        render_kpis(
            [
                ("Price (EGP)", f"{float(latest['Close']):.2f}", f"{pct_chg:+.2f}% today", "pos" if pct_chg >= 0 else "neg"),
                ("Signal", decision, f"Score {score:+d}", sig_cls),
                ("RSI (14)", f"{rsi_val:.1f}" if pd.notna(rsi_val) else "—", "Oversold < 30 · Overbought > 70", ""),
                ("Stop Loss", f"{sl:.2f}", "1.5x ATR below", "neg"),
                ("ATR Target", f"{tp:.2f}", "3.0x ATR above", "blu"),
            ],
            cols=5,
        )

        chips = []
        for tag, txt in reasons:
            b_cls = "b-buy" if tag == "BULLISH" else ("b-sell" if tag == "BEARISH" else "b-neut")
            chips.append(f'<span class="factor-chip"><span class="badge {b_cls}">{tag}</span>{html.escape(txt)}</span>')
        st.markdown(f'<div class="chip-wrap">{"".join(chips)}</div>', unsafe_allow_html=True)

        fig = build_candlestick_fig(
            df_ind,
            f"{selected_ticker.replace('.CA', '')} · {period_choice.upper()} · Candles / SMA 20 & 50 / BB / RSI",
            up_color="#10B981",
            show_bb=True,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Insufficient Yahoo Finance history for this ticker. Use the Market tab for TradingView live metrics.")

# ========================== TAB 4: GOLD ==========================
with tab_gold:
    gold_df_raw = fetch_history_with_live("GC=F", period="6mo", tv_quote=None)
    auto_usd_egp, fx_series, fx_ok = fetch_fx_usdegp()

    gh1, gh2, gh3 = st.columns([3.2, 1.5, 1.3])
    chart_mode = gh1.segmented_control(
        "Unit",
        options=["XAU/USD ($)", "21K Fair (EGP/g)"],
        default="XAU/USD ($)",
        label_visibility="collapsed",
        key="gold_mode",
    ) or "XAU/USD ($)"

    with gh2:
        with st.popover("Sagha Calculator", use_container_width=True):
            usd_egp_input = st.number_input("Official USD/EGP", min_value=1.0, value=round(auto_usd_egp, 2), step=0.1, format="%.2f")
            sagha_21_input = st.number_input("Local 21K Sagha (EGP/g)", min_value=0.0, value=0.0, step=10.0, format="%.0f")
            workmanship_egp = st.number_input("Workmanship (EGP/g)", min_value=0.0, value=120.0, step=10.0, format="%.0f")

    if gold_df_raw is not None and len(gold_df_raw) >= 50:
        gdf = calculate_indicators(gold_df_raw)
        g_decision, g_tech_score, g_reasons, _, _ = generate_detailed_signal(gdf)
        xau_usd = float(gdf["Close"].iloc[-1])
        xau_prev = float(gdf["Close"].iloc[-2])
        xau_chg = ((xau_usd - xau_prev) / xau_prev) * 100.0
        g_rsi = float(gdf["RSI"].iloc[-1]) if pd.notna(gdf["RSI"].iloc[-1]) else 50.0

        fair_24k = (xau_usd / 31.1034768) * usd_egp_input
        fair_21k = fair_24k * (21.0 / 24.0)
        fair_18k = fair_24k * (18.0 / 24.0)

        gap_score = 0
        gap_note = f"USD/EGP {usd_egp_input:.2f}" + ("" if fx_ok else " (fallback)")
        if sagha_21_input > 0:
            implied_usd = ((sagha_21_input / (21.0 / 24.0)) * 31.1034768) / xau_usd
            gap_pct = ((implied_usd - usd_egp_input) / usd_egp_input) * 100.0
            breakeven = sagha_21_input + workmanship_egp
            gap_note = f"Implied USD {implied_usd:.2f} · Gap {gap_pct:+.2f}% · Breakeven {breakeven:,.0f} EGP"
            if gap_pct <= 1.0:
                gap_score = 2
            elif gap_pct > 3.0:
                gap_score = -2

        total_score = g_tech_score + gap_score
        if total_score >= 3:
            v_badge, v_label = "b-buy", "DCA / BUY ZONE"
        elif total_score >= -1:
            v_badge, v_label = "b-warn", "HOLD / WAIT"
        else:
            v_badge, v_label = "b-sell", "CAUTION / OVERHEATED"

        with gh3:
            st.markdown(
                f'<div style="text-align:right;padding-top:6px;"><span class="badge {v_badge}" style="font-size:0.7rem;padding:5px 11px;">{v_label}</span></div>',
                unsafe_allow_html=True,
            )

        render_kpis(
            [
                ("XAU / USD", f"${xau_usd:,.2f}", f"{xau_chg:+.2f}% today", "pos" if xau_chg >= 0 else "neg"),
                ("Fair 24K", f"{fair_24k:,.0f}", "EGP / gram", "amb"),
                ("Fair 21K", f"{fair_21k:,.0f}", "EGP / gram", "amb"),
                ("Fair 18K", f"{fair_18k:,.0f}", f"RSI {g_rsi:.1f}", ""),
            ]
        )

        st.markdown(
            f'<div class="verdict-strip">'
            f'<div class="verdict-text"><strong>Score {total_score:+d}</strong> &nbsp;&middot;&nbsp; Tech {g_tech_score:+d} &nbsp;&middot;&nbsp; Sagha {gap_score:+d}</div>'
            f'<div class="verdict-text" style="color:#A1A1AA;font-family:\'JetBrains Mono\',monospace;font-size:0.76rem;">{html.escape(gap_note)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        plot_df = gdf.copy()
        if chart_mode == "21K Fair (EGP/g)":
            if fx_series is not None and not fx_series.empty:
                aligned_fx = fx_series.reindex(plot_df.index, method="ffill").bfill()
                factor = (aligned_fx / 31.1034768) * (21.0 / 24.0)
            else:
                factor = (usd_egp_input / 31.1034768) * (21.0 / 24.0)
            for col in ("Open", "High", "Low", "Close", "SMA20", "SMA50"):
                plot_df[col] = plot_df[col] * factor
            g_title = "Egypt Gold 21K Fair Value (EGP/g) · RSI 14"
        else:
            g_title = "XAU/USD Spot Futures ($) · RSI 14"

        gfig = build_candlestick_fig(plot_df, g_title, up_color="#F59E0B", show_bb=False)
        st.plotly_chart(gfig, use_container_width=True, config={"displayModeBar": False})

        chips = []
        for tag, txt in g_reasons:
            b_cls = "b-buy" if tag == "BULLISH" else ("b-sell" if tag == "BEARISH" else "b-neut")
            chips.append(f'<span class="factor-chip"><span class="badge {b_cls}">{tag}</span>{html.escape(txt)}</span>')
        st.markdown(f'<div class="chip-wrap">{"".join(chips)}</div>', unsafe_allow_html=True)
    else:
        st.error("Unable to load gold futures (GC=F). Click Refresh to retry.")
