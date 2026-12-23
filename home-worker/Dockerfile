FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    QT_QPA_PLATFORM=offscreen \
    OPENSCAD_BINARY=openscad-nightly \
    DATA_DIR=/data

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      gnupg \
    && curl -fsSL https://download.opensuse.org/repositories/home:/t-paul/Debian_12/Release.key \
       | gpg --dearmor -o /usr/share/keyrings/openscad-nightly.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/openscad-nightly.gpg] https://download.opensuse.org/repositories/home:/t-paul/Debian_12/ /" \
       > /etc/apt/sources.list.d/openscad-nightly.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends openscad-nightly \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --home-dir /tmp --shell /usr/sbin/nologin worker

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY worker.py .
RUN mkdir -p /data/rendered && chown -R 10001:10001 /app /data

USER 10001

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python3 -c "import time; from pathlib import Path; p=Path('/data/heartbeat'); assert p.exists() and time.time()-float(p.read_text()) < 120"

CMD ["python3", "worker.py"]
