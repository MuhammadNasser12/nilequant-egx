import base64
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
# 1. Page Configuration & Helpers
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="NILEQUANT | EGX & Gold Terminal",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

CAIRO_TZ = ZoneInfo("Africa/Cairo")
TV_SCAN_URL = "https://scanner.tradingview.com/egypt/scan"
TV_COLUMNS = [
    "name", "description", "sector", "type",
    "close", "change", "open", "high", "low", "volume",
    "Value.Traded", "RSI", "MACD.macd", "MACD.signal",
    "SMA20", "SMA50", "ATR", "Recommend.All"
]

WATCHLIST_FILE = "watchlist.json"
FUNDS_FILE = "funds.json"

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
# 2. Modern Dark Fintech CSS
# ---------------------------------------------------------------------------
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', 'Cairo', sans-serif;
        background-color: #070B14;
        color: #E2E8F0;
    }

    #MainMenu, footer { visibility: hidden; }
    header { background: transparent !important; }

    .hero-banner {
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.96) 0%, rgba(30, 41, 59, 0.85) 100%);
        border: 1px solid rgba(59, 130, 246, 0.25);
        border-left: 4px solid #3B82F6;
        border-radius: 12px;
        padding: 18px 24px;
        margin-bottom: 18px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.35);
    }
    .brand-title {
        font-size: 1.55rem;
        font-weight: 700;
        letter-spacing: 1.4px;
        color: #F8FAFC;
        margin: 0;
    }
    .brand-accent { color: #3B82F6; }
    .brand-sub {
        font-size: 0.82rem;
        color: #94A3B8;
        margin-top: 2px;
    }
    .status-pill {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.74rem;
        padding: 6px 12px;
        border-radius: 999px;
        border: 1px solid rgba(16, 185, 129, 0.35);
        background: rgba(16, 185, 129, 0.12);
        color: #34D399;
        letter-spacing: 0.4px;
    }
    .status-pill.closed {
        border-color: rgba(148, 163, 184, 0.35);
        background: rgba(148, 163, 184, 0.1);
        color: #CBD5E1;
    }

    div[data-testid="stMetric"] {
        background: linear-gradient(180deg, rgba(15, 23, 42, 0.92) 0%, rgba(15, 23, 42, 0.72) 100%);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-top: 2px solid #3B82F6;
        border-radius: 10px;
        padding: 14px 16px;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.74rem !important;
        text-transform: uppercase;
        letter-spacing: 0.7px;
        color: #94A3B8 !important;
    }
    div[data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.38rem !important;
        font-weight: 700;
        color: #F8FAFC !important;
    }

    .glass-card {
        background: rgba(15, 23, 42, 0.78);
        border: 1px solid rgba(148, 163, 184, 0.15);
        border-radius: 10px;
        padding: 14px 18px;
        margin-bottom: 12px;
    }
    .signal-row {
        background: rgba(15, 23, 42, 0.8);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 8px;
        display: flex;
        align-items: center;
        gap: 12px;
        font-size: 0.88rem;
    }
    .pill {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.7rem;
        font-weight: 700;
        padding: 3px 9px;
        border-radius: 999px;
        min-width: 78px;
        text-align: center;
    }
    .pill-bull {
        background: rgba(16, 185, 129, 0.15);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.35);
    }
    .pill-bear {
        background: rgba(239, 68, 68, 0.15);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.35);
    }
    .pill-neut {
        background: rgba(148, 163, 184, 0.14);
        color: #CBD5E1;
        border: 1px solid rgba(148, 163, 184, 0.3);
    }

    .verdict-box {
        border-radius: 10px;
        padding: 14px 18px;
        margin: 12px 0;
        font-size: 0.92rem;
    }
    .verdict-buy {
        background: rgba(16, 185, 129, 0.1);
        border: 1px solid rgba(16, 185, 129, 0.4);
        border-left: 4px solid #10B981;
    }
    .verdict-warn {
        background: rgba(245, 158, 11, 0.1);
        border: 1px solid rgba(245, 158, 11, 0.4);
        border-left: 4px solid #F59E0B;
    }
    .verdict-sell {
        background: rgba(239, 68, 68, 0.1);
        border: 1px solid rgba(239, 68, 68, 0.4);
        border-left: 4px solid #EF4444;
    }

    button[data-baseweb="tab"] {
        font-weight: 600 !important;
        padding: 10px 18px !important;
    }

    section[data-testid="stSidebar"] {
        background-color: #0B1120;
        border-right: 1px solid rgba(148, 163, 184, 0.14);
    }
    </style>
