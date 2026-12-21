FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    QT_QPA_PLATFORM=offscreen \
    BASE_PATH=/vacuum \
    DATA_DIR=/data \
    OPENSCAD_BINARY=openscad-nightly

# Install OpenSCAD nightly (Manifold backend, ~10x-100x faster than Debian 2021.01 CGAL; see ADR-0001)
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      gnupg \
      sqlite3 \
    && curl -fsSL https://download.opensuse.org/repositories/home:/t-paul/Debian_12/Release.key \
       | gpg --dearmor -o /usr/share/keyrings/openscad-nightly.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/openscad-nightly.gpg] https://download.opensuse.org/repositories/home:/t-paul/Debian_12/ /" \
       > /etc/apt/sources.list.d/openscad-nightly.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends openscad-nightly \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN python3 generate.py --build-page && mkdir -p /data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import os, urllib.request; bp=os.environ.get('BASE_PATH','/vacuum').rstrip('/'); urllib.request.urlopen(f'http://127.0.0.1:8000{bp}/health', timeout=4)"

CMD ["uvicorn", "shop.app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
