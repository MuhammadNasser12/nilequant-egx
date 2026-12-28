import json
import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
import yfinance as yf

# Secrets from GitHub Actions Environment
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "").strip()
APP_PASSWORD = os.environ.get("APP_PASSWORD", "").strip()
RECEIVER_EMAIL = (os.environ.get("RECEIVER_EMAIL") or SENDER_EMAIL).strip()
FORCE_RUN = os.environ.get("FORCE_RUN", "false").lower() == "true"
CHECK_GOLD_ALERT = True

WATCHLIST_FILE = "watchlist.json"
SENT_LOG_FILE = "sent_alerts.json"
CAIRO_TZ = ZoneInfo("Africa/Cairo")
COOLDOWN_SECONDS = 3300  # 55 min cooldown (allows 1 trigger per hour)

TV_SCAN_URL = "https://scanner.tradingview.com/egypt/scan"
TV_COLUMNS = [
    "name", "description", "sector", "type",
    "close", "change", "open", "high", "low", "volume",
    "Value.Traded", "RSI", "MACD.macd", "MACD.signal",
    "SMA20", "SMA50", "ATR", "Recommend.All"
]


def is_egx_market_open(now_cairo: datetime) -> bool:
    # Sun=6, Mon=0, Tue=1, Wed=2, Thu=3
    if now_cairo.weekday() not in (6, 0, 1, 2, 3):
        return False
    market_open = now_cairo.replace(hour=10, minute=0, second=0, microsecond=0)
    market_close = now_cairo.replace(hour=14, minute=35, second=0, microsecond=0)
    return market_open <= now_cairo <= market_close


def fetch_tv_egx_all() -> dict:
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
        resp = requests.post(TV_SCAN_URL, json=payload, headers=headers, timeout=10)
        resp.raise_for_status()
        result = resp.json()
        quotes = {}
        for row in result.get("data", []):
            d = row.get("d", [])
            if len(d) < len(TV_COLUMNS) or not d[0] or d[4] is None:
                continue
            ticker = f"{d[0]}.CA"
            quotes[ticker] = {
                "name": str(d[0]),
                "description": str(d[1] or d[0]),
                "sector": str(d[2] or "Other"),
                "type": str(d[3] or "stock"),
                "close": float(d[4]),
                "change": float(d[5]) if d[5] is not None else None,
                "open": float(d[6]) if d[6] is not None else float(d[4]),
                "high": float(d[7]) if d[7] is not None else float(d[4]),
                "low": float(d[8]) if d[8] is not None else float(d[4]),
                "volume": float(d[9]) if d[9] is not None else 0.0,
                "value_traded": float(d[10]) if d[10] is not None else 0.0,
                "rsi": float(d[11]) if d[11] is not None else None,
                "macd": float(d[12]) if d[12] is not None else None,
                "macd_signal": float(d[13]) if d[13] is not None else None,
                "sma20": float(d[14]) if d[14] is not None else None,
                "sma50": float(d[15]) if d[15] is not None else None,
                "atr": float(d[16]) if d[16] is not None else None,
                "recommend": float(d[17]) if d[17] is not None else None,
            }
        return quotes
    except Exception as exc:
        print(f"TradingView scan warning: {exc}")
        return {}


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
        except Exception as exc:
            print(f"Watchlist read warning: {exc}")
    return normalize_watchlist(["COMI.CA", "FWRY.CA", "TMGH.CA"])