""", unsafe_allow_html=True)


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
                    "alert_enabled": True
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
                "alert_enabled": bool(entry.get("alert_enabled", True))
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
        json.dump(items, f, ensure_ascii=False, indent=2)


def sync_watchlist_to_github(items: list):
    if not GITHUB_TOKEN:
        return False, "لم يتم إضافة GITHUB_TOKEN في Secrets بعد — يمكنك استخدام زر Download/Copy بالأسفل."
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{WATCHLIST_FILE}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "nilequant-terminal"
    }
    try:
        sha = None
        get_resp = requests.get(url, headers=headers, timeout=8)
        if get_resp.status_code == 200:
            sha = get_resp.json().get("sha")
        encoded = base64.b64encode(json.dumps(items, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")
        body = {
            "message": "Update watchlist & price targets from NILEQUANT UI",
            "content": encoded,
            "branch": "main"
        }
        if sha:
            body["sha"] = sha
        put_resp = requests.put(url, headers=headers, json=body, timeout=10)
        if put_resp.status_code in (200, 201):
            return True, "تم حفظ التعديلات ومزامنتها مع GitHub بنجاح — رادار الإيميلات سيستخدمها فوراً."
        return False, f"GitHub API ({put_resp.status_code}): {put_resp.text[:160]}"
    except Exception as exc:
        return False, f"خطأ أثناء المزامنة: {exc}"


DEFAULT_FUNDS = [
    {
        "name": "ثاندر كلاودز — نقدي يومي (مثال قابل للتعديل)",
        "category": "Money Market",
        "invested_egp": 10000.0,
        "nav": 0.0,
        "annual_yield_pct": 20.0
    },
    {
        "name": "AZ-Savings / أزيموت ادخار (مثال قابل للتعديل)",
        "category": "Fixed Income",
        "invested_egp": 0.0,
        "nav": 0.0,
        "annual_yield_pct": 21.0
    },
    {
        "name": "صندوق ذهب AZ-Gold (مثال قابل للتعديل)",
        "category": "Gold Fund",
        "invested_egp": 0.0,
        "nav": 0.0,
        "annual_yield_pct": 0.0
    },
    {
        "name": "صندوق أصول / CIB (مثال قابل للتعديل)",
        "category": "Money Market",
        "invested_egp": 0.0,
        "nav": 0.0,
        "annual_yield_pct": 20.0
    }
]


def load_funds() -> list:
    if os.path.exists(FUNDS_FILE):
        try:
            with open(FUNDS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and data:
                    return data
        except Exception:
            pass
    return [dict(x) for x in DEFAULT_FUNDS]


def save_funds(funds: list):
    with open(FUNDS_FILE, "w", encoding="utf-8") as f:
        json.dump(funds, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# 4. Data Engine (All EGX Equities via TradingView + Yahoo Historical/Gold)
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
    elif score >= 1:
        return "ACCUMULATE", score
    elif score == 0:
        return "HOLD / NEUTRAL", score
    elif score >= -2:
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
        "range": [0, 350]
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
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
                "type": str(d[3] or "stock").lower(),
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
                "tv_recommend": float(d[17]) if d[17] is not None else np.nan,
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

        now_cairo = datetime.now(CAIRO_TZ)
        today_date = now_cairo.date()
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
                    index=[pd.Timestamp(today_date)]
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
        return "INSUFFICIENT DATA", 0, [], 0.0, 0.0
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
        reasons.append(("BULLISH", f"مؤشر RSI-14 في تشبع بيعي عميق ({rsi:.1f}) — احتمالية ارتداد صاعد مرتفعة."))
    elif rsi < 45 and rsi > prev_rsi:
        score += 1
        reasons.append(("BULLISH", f"مؤشر RSI-14 يرتد صعوداً من منطقة منخفضة ({rsi:.1f})."))
    elif rsi > 70:
        score -= 2
        reasons.append(("BEARISH", f"مؤشر RSI-14 في تشبع شرائي ({rsi:.1f}) — احذر من جني الأرباح."))
    else:
        reasons.append(("NEUTRAL", f"مؤشر RSI-14 في منطقة متوازنة ({rsi:.1f})."))

    if close > sma20 and sma20 > sma50:
        score += 2
        reasons.append(("BULLISH", "السعر أعلى متوسطي SMA-20 و SMA-50 (اتجاه صاعد مؤكد)."))
    elif close > sma20:
        score += 1
        reasons.append(("BULLISH", "السعر أعلى متوسط 20 يوم (دعم قصير الأجل إيجابي)."))
    elif close < sma20 and sma20 < sma50:
        score -= 2
        reasons.append(("BEARISH", "السعر أسفل متوسطي SMA-20 و SMA-50 (ضغط هبوطي مستمر)."))

    if macd > sig and prev_macd <= prev_sig:
        score += 2
        reasons.append(("BULLISH", "تقاطع MACD صعوداً أعلى خط الإشارة (زخم شرائي جديد)."))
    elif macd > sig:
        score += 1
        reasons.append(("BULLISH", "مؤشر MACD يتحرك في المنطقة الإيجابية أعلى خط الإشارة."))
    elif macd < sig and prev_macd >= prev_sig:
        score -= 2
        reasons.append(("BEARISH", "تقاطع MACD هبوطاً أسفل خط الإشارة (كسر زخم سلبي)."))
    else:
        score -= 1
        reasons.append(("BEARISH", "مؤشر MACD ما زال سلبياً أسفل خط الإشارة."))

    if pd.notna(latest["BB_Lower"]) and close <= float(latest["BB_Lower"]):
        reasons.append(("BULLISH", "السعر يلامس الحد السفلي لبولينجر باند (فرصة ارتداد فني)."))
    elif pd.notna(latest["BB_Upper"]) and close >= float(latest["BB_Upper"]):
        reasons.append(("BEARISH", "السعر يلامس الحد العلوي لبولينجر باند (مقاومة قصيرة الأجل)."))

    if score >= 3:
        decision = "STRONG BUY"
    elif score >= 1:
        decision = "ACCUMULATE"
    elif score == 0:
        decision = "HOLD / NEUTRAL"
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


def style_market_table(df: pd.DataFrame):
    def color_sig(val):
        if val == "STRONG BUY":
            return "background-color: rgba(16,185,129,0.22); color: #34D399; font-weight: 700;"
        if val == "ACCUMULATE":
            return "background-color: rgba(16,185,129,0.10); color: #6EE7B7; font-weight: 600;"
        if val == "HOLD / NEUTRAL":
            return "color: #94A3B8;"
        if val == "REDUCE":
            return "background-color: rgba(239,68,68,0.10); color: #FCA5A5; font-weight: 600;"
        if val == "STRONG SELL":
            return "background-color: rgba(239,68,68,0.22); color: #F87171; font-weight: 700;"
        return ""

    def color_chg(val):
        if isinstance(val, (int, float)) and pd.notna(val):
            if val > 0:
                return "color: #34D399; font-weight: 600;"
            if val < 0:
                return "color: #F87171; font-weight: 600;"
        return "color: #94A3B8;"

    return (
        df.style
        .map(color_sig, subset=["Signal"])
        .map(color_chg, subset=["Daily %"])
        .format({
            "Price (EGP)": "{:.2f}",
            "Daily %": "{:+.2f}%",
            "RSI (14)": "{:.1f}",
            "Stop Loss": "{:.2f}",
            "ATR Target": "{:.2f}",
            "Turnover (M EGP)": "{:,.2f}"
        }, na_rep="—")
    )


# ---------------------------------------------------------------------------
# 5. Session State Initialization
# ---------------------------------------------------------------------------
if "watchlist_items" not in st.session_state:
    st.session_state["watchlist_items"] = load_watchlist()
if "funds_items" not in st.session_state:
    st.session_state["funds_items"] = load_funds()

# ---------------------------------------------------------------------------
# 6. Sidebar
# ---------------------------------------------------------------------------
st.sidebar.markdown("### NILEQUANT CONTROLS")
if st.sidebar.button("Force Refresh Live Feed", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

auto_refresh = st.sidebar.checkbox("Auto-Refresh Market Feed (2m)", value=True)
refresh_sec = 120 if auto_refresh else None

st.sidebar.divider()
st.sidebar.markdown("### CLOUD RADAR STATUS")
if GITHUB_TOKEN:
    st.sidebar.success("GitHub Auto-Sync: Connected")
else:
    st.sidebar.info("GitHub Auto-Sync: Manual JSON\n\n(أضف `GITHUB_TOKEN` في Streamlit Secrets للمزامنة بضغطة واحدة)")

st.sidebar.markdown(
    "<div style='font-size:0.76rem; color:#94A3B8; line-height:1.6;'>"
    "• Radar Schedule: Hourly (10:00–14:35 EET)<br>"
    "• Alerts: Target Price + Buy Signals + Gold<br>"
    "• Cooldown: 1 Hour per Alert"
    "</div>",
    unsafe_allow_html=True
)

# ---------------------------------------------------------------------------
# 7. Load Core Market Feed Once per Run
# ---------------------------------------------------------------------------
tv_quotes, tv_live_ok = fetch_all_egx_quotes()

if tv_quotes:
    all_equity_meta = {
        t: (q["company"], q["sector"], q["type"]) for t, q in tv_quotes.items()
    }
else:
    all_equity_meta = {
        t: (name, sec, "stock") for t, (name, sec) in FALLBACK_EGX_STOCKS.items()
    }

all_ticker_options = sorted(
    all_equity_meta.keys(),
    key=lambda t: -(tv_quotes[t]["value_traded"] if t in tv_quotes else 0.0)
)

# ---------------------------------------------------------------------------
# 8. Header Banner & Auto-Refreshing Live Market Fragment
# ---------------------------------------------------------------------------
def render_header():
    now_cairo = datetime.now(CAIRO_TZ)
    is_open = is_egx_market_open(now_cairo)
    pill_class = "status-pill" if is_open else "status-pill closed"
    status_txt = "EGX OPEN · LIVE" if is_open else "EGX CLOSED · EOD"
    source_txt = f"{len(tv_quotes)} EGX TICKERS" if tv_live_ok else "FALLBACK MODE"
    st.markdown(f"""
        <div class="hero-banner">
            <div>
                <p class="brand-title">NILE<span class="brand-accent">QUANT</span></p>
                <div class="brand-sub">Egyptian Exchange Screener · Target Alerts · Egypt Gold Radar · Mutual Funds</div>
            </div>
            <div class="{pill_class}">{status_txt} &nbsp;|&nbsp; {source_txt} &nbsp;|&nbsp; {now_cairo.strftime('%H:%M:%S %Z')}</div>
        </div>
    """, unsafe_allow_html=True)


render_header()

tab_market, tab_watch, tab_deep, tab_gold, tab_funds = st.tabs([
    "📊 السوق والأسهم",
    "🎯 المراقبة والأهداف",
    "📈 التحليل الفني",
    "🥇 رادار الذهب",
    "💰 صناديق الاستثمار"
])

# ================= TAB 1: FULL EGX MARKET SCREENER =================
with tab_market:
    @st.fragment(run_every=refresh_sec)
    def live_market_screener():
        quotes, ok = fetch_all_egx_quotes()
        if not ok or not quotes:
            st.warning("تعذر الاتصال السريع برادار TradingView حالياً — جاري عرض القائمة الاحتياطية في تبويب المراقبة والتحليل الفني.")
            return

        rows = []
        for q in quotes.values():
            if q["type"] in ("fund", "etf"):
                continue
            rows.append({
                "Ticker": q["code"],
                "Company": q["company"],
                "Sector": q["sector"],
                "Price (EGP)": round(q["close"], 2),
                "Daily %": round(q["change"], 2),
                "RSI (14)": q["rsi"],
                "Signal": q["signal"],
                "Stop Loss": q["stop_loss"],
                "ATR Target": q["target_price"],
                "Turnover (M EGP)": round(q["value_traded"] / 1_000_000.0, 2),
            })

        mdf = pd.DataFrame(rows)
        if mdf.empty:
            st.info("لا توجد بيانات متاحة حالياً.")
            return

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total EGX Stocks", f"{len(mdf)}")
        c2.metric("STRONG BUY", f"{(mdf['Signal'] == 'STRONG BUY').sum()}")
        c3.metric("ACCUMULATE", f"{(mdf['Signal'] == 'ACCUMULATE').sum()}")
        c4.metric("Avg Market Move", f"{mdf['Daily %'].mean():+.2f}%")

        fc1, fc2, fc3, fc4 = st.columns([2, 2, 2, 1.5])
        search_q = fc1.text_input("ابحث بالكود أو اسم الشركة", placeholder="مثال: COMI أو Fawry", key="mkt_search")
        sectors = ["الكل"] + sorted(mdf["Sector"].unique().tolist())
        sel_sec = fc2.selectbox("القطاع", sectors, key="mkt_sector")
        sig_filter = fc3.multiselect(
            "تصفية بالإشارة",
            options=["STRONG BUY", "ACCUMULATE", "HOLD / NEUTRAL", "REDUCE", "STRONG SELL"],
            default=[],
            key="mkt_sig"
        )
        oversold_only = fc4.checkbox("تشبع بيعي (RSI < 35)", value=False, key="mkt_oversold")

        view_df = mdf.copy()
        if search_q.strip():
            sq = search_q.strip().lower()
            view_df = view_df[
                view_df["Ticker"].str.lower().str.contains(sq)
                | view_df["Company"].str.lower().str.contains(sq)
            ]
        if sel_sec != "الكل":
            view_df = view_df[view_df["Sector"] == sel_sec]
        if sig_filter:
            view_df = view_df[view_df["Signal"].isin(sig_filter)]
        if oversold_only:
            view_df = view_df[view_df["RSI (14)"] < 35]

        st.caption(f"المعروض: **{len(view_df)}** سهم مرتب حسب أعلى سيولة (Turnover) — تحديث تلقائي كل دقيقتين عند التفعيل.")
        st.dataframe(style_market_table(view_df), use_container_width=True, hide_index=True, height=520)

    live_market_screener()

# ================= TAB 2: WATCHLIST & TARGET PRICE ALERTS =================
with tab_watch:
    st.markdown("### إدارة قائمة المراقبة وتنبيهات السعر المستهدف")
    st.caption(
        "حدد سعر البيع المستهدف (`Target Price`) ونسبة الاقتراب (`Buffer %`). "
        "بمجرد ما السعر يوصل لـ `Target × (1 - Buffer%)` أو يتجاوزه، رادار الإيميلات هيبعتلك تنبيه فوري."
    )

    current_items = st.session_state["watchlist_items"]
    current_tickers = [x["ticker"] for x in current_items if x["ticker"] in all_equity_meta]
    # Keep any saved ticker even if temporarily missing from live scan
    merged_options = list(dict.fromkeys([x["ticker"] for x in current_items] + all_ticker_options))

    chosen_tickers = st.multiselect(
        "اختيار الأسهم المراقبة (من كل أسهم البورصة المصرية):",
        options=merged_options,
        default=[x["ticker"] for x in current_items],
        format_func=lambda t: f"{t.replace('.CA', '')} — {all_equity_meta[t][0]}" if t in all_equity_meta else t,
        key="wl_picker"
    )

    existing_map = {x["ticker"]: x for x in current_items}
    synced_rows = []
    for t in chosen_tickers:
        old = existing_map.get(t, {"entry_price": 0.0, "target_price": 0.0, "stop_loss": 0.0, "buffer_pct": 2.0, "alert_enabled": True})
        q = tv_quotes.get(t)
        live_px = float(q["close"]) if q else 0.0
        atr_tgt = float(q["target_price"]) if q else 0.0
        synced_rows.append({
            "ticker": t,
            "live_price": round(live_px, 2),
            "atr_suggested": round(atr_tgt, 2),
            "entry_price": float(old["entry_price"]),
            "target_price": float(old["target_price"]),
            "stop_loss": float(old["stop_loss"]),
            "buffer_pct": float(old["buffer_pct"]),
            "alert_enabled": bool(old["alert_enabled"])
        })

    if synced_rows:
        editor_df = pd.DataFrame(synced_rows)
        edited_df = st.data_editor(
            editor_df,
            hide_index=True,
            use_container_width=True,
            num_rows="fixed",
            column_config={
                "ticker": st.column_config.TextColumn("السهم", disabled=True),
                "live_price": st.column_config.NumberColumn("السعر الحالي", format="%.2f EGP", disabled=True),
                "atr_suggested": st.column_config.NumberColumn("هدف ATR المقترح", format="%.2f EGP", disabled=True),
                "entry_price": st.column_config.NumberColumn("سعر شرائك", min_value=0.0, step=0.1, format="%.2f"),
                "target_price": st.column_config.NumberColumn("السعر المستهدف", min_value=0.0, step=0.1, format="%.2f"),
                "stop_loss": st.column_config.NumberColumn("وقف الخسارة", min_value=0.0, step=0.1, format="%.2f"),
                "buffer_pct": st.column_config.NumberColumn("نسبة الاقتراب %", min_value=0.0, max_value=20.0, step=0.5, format="%.1f"),
                "alert_enabled": st.column_config.CheckboxColumn("تفعيل التنبيه"),
            },
            key="wl_editor"
        )

        col_save, col_dl = st.columns([2, 1])
        new_watchlist_payload = [
            {
                "ticker": str(r["ticker"]),
                "entry_price": float(r["entry_price"] or 0.0),
                "target_price": float(r["target_price"] or 0.0),
                "stop_loss": float(r["stop_loss"] or 0.0),
                "buffer_pct": float(r["buffer_pct"] if pd.notna(r["buffer_pct"]) else 2.0),
                "alert_enabled": bool(r["alert_enabled"])
            }
            for _, r in edited_df.iterrows()
        ]

        if col_save.button("💾 حفظ الأهداف ومزامنتها مع رادار GitHub", type="primary", use_container_width=True):
            st.session_state["watchlist_items"] = new_watchlist_payload
            save_watchlist_local(new_watchlist_payload)
            ok_sync, msg_sync = sync_watchlist_to_github(new_watchlist_payload)
            if ok_sync:
                st.success(msg_sync)
            else:
                st.warning(f"تم الحفظ داخل الجلسة الحالية. {msg_sync}")

        col_dl.download_button(
            "⬇️ تحميل watchlist.json",
            data=json.dumps(new_watchlist_payload, ensure_ascii=False, indent=2),
            file_name="watchlist.json",
            mime="application/json",
            use_container_width=True
        )

        with st.expander("نسخ محتوى watchlist.json يدوياً لتحديثه على GitHub"):
            st.code(json.dumps(new_watchlist_payload, ensure_ascii=False, indent=2), language="json")

        st.markdown("#### متابعة بصرية لقرب كل سهم من هدفه")
        for r in new_watchlist_payload:
            t = r["ticker"]
            code = t.replace(".CA", "")
            q = tv_quotes.get(t)
            if not q:
                st.markdown(f"<div class='glass-card'><strong>{code}</strong> — لا توجد بيانات سعرية حالية.</div>", unsafe_allow_html=True)
                continue

            px = q["close"]
            chg = q["change"]
            sig = q["signal"]
            entry = r["entry_price"]
            tgt = r["target_price"]
            buf = r["buffer_pct"]
            trigger_px = tgt * (1.0 - buf / 100.0) if tgt > 0 else 0.0

            cc1, cc2, cc3, cc4 = st.columns([1.8, 1.2, 1.2, 1.6])
            cc1.markdown(f"**{code}** · {q['company'][:26]}<br><span style='color:#94A3B8; font-size:0.8rem;'>Signal: <b>{sig}</b> | RSI: {q['rsi'] if pd.notna(q['rsi']) else '—'}</span>", unsafe_allow_html=True)
            cc2.metric("Live Price", f"{px:.2f} EGP", f"{chg:+.2f}%")
            if entry > 0:
                pnl_pct = ((px - entry) / entry) * 100.0
                cc3.metric("P&L vs Entry", f"{pnl_pct:+.2f}%", f"Entry {entry:.2f}")
            else:
                cc3.metric("ATR Target", f"{q['target_price']:.2f}", f"SL {q['stop_loss']:.2f}")

            if tgt > 0:
                base_px = entry if (0 < entry < tgt) else px * 0.85
                ratio = (px - base_px) / max(tgt - base_px, 0.01)
                ratio_clamped = max(0.0, min(1.0, float(ratio)))
                if px >= tgt:
                    lbl = f"✅ تم الوصول للهدف ({tgt:.2f})"
                elif px >= trigger_px:
                    lbl = f"🔔 دخل نطاق التنبيه ({trigger_px:.2f} – {tgt:.2f})"
                else:
                    rem = ((tgt - px) / tgt) * 100.0
                    lbl = f"متبقي {rem:.1f}% على الهدف ({tgt:.2f})"
                cc4.write(lbl)
                cc4.progress(ratio_clamped)
            else:
                cc4.info("حدد Target Price لتفعيل شريط التقدم")
    else:
        st.info("اختر سهماً واحداً على الأقل من القائمة أعلاه.")

# ================= TAB 3: TECHNICAL DEEP-DIVE =================
with tab_deep:
    st.markdown("### التحليل الفني التفصيلي والشارت التفاعلي")
    wl_first = [x["ticker"] for x in st.session_state["watchlist_items"]]
    dd_options = list(dict.fromkeys(wl_first + all_ticker_options))

    dc1, dc2 = st.columns([3, 1.5])
    selected_ticker = dc1.selectbox(
        "اختر السهم للتحليل:",
        options=dd_options,
        format_func=lambda t: f"{t.replace('.CA', '')} — {all_equity_meta[t][0]}" if t in all_equity_meta else t,
        key="dd_ticker"
    )
    period_map = {"3 شهور": "3mo", "6 شهور": "6mo", "سنة": "1y", "سنتين": "2y"}
    period_label = dc2.select_slider("الفترة الزمنية", options=list(period_map.keys()), value="6 شهور", key="dd_period")

    df_raw = fetch_history_with_live(selected_ticker, period=period_map[period_label], tv_quote=tv_quotes.get(selected_ticker))
    if df_raw is not None and len(df_raw) >= 50:
        df_ind = calculate_indicators(df_raw)
        decision, score, reasons, sl, tp = generate_detailed_signal(df_ind)
        latest = df_ind.iloc[-1]
        prev = df_ind.iloc[-2]
        tv_q = tv_quotes.get(selected_ticker)
        pct_chg = tv_q["change"] if tv_q else ((float(latest["Close"]) - float(prev["Close"])) / float(prev["Close"])) * 100.0

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Last Price (EGP)", f"{float(latest['Close']):.2f}", f"{pct_chg:+.2f}%")
        m2.metric("Signal", decision)
        m3.metric("RSI (14)", f"{float(latest['RSI']):.1f}" if pd.notna(latest["RSI"]) else "—")
        m4.metric("ATR Stop Loss", f"{sl:.2f}")
        m5.metric("ATR Target", f"{tp:.2f}")

        st.markdown("#### تفسير القرار الفني")
        for tag, txt in reasons:
            cls = "pill-bull" if tag == "BULLISH" else ("pill-bear" if tag == "BEARISH" else "pill-neut")
            st.markdown(f"<div class='signal-row'><span class='pill {cls}'>{tag}</span><span>{txt}</span></div>", unsafe_allow_html=True)

        fig = make_subplots(
            rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06,
            subplot_titles=(f"{selected_ticker.replace('.CA','')} — Price, SMA 20/50 & Bollinger Bands", "RSI (14)"),
            row_heights=[0.72, 0.28]
        )
        fig.add_trace(go.Candlestick(
            x=df_ind.index, open=df_ind["Open"], high=df_ind["High"],
            low=df_ind["Low"], close=df_ind["Close"], name="OHLC",
            increasing_line_color="#10B981", decreasing_line_color="#EF4444"
        ), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["SMA20"], line=dict(color="#3B82F6", width=1.6), name="SMA 20"), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["SMA50"], line=dict(color="#F59E0B", width=1.6), name="SMA 50"), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["BB_Upper"], line=dict(color="rgba(148,163,184,0.35)", width=1, dash="dot"), name="BB Upper"), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["BB_Lower"], line=dict(color="rgba(148,163,184,0.35)", width=1, dash="dot"), name="BB Lower"), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["RSI"], line=dict(color="#60A5FA", width=1.8), name="RSI 14"), row=2, col=1)
        fig.add_hline(y=70, line_dash="dot", line_color="#EF4444", row=2, col=1)
        fig.add_hline(y=30, line_dash="dot", line_color="#10B981", row=2, col=1)

        fig.update_layout(
            height=620,
            paper_bgcolor="#0F172A",
            plot_bgcolor="#0F172A",
            font=dict(family="Inter, Cairo, sans-serif", color="#94A3B8", size=12),
            xaxis_rangeslider_visible=False,
            margin=dict(l=16, r=16, t=42, b=16),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        fig.update_xaxes(gridcolor="#1E293B", zeroline=False)
        fig.update_yaxes(gridcolor="#1E293B", zeroline=False)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("البيانات التاريخية غير كافية على Yahoo Finance لهذا السهم، اعتمد على قراءة مؤشرات TradingView في تبويب السوق.")

# ================= TAB 4: EGYPT GOLD RADAR =================
with tab_gold:
    st.markdown("### 🥇 رادار الذهب في مصر (العالمي + السعر العادل + فجوة الصاغة)")
    gold_df_raw = fetch_history_with_live("GC=F", period="6mo", tv_quote=None)
    auto_usd_egp, fx_series, fx_ok = fetch_fx_usdegp()

    if not fx_ok:
        st.warning("تعذر جلب سعر صرف الدولار تلقائياً الآن — يمكنك إدخاله يدوياً بالأسفل.")

    gc1, gc2, gc3 = st.columns(3)
    usd_egp_input = gc1.number_input("سعر الدولار الرسمي (USD/EGP)", min_value=1.0, value=round(auto_usd_egp, 2), step=0.1, format="%.2f")
    sagha_21_input = gc2.number_input("سعر جرام 21 في الصاغة الآن (اختياري)", min_value=0.0, value=0.0, step=10.0, format="%.0f", help="أدخل سعر الصاغة المحلي الفعلي لحساب دولار الصاغة ونسبة الفجوة بدقة")
    workmanship_egp = gc3.number_input("المصنعية (جنيه/جرام)", min_value=0.0, value=120.0, step=10.0, format="%.0f")

    if gold_df_raw is not None and len(gold_df_raw) >= 50:
        gdf = calculate_indicators(gold_df_raw)
        g_decision, g_tech_score, g_reasons, g_sl, g_tp = generate_detailed_signal(gdf)
        xau_usd = float(gdf["Close"].iloc[-1])
        xau_prev = float(gdf["Close"].iloc[-2])
        xau_chg = ((xau_usd - xau_prev) / xau_prev) * 100.0
        g_rsi = float(gdf["RSI"].iloc[-1]) if pd.notna(gdf["RSI"].iloc[-1]) else 50.0

        fair_24k = (xau_usd / 31.1034768) * usd_egp_input
        fair_21k = fair_24k * (21.0 / 24.0)
        fair_18k = fair_24k * (18.0 / 24.0)

        km1, km2, km3, km4, km5 = st.columns(5)
        km1.metric("XAU/USD (Ounce)", f"${xau_usd:,.2f}", f"{xau_chg:+.2f}%")
        km2.metric("Fair 24K (EGP/g)", f"{fair_24k:,.0f}")
        km3.metric("Fair 21K (EGP/g)", f"{fair_21k:,.0f}")
        km4.metric("Fair 18K (EGP/g)", f"{fair_18k:,.0f}")
        km5.metric("Gold RSI (14)", f"{g_rsi:.1f}")

        gap_score = 0
        final_note = ""
        if sagha_21_input > 0:
            implied_usd = ((sagha_21_input / (21.0 / 24.0)) * 31.1034768) / xau_usd
            gap_pct = ((implied_usd - usd_egp_input) / usd_egp_input) * 100.0
            breakeven_21 = sagha_21_input + workmanship_egp

            sg1, sg2, sg3 = st.columns(3)
            sg1.metric("دولار الصاغة الضمني", f"{implied_usd:.2f} EGP")
            sg2.metric("فجوة التسعير (Premium/Discount)", f"{gap_pct:+.2f}%")
            sg3.metric("نقطة التعادل بالمصنعية (21K)", f"{breakeven_21:,.0f} EGP")

            if gap_pct <= 1.0:
                gap_score = 2
                final_note = f"السعر المحلي قريب جداً من السعر العادل ({gap_pct:+.2f}%) — ممتاز للشراء التدريجي."
            elif gap_pct <= 3.0:
                gap_score = 0
                final_note = f"فجوة تسعير طبيعية في الصاغة ({gap_pct:+.2f}%)."
            else:
                gap_score = -2
                final_note = f"تحذير: الذهب المحلي مسعّر بأعلى من السعر العادل بنسبة {gap_pct:+.2f}%."

        total_gold_score = g_tech_score + gap_score
        if total_gold_score >= 3:
            verdict_cls, verdict_txt = "verdict-buy", "فرصة شراء تدريجي (DCA / BUY)"
        elif total_gold_score >= -1:
            verdict_cls, verdict_txt = "verdict-warn", "مراقبة / احتفاظ (HOLD / WAIT)"
        else:
            verdict_cls, verdict_txt = "verdict-sell", "حذر — تشبع شرائي أو تسعير مرتفع (CAUTION / REDUCE)"

        st.markdown(
            f"<div class='verdict-box {verdict_cls}'><strong>تقييم الذهب الحالي: {verdict_txt}</strong> "
            f"(Score: {total_gold_score:+d} = Technical {g_tech_score:+d} + Sagha Gap {gap_score:+d})"
            f"{'<br>' + final_note if final_note else ''}</div>",
            unsafe_allow_html=True
        )

        chart_mode = st.radio("عرض الشارت:", ["XAU/USD ($)", "السعر العادل لعيار 21 (EGP/g)"], horizontal=True)
        plot_df = gdf.copy()
        if chart_mode == "السعر العادل لعيار 21 (EGP/g)":
            if fx_series is not None and not fx_series.empty:
                aligned_fx = fx_series.reindex(plot_df.index, method="ffill").bfill()
                factor = (aligned_fx / 31.1034768) * (21.0 / 24.0)
            else:
                factor = (usd_egp_input / 31.1034768) * (21.0 / 24.0)
            for col in ("Open", "High", "Low", "Close", "SMA20", "SMA50"):
                plot_df[col] = plot_df[col] * factor
            y_title = "21K Fair Value (EGP/g)"
        else:
            y_title = "XAU/USD ($)"

        gfig = make_subplots(
            rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06,
            subplot_titles=(y_title, "Gold RSI (14)"), row_heights=[0.72, 0.28]
        )
        gfig.add_trace(go.Candlestick(
            x=plot_df.index, open=plot_df["Open"], high=plot_df["High"],
            low=plot_df["Low"], close=plot_df["Close"], name="Gold",
            increasing_line_color="#FACC15", decreasing_line_color="#EF4444"
        ), row=1, col=1)
        gfig.add_trace(go.Scatter(x=plot_df.index, y=plot_df["SMA20"], line=dict(color="#3B82F6", width=1.6), name="SMA 20"), row=1, col=1)
        gfig.add_trace(go.Scatter(x=plot_df.index, y=plot_df["SMA50"], line=dict(color="#A855F7", width=1.6), name="SMA 50"), row=1, col=1)
        gfig.add_trace(go.Scatter(x=plot_df.index, y=plot_df["RSI"], line=dict(color="#FACC15", width=1.8), name="RSI 14"), row=2, col=1)
        gfig.add_hline(y=70, line_dash="dot", line_color="#EF4444", row=2, col=1)
        gfig.add_hline(y=30, line_dash="dot", line_color="#10B981", row=2, col=1)
        gfig.update_layout(
            height=560, paper_bgcolor="#0F172A", plot_bgcolor="#0F172A",
            font=dict(color="#94A3B8"), xaxis_rangeslider_visible=False,
            margin=dict(l=16, r=16, t=40, b=16),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        gfig.update_xaxes(gridcolor="#1E293B")
        gfig.update_yaxes(gridcolor="#1E293B")
        st.plotly_chart(gfig, use_container_width=True)

        st.markdown("#### العوامل الفنية للذهب")
        for tag, txt in g_reasons:
            cls = "pill-bull" if tag == "BULLISH" else ("pill-bear" if tag == "BEARISH" else "pill-neut")
            st.markdown(f"<div class='signal-row'><span class='pill {cls}'>{tag}</span><span>{txt}</span></div>", unsafe_allow_html=True)

        st.info(
            "**عوامل أساسية راجعها قبل شراء الذهب الفعلي:** قرارات الفائدة الأمريكية (Fed) ومؤشر الدولار (DXY)، "
            "قرارات البنك المركزي المصري وسعر الصرف، وحجم المصنعية والسبريد بين سعر الشراء والبيع في الصاغة."
        )
    else:
        st.error("تعذر جلب بيانات الذهب العالمية (`GC=F`) مؤقتاً — حاول الضغط على Force Refresh.")

# ================= TAB 5: MUTUAL FUNDS & LISTED ETFs =================
with tab_funds:
    st.markdown("### 💰 متتبع صناديق الاستثمار والـ ETFs")

    # Part A: Listed ETFs / Funds pulled live from TradingView Egypt
    listed_funds = [q for q in tv_quotes.values() if q["type"] in ("fund", "etf")]
    if listed_funds:
        st.markdown("#### 1. الصناديق والـ ETFs المقيدة بالبورصة (بيانات حية من TradingView)")
        lf_df = pd.DataFrame([{
            "Ticker": q["code"],
            "Company": q["company"],
            "Type": q["type"].upper(),
            "Price (EGP)": round(q["close"], 2),
            "Daily %": round(q["change"], 2),
            "RSI (14)": q["rsi"],
            "Signal": q["signal"],
            "Stop Loss": q["stop_loss"],
            "ATR Target": q["target_price"],
            "Turnover (M EGP)": round(q["value_traded"] / 1_000_000.0, 2)
        } for q in listed_funds])
        st.dataframe(style_market_table(lf_df), use_container_width=True, hide_index=True)

    # Part B: Unlisted Bank / Brokerage Mutual Funds Tracker
    st.markdown("#### 2. صناديق الاستثمار النقدية والتراكمية وصناديق الذهب (حاسبة العائد)")
    st.caption(
        "الصناديق غير المقيدة في البورصة (مثل الصناديق النقدية اليومية في البنوك وتطبيقات التداول) "
        "لا يتوفر لها API مجاني لحظي — أدخل قيمتك المستثمرة والعائد السنوي من تطبيقك لحساب أرباحك اليومية والشهرية والسنوية تلقائياً."
    )

    funds_df = pd.DataFrame(st.session_state["funds_items"])
    edited_funds = st.data_editor(
        funds_df,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "name": st.column_config.TextColumn("اسم الصندوق"),
            "category": st.column_config.SelectboxColumn(
                "النوع",
                options=["Money Market", "Fixed Income", "Gold Fund", "Equity Fund", "Islamic Fund"]
            ),
            "invested_egp": st.column_config.NumberColumn("المبلغ المستثمر (EGP)", min_value=0.0, step=1000.0, format="%.0f"),
            "nav": st.column_config.NumberColumn("سعر الوثيقة (اختياري)", min_value=0.0, step=0.1, format="%.2f"),
            "annual_yield_pct": st.column_config.NumberColumn("العائد السنوي %", min_value=0.0, max_value=150.0, step=0.5, format="%.2f"),
        },
        key="funds_editor"
    )

    if st.button("💾 حفظ الصناديق", key="save_funds_btn"):
        clean_funds = []
        for _, r in edited_funds.iterrows():
            if str(r.get("name") or "").strip():
                clean_funds.append({
                    "name": str(r["name"]).strip(),
                    "category": str(r.get("category") or "Money Market"),
                    "invested_egp": float(r.get("invested_egp") or 0.0),
                    "nav": float(r.get("nav") or 0.0),
                    "annual_yield_pct": float(r.get("annual_yield_pct") or 0.0),
                })
        st.session_state["funds_items"] = clean_funds
        save_funds(clean_funds)
        st.success("تم حفظ قائمة الصناديق.")

    calc_rows = []
    for _, r in edited_funds.iterrows():
        amt = float(r.get("invested_egp") or 0.0)
        apr = float(r.get("annual_yield_pct") or 0.0)
        if amt <= 0:
            continue
        yearly_gain = amt * (apr / 100.0)
        calc_rows.append({
            "الصندوق": str(r.get("name")),
            "المستثمر (EGP)": round(amt, 0),
            "العائد اليومي (EGP)": round(yearly_gain / 365.0, 2),
            "العائد الشهري (EGP)": round(yearly_gain / 12.0, 2),
            "العائد السنوي (EGP)": round(yearly_gain, 2),
        })

    if calc_rows:
        cdf = pd.DataFrame(calc_rows)
        fm1, fm2, fm3, fm4 = st.columns(4)
        fm1.metric("إجمالي المستثمر", f"{cdf['المستثمر (EGP)'].sum():,.0f} EGP")
        fm2.metric("العائد اليومي التقديري", f"{cdf['العائد اليومي (EGP)'].sum():,.2f} EGP")
        fm3.metric("العائد الشهري التقديري", f"{cdf['العائد الشهري (EGP)'].sum():,.2f} EGP")
        fm4.metric("العائد السنوي التقديري", f"{cdf['العائد السنوي (EGP)'].sum():,.0f} EGP")
        st.dataframe(cdf, use_container_width=True, hide_index=True)

        ffig = go.Figure(data=[
            go.Bar(x=cdf["الصندوق"], y=cdf["العائد الشهري (EGP)"], marker_color="#3B82F6", name="Monthly Est. (EGP)")
        ])
        ffig.update_layout(
            height=300, paper_bgcolor="#0F172A", plot_bgcolor="#0F172A",
            font=dict(color="#94A3B8"), margin=dict(l=16, r=16, t=28, b=16)
        )
        st.plotly_chart(ffig, use_container_width=True)
    else:
        st.info("أدخل مبلغاً أكبر من 0 في عمود 'المبلغ المستثمر' لحساب العوائد التقديرية.")
