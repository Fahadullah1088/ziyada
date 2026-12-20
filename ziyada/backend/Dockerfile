FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    ZIYADA_DATA_DIR=/tmp/ziyada

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY assets ./assets

EXPOSE 10000

CMD ["sh", "-c", "uvicorn ziyada.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