def load_sent_log(now_cairo: datetime) -> dict:
    today_str = now_cairo.strftime("%Y-%m-%d")
    if os.path.exists(SENT_LOG_FILE):
        try:
            with open(SENT_LOG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("date") == today_str and isinstance(data.get("alerts"), dict):
                    return data["alerts"]
        except Exception:
            pass
    return {}


def save_sent_log(now_cairo: datetime, alerts_dict: dict):
    today_str = now_cairo.strftime("%Y-%m-%d")
    with open(SENT_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump({"date": today_str, "alerts": alerts_dict}, f, indent=2)


def is_in_cooldown(alert_key: str, alerts_dict: dict, now_cairo: datetime) -> bool:
    last_iso = alerts_dict.get(alert_key)
    if not last_iso:
        return False
    try:
        elapsed = (now_cairo - datetime.fromisoformat(last_iso)).total_seconds()
        return elapsed < COOLDOWN_SECONDS
    except Exception:
        return False


def build_live_df(ticker: str, tv_quote: dict, now_cairo: datetime):
    try:
        df = yf.download(ticker, period="6mo", interval="1d", progress=False)
    except Exception:
        return None
    if df is None or df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.dropna().copy()
    if df.empty:
        return None
    df.index = pd.to_datetime(df.index).tz_localize(None)

    today_date = now_cairo.date()
    live_open = live_high = live_low = live_close = live_vol = None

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
                    live_vol = float(today_bars["Volume"].sum())
    except Exception:
        pass

    if tv_quote:
        live_close = tv_quote["close"]
        live_open = tv_quote["open"] if live_open is None else live_open
        live_high = max(tv_quote["high"], live_high) if live_high is not None else tv_quote["high"]
        live_low = min(tv_quote["low"], live_low) if live_low is not None else tv_quote["low"]
        live_vol = tv_quote["volume"] if live_vol is None else live_vol

    if live_close is not None:
        today_ts = pd.Timestamp(today_date)
        if df.index[-1].date() == today_date:
            df.iloc[-1, df.columns.get_loc("Close")] = live_close
            df.iloc[-1, df.columns.get_loc("High")] = max(float(df["High"].iloc[-1]), live_high)
            df.iloc[-1, df.columns.get_loc("Low")] = min(float(df["Low"].iloc[-1]), live_low)
        elif df.index[-1].date() < today_date:
            new_row = pd.DataFrame(
                {"Open": [live_open], "High": [live_high], "Low": [live_low], "Close": [live_close], "Volume": [live_vol or 0.0]},
                index=[today_ts]
            )
            df = pd.concat([df, new_row])

    return df


def score_from_tv_fallback(q: dict):
    score = 0
    close = q["close"]
    rsi = q.get("rsi")
    sma20 = q.get("sma20")
    sma50 = q.get("sma50")
    macd = q.get("macd")
    macd_sig = q.get("macd_signal")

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

    atr = q.get("atr") if q.get("atr") else close * 0.03
    return score, rsi or 50.0, float(atr), close


def evaluate_indicators(df: pd.DataFrame):
    df = df.copy()
    df["SMA20"] = df["Close"].rolling(window=20).mean()
    df["SMA50"] = df["Close"].rolling(window=50).mean()

    delta = df["Close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss.replace(0, np.nan)
    df["RSI"] = 100 - (100 / (1 + rs))

    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["Signal_Line"] = df["MACD"].ewm(span=9, adjust=False).mean()

    high_low = df["High"] - df["Low"]
    high_close = np.abs(df["High"] - df["Close"].shift())
    low_close = np.abs(df["Low"] - df["Close"].shift())
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df["ATR"] = tr.rolling(window=14).mean()

    latest = df.iloc[-1]
    prev = df.iloc[-2]
    score = 0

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
    elif rsi < 45 and rsi > prev_rsi:
        score += 1
    elif rsi > 70:
        score -= 2

    if close > sma20 and sma20 > sma50:
        score += 2
    elif close > sma20:
        score += 1
    elif close < sma20 and sma20 < sma50:
        score -= 2

    if macd > sig and prev_macd <= prev_sig:
        score += 2
    elif macd > sig:
        score += 1
    elif macd < sig and prev_macd >= prev_sig:
        score -= 2
    else:
        score -= 1

    return score, rsi, atr, close


def evaluate_gold(now_cairo: datetime):
    df = build_live_df("GC=F", {}, now_cairo)
    if df is None or len(df) < 50:
        return None
    score, rsi, atr, xau_usd = evaluate_indicators(df)

    # Fetch USD/EGP exchange rate
    usd_egp = None
    try:
        fx = yf.download("EGP=X", period="5d", interval="1d", progress=False)
        if fx is not None and not fx.empty:
            if isinstance(fx.columns, pd.MultiIndex):
                fx.columns = fx.columns.get_level_values(0)
            usd_egp = float(fx["Close"].dropna().iloc[-1])
    except Exception:
        pass

    fair_24k = (xau_usd / 31.1034768) * usd_egp if usd_egp else None
    fair_21k = fair_24k * (21.0 / 24.0) if fair_24k else None

    signal = None
    if score >= 3 or rsi <= 30:
        signal = "STRONG BUY / OVERSOLD"
    elif rsi >= 72:
        signal = "OVERBOUGHT (TAKE PROFIT)"

    if not signal:
        return None

    return {
        "xau_usd": round(xau_usd, 2),
        "usd_egp": round(usd_egp, 2) if usd_egp else None,
        "fair_21k": round(fair_21k, 2) if fair_21k else None,
        "fair_24k": round(fair_24k, 2) if fair_24k else None,
        "rsi": round(rsi, 1),
        "signal": signal
    }


def dispatch_email(target_alerts: list, buy_signals: list, gold_alert: dict, now_cairo: datetime) -> bool:
    if not SENDER_EMAIL or not APP_PASSWORD:
        print("SMTP secrets missing. Skipping email.")
        return False

    ts = now_cairo.strftime("%Y-%m-%d %H:%M %Z")
    subject_parts = []
    if target_alerts:
        subject_parts.append(f"TARGET HIT ({len(target_alerts)})")
    if buy_signals:
        subject_parts.append(f"BUY SIGNAL ({len(buy_signals)})")
    if gold_alert:
        subject_parts.append("GOLD ALERT")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"NILEQUANT [{now_cairo.strftime('%H:%M')}]: {' | '.join(subject_parts)}"
    msg["From"] = SENDER_EMAIL
    msg["To"] = RECEIVER_EMAIL

    sections_html = ""

    if target_alerts:
        rows = ""
        for item in target_alerts:
            profit_str = f"{item['profit_pct']:+.2f}%" if item["profit_pct"] is not None else "—"
            status_txt = "REACHED / ABOVE TARGET" if item["current_price"] >= item["target_price"] else f"APPROACHING ({item['remaining_pct']:.1f}% left)"
            rows += f"""
            <tr style="border-bottom: 1px solid #E5E7EB; text-align: center; font-size: 13px;">
                <td style="padding: 10px; font-family: monospace; font-weight: 700;">{item['ticker']}</td>
                <td style="padding: 10px; font-family: monospace; font-weight: 700;">{item['current_price']:.2f}</td>
                <td style="padding: 10px; font-family: monospace; color: #D97706; font-weight: 700;">{item['target_price']:.2f}</td>
                <td style="padding: 10px; font-weight: 700; color: #059669;">{status_txt}</td>
                <td style="padding: 10px; font-family: monospace; font-weight: 700;">{profit_str}</td>
            </tr>"""
        sections_html += f"""
        <h3 style="margin: 18px 0 8px 0; color: #B45309; font-size: 15px;">🎯 TARGET PRICE ALERTS (TAKE PROFIT)</h3>
        <table style="width: 100%; border-collapse: collapse;">
            <thead>
                <tr style="background-color: #78350F; color: #FFFBEB; font-size: 12px;">
                    <th style="padding: 8px;">Ticker</th>
                    <th style="padding: 8px;">Live (EGP)</th>
                    <th style="padding: 8px;">Target (EGP)</th>
                    <th style="padding: 8px;">Status</th>
                    <th style="padding: 8px;">Est. P&amp;L</th>
                </tr>
            </thead>
            <tbody>{rows}</tbody>
        </table>"""

    if buy_signals:
        rows = ""
        for item in buy_signals:
            rows += f"""
            <tr style="border-bottom: 1px solid #E5E7EB; text-align: center; font-size: 13px;">
                <td style="padding: 10px; font-family: monospace; font-weight: 700;">{item['ticker']}</td>
                <td style="padding: 10px; text-align: left;">{item['company']}</td>
                <td style="padding: 10px; font-family: monospace; font-weight: 700;">{item['price']:.2f}</td>
                <td style="padding: 10px; font-family: monospace;">{item['rsi']:.1f}</td>
                <td style="padding: 10px; font-weight: 700; color: #059669;">{item['signal']}</td>
                <td style="padding: 10px; font-family: monospace; color: #DC2626;">{item['stop_loss']:.2f}</td>
                <td style="padding: 10px; font-family: monospace; color: #2563EB; font-weight: 700;">{item['target_price']:.2f}</td>
            </tr>"""
        sections_html += f"""
        <h3 style="margin: 22px 0 8px 0; color: #047857; font-size: 15px;">📈 EGX WATCHLIST BUY SIGNALS</h3>
        <table style="width: 100%; border-collapse: collapse;">
            <thead>
                <tr style="background-color: #0F172A; color: #F8FAFC; font-size: 12px;">
                    <th style="padding: 8px;">Ticker</th>
                    <th style="padding: 8px; text-align: left;">Company</th>
                    <th style="padding: 8px;">Live (EGP)</th>
                    <th style="padding: 8px;">RSI</th>
                    <th style="padding: 8px;">Signal</th>
                    <th style="padding: 8px;">Stop Loss</th>
                    <th style="padding: 8px;">ATR Target</th>
                </tr>
            </thead>
            <tbody>{rows}</tbody>
        </table>"""

    if gold_alert:
        fair_21 = f"{gold_alert['fair_21k']:,.2f} EGP" if gold_alert["fair_21k"] else "—"
        fair_24 = f"{gold_alert['fair_24k']:,.2f} EGP" if gold_alert["fair_24k"] else "—"
        sections_html += f"""
        <h3 style="margin: 22px 0 8px 0; color: #CA8A04; font-size: 15px;">🥇 GOLD RADAR ALERT (XAU/USD &amp; EGYPT FAIR VALUE)</h3>
        <div style="background: #FEFCE8; border: 1px solid #FDE047; border-radius: 6px; padding: 12px; font-size: 13px; color: #1E293B;">
            <strong>Signal:</strong> {gold_alert['signal']} &nbsp;|&nbsp;
            <strong>XAU/USD:</strong> ${gold_alert['xau_usd']:,.2f} &nbsp;|&nbsp;
            <strong>RSI-14:</strong> {gold_alert['rsi']:.1f}<br>
            <strong>Fair 24K:</strong> {fair_24} &nbsp;|&nbsp;
            <strong>Fair 21K:</strong> {fair_21} (before local Sagha spread &amp; workmanship)
        </div>"""

    html = f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; background-color: #F1F5F9; padding: 24px;">
        <div style="max-width: 760px; margin: 0 auto; background-color: #FFFFFF; border: 1px solid #CBD5E1; border-top: 4px solid #3B82F6; border-radius: 6px; padding: 24px;">
            <h2 style="margin: 0; color: #0F172A; font-size: 19px;">NILEQUANT | Quantitative Radar Alert</h2>
            <p style="margin: 4px 0 12px 0; font-size: 12px; color: #64748B;">Triggered at {ts}</p>
            {sections_html}
            <p style="margin-top: 22px; font-size: 11px; color: #94A3B8; border-top: 1px solid #E2E8F0; padding-top: 10px;">
                Automated notification from NILEQUANT Cloud Radar. Always confirm live bid/ask inside your brokerage app before executing orders.
            </p>
        </div>
    </div>"""

    msg.attach(MIMEText(html, "html", "utf-8"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(SENDER_EMAIL, APP_PASSWORD)
        server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, msg.as_string())
    return True


if __name__ == "__main__":
    now_cairo = datetime.now(CAIRO_TZ)
    print(f"Scanner invoked at {now_cairo.strftime('%Y-%m-%d %H:%M:%S %Z')} (FORCE_RUN={FORCE_RUN})")

    if not FORCE_RUN and not is_egx_market_open(now_cairo):
        print("EGX market is closed. Blocking delayed/out-of-hours run.")
        raise SystemExit(0)

    watchlist = load_watchlist()
    alerts_log = load_sent_log(now_cairo)
    tv_quotes = fetch_tv_egx_all()

    target_alerts = []
    buy_signals = []
    triggered_keys = []

    for item in watchlist:
        ticker = item["ticker"]
        clean_code = ticker.replace(".CA", "")
        tv_q = tv_quotes.get(ticker)
        df = build_live_df(ticker, tv_q, now_cairo)

        if df is not None and len(df) >= 50:
            score, rsi, atr, live_price = evaluate_indicators(df)
        elif tv_q:
            score, rsi, atr, live_price = score_from_tv_fallback(tv_q)
        else:
            print(f"No data for {ticker}, skipping.")
            continue

        company_name = tv_q["description"] if tv_q else clean_code

        # 1) Check Target Price Proximity Alert
        if item["alert_enabled"] and item["target_price"] > 0:
            target_key = f"TARGET:{clean_code}"
            trigger_price = item["target_price"] * (1.0 - item["buffer_pct"] / 100.0)
            if live_price >= trigger_price and not is_in_cooldown(target_key, alerts_log, now_cairo):
                remaining_pct = max(0.0, ((item["target_price"] - live_price) / item["target_price"]) * 100.0)
                profit_pct = ((live_price - item["entry_price"]) / item["entry_price"]) * 100.0 if item["entry_price"] > 0 else None
                target_alerts.append({
                    "ticker": clean_code,
                    "current_price": round(live_price, 2),
                    "target_price": round(item["target_price"], 2),
                    "remaining_pct": round(remaining_pct, 2),
                    "profit_pct": round(profit_pct, 2) if profit_pct is not None else None
                })
                triggered_keys.append(target_key)

        # 2) Check Buy Signals (ACCUMULATE score >= 1, STRONG BUY score >= 3)
        buy_key = f"BUY:{clean_code}"
        if score >= 1 and not is_in_cooldown(buy_key, alerts_log, now_cairo):
            signal_label = "STRONG BUY" if score >= 3 else "ACCUMULATE"
            buy_signals.append({
                "ticker": clean_code,
                "company": company_name,
                "price": round(live_price, 2),
                "rsi": round(rsi, 1),
                "signal": signal_label,
                "stop_loss": round(live_price - 1.5 * atr, 2),
                "target_price": round(live_price + 3.0 * atr, 2)
            })
            triggered_keys.append(buy_key)

    # 3) Check Gold Alert
    gold_alert = None
    if CHECK_GOLD_ALERT and not is_in_cooldown("GOLD:XAU", alerts_log, now_cairo):
        gold_alert = evaluate_gold(now_cairo)
        if gold_alert:
            triggered_keys.append("GOLD:XAU")

    if target_alerts or buy_signals or gold_alert:
        if dispatch_email(target_alerts, buy_signals, gold_alert, now_cairo):
            now_iso = now_cairo.isoformat()
            for k in triggered_keys:
                alerts_log[k] = now_iso
            save_sent_log(now_cairo, alerts_log)
            print(f"Dispatched alerts: {triggered_keys}")
    else:
        print("No new actionable target, buy, or gold alerts outside cooldown.")
