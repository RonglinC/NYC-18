FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY agent/ ./agent/
COPY frontend/ ./frontend/

EXPOSE 8080

CMD ["sh", "-c", "uvicorn frontend.server:app --host 0.0.0.0 --port ${PORT:-8080}"]
