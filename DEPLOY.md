# Деплой Sheber бота

## 1. Локально
export TELEGRAM_BOT_TOKEN=xxx
export WHATSAPP_PHONE=77001234567
pip install -r requirements.txt
python telegram_sheber_bot_v3.py

## 2. Railway.app (бесплатно)
1. Создай проект → Deploy from GitHub
2. Добавь переменные окружения:
   TELEGRAM_BOT_TOKEN=xxx
   WHATSAPP_PHONE=77001234567
3. Start Command: python telegram_sheber_bot_v3.py
4. Загрузи файлы: telegram_sheber_bot_v3.py, logo_sheber.png, requirements.txt

## 3. Render.com
- New Web Service → Python
- Build: pip install -r requirements.txt
- Start: python telegram_sheber_bot_v3.py
- Env vars как выше

## 4. Docker (опционально)
FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["python","telegram_sheber_bot_v3.py"]
