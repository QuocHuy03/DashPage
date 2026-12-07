FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Ho_Chi_Minh

WORKDIR /app

# Cai dependency truoc, copy code sau -> doi code khong phai cai lai thu vien.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir psycopg2-binary

COPY . .

# Chay migration roi moi phuc vu: container moi luon dung schema moi nhat.
CMD alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000
