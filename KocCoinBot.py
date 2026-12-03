import os
import asyncio
import json
import websockets
import aiohttp
import html
import ccxt.async_support as ccxt_async
from dotenv import load_dotenv

# --- ÇEVRE DEĞİŞKENLERİNİ YÜKLE (.env) ---
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# --- BAKİYE VE KALDIRAÇ AYARLARI ---
TRADE_BALANCE_USD = 100.0  # İşlem başına ayrılan bakiye ($)
LEVERAGE = 10              # Kaldıraç oranı (10x)

async def get_live_price(symbol: str) -> float:
    """Önce CCXT ile, başaramazsa doğrudan Binance REST API ile canlı fiyatı çeker."""
    symbol_binance = symbol.replace("/", "").upper()
    
    # 1. Deneme: CCXT
    try:
        ticker = await exchange.fetch_ticker(symbol)
        if ticker and 'last' in ticker and ticker['last']:
            return float(ticker['last'])
    except Exception:
        pass

    # 2. Deneme: Doğrudan Binance Public API (Yedek)
    try:
        url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol_binance}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=5) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return float(data['price'])
    except Exception as e:
        print(f"⚠️ [{symbol}] Fiyat çekme hatası: {e}")
    
    return None

async def translate_to_turkish(text: str) -> str:
    """Doğrudan Google API kullanarak metni anında Türkçeye çevirir."""
    if not text or len(text.strip()) == 0:
        return ""
    
    if len(text) > 3500:
        text = text[:3500] + "..."

    url = "https://translate.googleapis.com/translate_a/single"
    params = {
        "client": "gtx",
        "sl": "auto",
        "tl": "tr",
        "dt": "t",
        "q": text
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=10) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    translated = "".join([part[0] for part in data[0] if part and part[0]])
                    return translated
    except Exception as e:
        print(f"Çeviri hatası: {e}")
    return text

async def send_telegram(message: str, reply_to_message_id: int = None) -> int:
    """Telegram'a bildirim gönderir ve mesaj ID'sini döndürür."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("⚠️ HATA: Telegram Bot Token veya Chat ID bulunamadı (.env dosyasını kontrol edin).")
        return None
        
    if len(message) > 4000:
        message = message[:3990] + "\n\n<i>... [Metin Kesildi]</i>"

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    if reply_to_message_id:
        payload["reply_to_message_id"] = reply_to_message_id

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, timeout=15) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print("📱 [Telegram'a İletildi]")
                    return data.get("result", {}).get("message_id")
                else:
                    err = await resp.text()
                    print(f"Telegram Hatası: {err}")
    except Exception as e:
        print(f"Telegram Bağlantı Hatası: {e}")
    return None

exchange = ccxt_async.binance()

BULLISH_KEYWORDS = ["list", "listing", "launchpool", "partnership", "approved", "airdrop"]
BEARISH_KEYWORDS = ["delist", "delisting", "exploit", "hack", "lawsuit", "investigation"]
POPULAR_COINS = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "SUI", "PEPE"]

async def track_trade(symbol: str, side: str, entry_price: float, original_msg_id: int):
    """Pozisyonu takip eder, $100 bakiye x 10x kaldıraç üzerinden kâr/zararı hesaplar."""
    if not entry_price or not original_msg_id:
        return

    tp_rate = 0.015  # %1.5 Fiyat Değişimi
    sl_rate = 0.010  # %1.0 Fiyat Değişimi

    if side == "LONG":
        target_tp = entry_price * (1 + tp_rate)
        target_sl = entry_price * (1 - sl_rate)
    else:  # SHORT
        target_tp = entry_price * (1 - tp_rate)
        target_sl = entry_price * (1 + sl_rate)

    print(f"⏳ [{symbol} {side} 10x] Takip başladı. Giriş: {entry_price} | TP: {target_tp:.4f} | SL: {target_sl:.4f}")

    # En fazla 2 saat (720 x 10 sn) fiyat kontrol edilir
    for _ in range(720):
        await asyncio.sleep(10)
        current_price = await get_live_price(symbol)
        
        if not current_price:
            continue

        is_tp = (current_price >= target_tp) if side == "LONG" else (current_price <= target_tp)
        is_sl = (current_price <= target_sl) if side == "LONG" else (current_price >= target_sl)

        if is_tp or is_sl:
            price_change_pct = ((current_price - entry_price) / entry_price) * 100 if side == "LONG" else ((entry_price - current_price) / entry_price) * 100
            
            position_size = TRADE_BALANCE_USD * LEVERAGE
            pnl_usd = round(position_size * (price_change_pct / 100), 2)
            roe_pct = round(price_change_pct * LEVERAGE, 2)

            if is_tp:
                result_msg = (
                    f"✅✅ <b>[İŞLEM SONUCU: TUTTU (KÂR)]</b> ✅✅\n\n"
                    f"🪙 <b>Parite:</b> {symbol} ({side} {LEVERAGE}x)\n"
                    f"💵 <b>Giriş Fiyatı:</b> {entry_price} USDT\n"
                    f"🎯 <b>Kapanış Fiyatı:</b> {current_price} USDT\n"
                    f"💰 <b>Net Kâr ($100 Bakiye):</b> +${pnl_usd} (+%{roe_pct} ROE)\n"
                    f"📌 <i>İşlem %1.5 hedefine ulaştı ve kapatıldı.</i>"
                )
            else:
                result_msg = (
                    f"❌❌ <b>[İŞLEM SONUCU: TUTMADI (ZARAR)]</b> ❌❌\n\n"
                    f"🪙 <b>Parite:</b> {symbol} ({side} {LEVERAGE}x)\n"
                    f"💵 <b>Giriş Fiyatı:</b> {entry_price} USDT\n"
                    f"🛑 <b>Kapanış Fiyatı:</b> {current_price} USDT\n"
                    f"💸 <b>Net Zarar ($100 Bakiye):</b> -${abs(pnl_usd)} (%{roe_pct} ROE)\n"
                    f"📌 <i>İşlem Stop Loss (%1.0) seviyesine ulaştı ve kapatıldı.</i>"
                )

            # 1. İlk sinyal mesajına yanıt (reply) at
            await send_telegram(result_msg, reply_to_message_id=original_msg_id)
            await asyncio.sleep(1)

            # 2. Kanal akışına yeni gönderi (post) olarak at
            await send_telegram(result_msg)
            break

async def simulate_trade(symbol: str, side: str, english_headline: str):
    """0 gecikmeyle emri açar, Telegram'a 10x sinyal kartı atar ve takibi başlatır."""
    entry_price_val = await get_live_price(symbol)
    entry_price_str = f"{entry_price_val} USDT" if entry_price_val else "Ağ Kısıtı Nedeniyle Alınamadı"

    print("\n" + "="*50 + f"\n⚡ [EMİR AÇILDI - 0 GECİKME] {side} {symbol} ({LEVERAGE}x)\n" + "="*50)

    tr_headline = await translate_to_turkish(english_headline)

    tp_usd = round(TRADE_BALANCE_USD * LEVERAGE * 0.015, 2)
    sl_usd = round(TRADE_BALANCE_USD * LEVERAGE * 0.010, 2)

    trade_alert = (
        f"🚨🚨🚨 <b>[İŞLEM SİNYALİ - {side.upper()} {LEVERAGE}x]</b> 🚨🚨🚨\n\n"
        f"🪙 <b>Parite:</b> {symbol}\n"
        f"💵 <b>Giriş Fiyatı:</b> {entry_price_str}\n"
        f"💼 <b>Teminat:</b> {TRADE_BALANCE_USD} USDT ({LEVERAGE}x Kaldıraç)\n"
        f"🎯 <b>Hedef Kâr (TP):</b> %1.5 (+${tp_usd})\n"
        f"🛑 <b>Zarar Durdur (SL):</b> %1.0 (-${sl_usd})\n\n"
        f"📰 <b>Tetikleyen Haber (Türkçe):</b>\n<i>{html.escape(tr_headline)}</i>"
    )
    
    msg_id = await send_telegram(trade_alert)

    if entry_price_val and msg_id:
        asyncio.create_task(track_trade(symbol, side, entry_price_val, msg_id))

