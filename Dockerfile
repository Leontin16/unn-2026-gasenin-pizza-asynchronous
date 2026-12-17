FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot/ bot/

ENV TELEGRAM_BASE_URL=https://api.telegram.org
CMD ["python", "-m", "bot"]
