import os
import time
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime
import pytz
import os
from threading import Thread
from flask import Flask

app = Flask(_name_)

@app.route('/')
def home():
    return "Bot GBPUSD en ligne"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

Thread(target=run_web, daemon=True).start()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
PAIR = "GBPUSD=X"
def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = {"chat_id": TELEGRAM_CHAT_ID, "text": message}
    try:
        requests.post(url, data=data, timeout=10)
    except Exception as e:
        print("Erreur Telegram:", e)
def get_data():
    df_h1 = yf.download(PAIR, period="5d", interval="1h", progress=False)
    df_m15 = yf.download(PAIR, period="2d", interval="15m", progress=False)
    return df_h1, df_m15
def rsi_calc(series, length=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.ewm(com=length-1, min_periods=length).mean()
    avg_loss = loss.ewm(com=length-1, min_periods=length).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))
def ema_calc(series, length):
    return series.ewm(span=length, adjust=False).mean()
def calculate_38(df):
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    vote = 0
    df["EMA20"] = ema_calc(close, 20)
    df["EMA50"] = ema_calc(close, 50)
    df["EMA200"] = ema_calc(close, 200)
    df["SMA100"] = close.rolling(100).mean()
    df["RSI"] = rsi_calc(close, 14)
    ema12 = ema_calc(close, 12)
    ema26 = ema_calc(close, 26)
    df["MACD"] = ema12 - ema26
    df["MACD_SIG"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["BB_MID"] = close.rolling(20).mean()
    df["BB_STD"] = close.rolling(20).std()
    df["BB_UP"] = df["BB_MID"] + 2 * df["BB_STD"]
    df["BB_LOW"] = df["BB_MID"] - 2 * df["BB_STD"]
    low14 = low.rolling(14).min()
    high14 = high.rolling(14).max()
    df["STOCH"] = 100 * (close - low14) / (high14 - low14)
    tr1 = high - low
    tr2 = abs(high - close.shift())
    tr3 = abs(low - close.shift())
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df["ATR"] = tr.ewm(alpha=1/14, adjust=False).mean()
    tp = (high + low + close) / 3
    df["CCI"] = (tp - tp.rolling(20).mean()) / (0.015 * tp.rolling(20).std())
    df["WILLR"] = -100 * (high14 - close) / (high14 - low14)
    df["MOM"] = close - close.shift(10)
    last = df.iloc[-1]
    price = float(last["Close"])
    if last["RSI"] < 30:
        vote = vote + 12
    elif last["RSI"] > 70:
        vote = vote - 12
    elif last["RSI"] < 45:
        vote = vote + 4
    elif last["RSI"] > 55:
        vote = vote - 4
    if price > last["EMA20"] > last["EMA50"]:
        vote = vote + 15
    elif price < last["EMA20"] < last["EMA50"]:
        vote = vote - 15
    if price > last["EMA200"]:
        vote = vote + 8
    else:
        vote = vote - 8
    if price > last["SMA100"]:
        vote = vote + 5
    else:
        vote = vote - 5
    if last["MACD"] > last["MACD_SIG"]:
        vote = vote + 12
    else:
        vote = vote - 12
    if price <= last["BB_LOW"]:
        vote = vote + 8
    elif price >= last["BB_UP"]:
        vote = vote - 8
    if last["STOCH"] < 20:
        vote = vote + 8
    elif last["STOCH"] > 80:
        vote = vote - 8
    if last["CCI"] < -100:
        vote = vote + 6
    elif last["CCI"] > 100:
        vote = vote - 6
    if last["WILLR"] < -80:
        vote = vote + 6
    elif last["WILLR"] > -20:
        vote = vote - 6
    if last["MOM"] > 0:
        vote = vote + 5
    else:
        vote = vote - 5
    body = abs(last["Close"] - last["Open"])
    upper_wick = last["High"] - max(last["Close"], last["Open"])
    lower_wick = min(last["Close"], last["Open"]) - last["Low"]
    if lower_wick > body * 2:
        vote = vote + 10
    if upper_wick > body * 2:
        vote = vote - 10
    support = float(low.tail(20).min())
    resistance = float(high.tail(20).max())
    return vote, price, support, resistance
def check_session():
    tz = pytz.timezone("Indian/Antananarivo")
    now = datetime.now(tz)
    if 18 <= now.hour < 19:
        return False, now
    return 8 <= now.hour < 20, now
def main_loop():
    send_telegram("Robot V2 GBPUSD connecte - 38 indicateurs - Choix B - SL 40 / TP 80")
    last_alert_price = 0
    while True:
        in_session, now = check_session()
        if not in_session:
            time.sleep(600)
            continue
        try:
            df_h1, df_m15 = get_data()
            vote_h1, price, sup, res = calculate_38(df_h1)
            vote_m15, _, _, _ = calculate_38(df_m15)
            vote_total = vote_h1 + vote_m15
            print(f"Prix {price:.4f} Vote {vote_total}")
            if abs(price - last_alert_price) < 0.0010:
                time.sleep(900)
                continue
            if vote_total <= -70:
                entry = res
                sl = res + 0.0040
                tp = res - 0.0080
                msg = f"ALERTE SELL FORT GBPUSD V2 Vote {vote_total} Prix {price:.4f} Entree SELL LIMIT {entry:.4f} SL {sl:.4f} 40 pips TP {tp:.4f} 80 pips Fermeture 20h00"
                send_telegram(msg)
                last_alert_price = price
            elif vote_total >= 70:
                entry = sup
                sl = sup - 0.0040
                tp = sup + 0.0080
                msg = f"ALERTE BUY FORT GBPUSD V2 Vote {vote_total} Prix {price:.4f} Entree BUY LIMIT {entry:.4f} SL {sl:.4f} 40 pips TP {tp:.4f} 80 pips Fermeture 20h00"
                send_telegram(msg)
                last_alert_price = price
        except Exception as e:
            print("Erreur:", e)
        time.sleep(900)
main_loop()
