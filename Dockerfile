FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-calc fonts-dejavu fonts-noto-core fonts-noto-ui-core fonts-noto-naskh-arabic 2>/dev/null || apt-get install -y --no-install-recommends libreoffice-calc fonts-dejavu; rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn
COPY . .
ENV HOST=0.0.0.0 PORT=8080 TUWAIQ_DATA=/data
EXPOSE 8080
CMD ["sh","-c","gunicorn -w 1 --threads 8 -b 0.0.0.0:${PORT} app:app"]
