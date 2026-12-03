# 🚀 KocCoinBot - Tree News Telegram Algo-Trading & Alert Bot

KocCoinBot, Tree News WebSocket altyapısını kullanarak kripto piyasasını etkileyen anlık haberleri takip eden, haberleri anında Türkçeye çevirerek Telegram kanalına ileten ve 10x kaldıraçlı simüle işlem sinyalleri üreten bir Python botudur.

## 💡 Özellikler
- **⚡ 0 Gecikmeli Sinyal:** Haber metni gelir gelmez İngilizce içerikten anında parite ve yön (LONG/SHORT) tespiti yapılır.
- **🇹🇷 Canlı Türkçe Çeviri:** Haber başlığı ve gövdesi arka planda Google Translate API ile Türkçeye çevrilir.
- **📊 Duygu Analizi:** Haber metni taranarak 🟢 OLUMLU (BULLISH), 🔴 OLUMSUZ (BEARISH) veya ⚪ NÖTR duygu durumu atanır.
- **📈 Canlı Fiyat Takibi & Yanıt Sistemi:** Pozisyon açıldıktan sonra Binance API üzerinden canlı fiyat izlenir. TP (%1.5) veya SL (%1.0) gerçekleştiğinde yanıt verilerek bildirilir.
- **💰 Dolar & ROE Hesaplaması:**  teminat ve 10x kaldıraç üzerinden net dolar kâr/zarar tutarı ve ROE yüzdesi gösterilir.

## 🛠️ Kurulum
1. Gerekli kütüphaneleri yükleyin: pip install -r requirements.txt
2. .env.example dosyasını .env olarak kopyalayıp Telegram bilgilerinizi girin.
3. Botu çalıştırın: python KocCoinBot.py

## ⚠️ Sorumluluk Reddi
*Bu bot yalnızca eğitim, araştırma ve test amaçlı geliştirilmiştir. Üretilen sinyaller yatırım tavsiyesi değildir.*