async def send_news_telegram_tr(title: str, body: str):
    """Haberi Türkçeye çevirip en altına olumlu/olumsuz etiketi ekleyerek Telegram'a gönderir."""
    full_en_text = f"{title}\n{body}".strip() if body else title.strip()
    full_lower = full_en_text.lower()

    is_bullish = any(k in full_lower for k in BULLISH_KEYWORDS)
    is_bearish = any(k in full_lower for k in BEARISH_KEYWORDS)

    if is_bullish and not is_bearish:
        sentiment_tag = "📊 <b>Duygu:</b> 🟢 OLUMLU (BULLISH)"
    elif is_bearish and not is_bullish:
        sentiment_tag = "📊 <b>Duygu:</b> 🔴 OLUMSUZ (BEARISH)"
    elif is_bullish and is_bearish:
        sentiment_tag = "📊 <b>Duygu:</b> 🟡 KARAŞIK / NÖTR"
    else:
        sentiment_tag = "📊 <b>Duygu:</b> ⚪ NÖTR"

    tr_content = await translate_to_turkish(full_en_text)

    telegram_news = (
        f"📰 <b>[HABER]</b>\n\n"
        f"{html.escape(tr_content)}\n\n"
        f"{sentiment_tag}"
    )
    await send_telegram(telegram_news)

async def handle_news(data: dict):
    title = data.get("title", "")
    body = data.get("body", "")
    full_text = f"{title} {body}".lower()

    symbols = data.get("symbols", [])
    target = None
    if symbols:
        target = f"{symbols[0].upper()}/USDT"
    else:
        for coin in POPULAR_COINS:
            if coin.lower() in full_text:
                target = f"{coin}/USDT"
                break

    if target:
        if any(k in full_text for k in BULLISH_KEYWORDS):
            asyncio.create_task(simulate_trade(target, "LONG", title or body))
        elif any(k in full_text for k in BEARISH_KEYWORDS):
            asyncio.create_task(simulate_trade(target, "SHORT", title or body))

    asyncio.create_task(send_news_telegram_tr(title, body))

async def listen_news():
    url = "wss://news.treeofalpha.com/ws"
    print(f"📡 Tree News ağına bağlanılıyor ({url})...")
    
    async with websockets.connect(url, ping_interval=None) as ws:
        print("🟢 Bağlantı kuruldu. Bütün haberler Türkçe çevrilerek Telegram'a akıyor...\n")
        await send_telegram("🚀 <b>KocCoinBot Aktif!</b>\nArtık bütün haberler Türkçe olarak buraya iletilecektir.")
        
        while True:
            msg = await ws.recv()
            data = json.loads(msg)
            if isinstance(data, dict):
                title = data.get('title', '')
                body = data.get('body', '')
                if title or body:
                    print(f"👉 Akış (Orijinal): {title[:60]}...")
                    await handle_news(data)

async def main():
    while True:
        try:
            await listen_news()
        except (websockets.ConnectionClosed, Exception) as e:
            print(f"⚠️ Bağlantı yenileniyor... ({e})")
            await asyncio.sleep(2)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nTest durduruldu.")