# Post Channel Bot

Telegram kanallariga AI yordamida kontent tayyorlash va yuborishni avtomatlashtiruvchi loyiha. FastAPI backend, Telegram bot, oddiy frontend va SQLite ma'lumotlar bazasidan iborat.

## Loyiha tarkibi

- `backend/` – FastAPI, AI integratsiyasi, DB va Telegram REST qo'ng'iroqlari
- `bot/` – python-telegram-bot asosidagi bot jarayoni
- `frontend/` – statik HTML/CSS/JS
- `logs/` – kunlik aylanuvchi log fayllari

## Talablar

```
python >= 3.10
pip >= 23
```

## O'rnatish

```bash
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/macOS
pip install -r requirements.txt
```

## Environment

`.env` fayli namunasi:

```
BOT_TOKEN=123:ABC
ADMIN_ID=123456789
AI_API_KEY=sk-...
AI_PROVIDER=groq
DATABASE_URL=sqlite:///./channels.db
BACKEND_URL=http://localhost:8000
FRONTEND_ORIGIN=http://localhost:8000
```

## Ma'lumotlar bazasi

```bash
python -m backend.db  # yoki backend ishga tushganda avtomatik yaratiladi
```

## Ishga tushirish

```bash
# Backend
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# Bot
python bot/bot.py
```

Frontend fayllarini `frontend/` papkasidan ochish yoki FastAPI orqali `/frontend/...` URL bilan ko'rish mumkin.

## Deploy (Docker compose g'oyasi)

1. Backend servisi: uvicorn
2. Bot servisi: python bot/bot.py
3. DB: SQLite volume (`channels.db`)
4. Nginx (ixtiyoriy) – static va reverse proxy

## Qo'lda test senariylari

1. `.env` to'ldiriladi, backend va bot ishga tushiriladi.
2. Telegram bot kanalga admin sifatida qo'shiladi — `/api/channels` endpointida ko'rinishi kerak.
3. `frontend/generate.html` → kategoriya tanlab `Generate` tugmasi bosiladi, AI matn qaytishi kerak.
4. `Publish` (broadcast) → barcha kanallarga xabar ketadi; xato bo'lsa UI va backend loglarda ko'rinadi.
5. Kanal ruxsati olib tashlanadi → publish paytida xato qaytadi, kanal `blocked` bo'lib qoladi va adminga xabar yuboriladi.
6. `/api/history` va `/api/stats` endpointlari JSON qaytarishi tekshiriladi.

## Qo'shimcha imkoniyatlar

- Draftlarni saqlash va qayta ochish
- Post scheduling (kelajak vaqtiga yuborish)
- Ko'p tillilik (uz/en)
- AI nyuanslari uchun rate limit (1 daqiqada 1 ta so'rov)