python
import os
import time
import yfinance as yf
import pandas as pd
from threading import Thread
from flask import Flask
import requests

app = Flask(_name_)

@app.route('/')
def home():
    return "Bot GBPUSD en ligne - Live"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

Thread(target=run_web, daemon=True).start()

print("Robot V2 GBPUSD connecte", flush=True)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

def send_telegram(msg):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print(f"Telegram erreur: {e}", flush=True)

def get_signal():
    try:
        df = yf.download("GBPUSD=X", period="1d", interval="15m", progress=False, auto_adjust=True)
        if df.empty:
            print("Pas de data Yahoo", flush=True)
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        close = df['Close']
        sma_fast = close.rolling(9).mean().iloc[-1]
        sma_slow = close.rolling(21).mean().iloc[-1]
        price = float(close.iloc[-1])
        print(f"Prix: {price:.5f} | SMA9: {sma_fast:.5f} | SMA21: {sma_slow:.5f}", flush=True)
        if sma_fast > sma_slow:
            return f"ACHAT GBPUSD @ {price:.5f}"
        else:
            return f"VENTE GBPUSD @ {price:.5f}"
    except Exception as e:
        print(f"Erreur Yahoo: {e}", flush=True)
        return None

last_signal = ""
while True:
    signal = get_signal()
    if signal and signal != last_signal:
        print(signal, flush=True)
        send_telegram(signal)
        last_signal = signal
    time.sleep(900)
