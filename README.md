# Playerok Market — Telegram Bot & Mini App

Полная реализация маркетплейса Telegram-подарков **Playerok Market**:
- **Backend**: FastAPI + SQLite (`api.py`, `database.py`)
- **Telegram Bot**: aiogram 3 (`bot.py`) с поддержкой Telegram Stars (`XTR`) и WebApp-кнопкой
- **TON Watcher**: фоновая проверка входящих TON-транзакций по комментарию (`ton_watcher.py`)
- **Mini App Frontend**: точная копия интерфейса (`webapp/index.html`, `webapp/styles.css`, `webapp/app.js`)

## Быстрый запуск

1. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```
2. Скопируйте `.env.example` в `.env` и заполните `BOT_TOKEN` и `WEBAPP_URL` (HTTPS-URL вашего сервера или туннеля, например `ngrok` / `cloudflared`):
   ```bash
   cp .env.example .env
   ```
3. Запустите проект:
   ```bash
   python3 main.py
   ```
4. В `@BotFather` настройте кнопку меню (Menu Button) на `WEBAPP_URL` или используйте команду `/start` в боте.
