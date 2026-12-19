FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY static ./static

# Railway mounts the volume here so decisions.json survives deploys
ENV DATA_DIR=/data
EXPOSE 8080
