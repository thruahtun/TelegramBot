# Telegram VPN Shop Bot

A Telegram VPN shop bot built with Python 3 (zero external dependencies) and SQLite, with all buttons and menus in **Myanmar language**.

## Products & Plans
1. **Outline VPN**
   - ၁ လ (1 month) · 60GB — `3,000 ကျပ်`
   - ၁ လ (1 month) · 110GB — `5,000 ကျပ်`
2. **Express VPN**
   - ၁ လ (1 month) · စက် ၁ လုံးသာ — `2,500 ကျပ်`

## Menu Flow (All buttons in Myanmar)
- **Main Menu (`/start`)**: `🛍 ဈေးဝယ်မည်`, `📦 ကျွန်ုပ်၏ အော်ဒါများ`
- **Shop Menu**: `🔐 Outline VPN`, `⚡ Express VPN`, `⬅️ နောက်သို့`
- **VPN Plan Selection**: Shows packages for the selected VPN + `⬅️ နောက်သို့`
- **Plan Detail**: Package details, `🛒 ဝယ်ယူမည် (...)`, `⬅️ နောက်သို့`
- **Order Confirmation**: Saved order summary, `📦 ကျွန်ုပ်၏ အော်ဒါများ`, `⬅️ နောက်သို့`
- **My Orders**: Customer's purchased orders + `⬅️ နောက်သို့`
- **Order Details**: Full details of the selected order + `⬅️ နောက်သို့`

## Run
```bash
cd /Users/thurahtun/telegram-shop-bot
python3 bot.py
```

## Customizing Products & Prices
Edit `VPN_CATALOG` in `db.py` and restart the bot (services and plans are automatically synced on startup).
