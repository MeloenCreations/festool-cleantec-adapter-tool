# VacuumAdapter.com Home Worker (`vacuum-home-worker`)

Companion Docker service running on the local home Docker VM (`docker-home`). Connects outbound over HTTPS to `https://vacuumadapter.com` (no inbound port forwarding needed) and performs two jobs:

1. **Instant SMS order alerts via local MQTT (`sms-mqtt-bridge`):** Polls `GET /api/worker/orders` every 10 seconds and publishes a Dutch SMS payload (`sms/send`) for each newly paid order, waiting for confirmation on `sms/sent`. State is stored in `/data/worker_state.sqlite3` so restarts never send duplicate SMS alerts.
2. **Heavy / failed STL render offload:** Polls `GET /api/worker/render-jobs/next` for any paid order whose STL render failed on the live VPS (or stayed queued > 45 s), renders the `.scad` locally using `openscad-nightly --backend=manifold` (300 s timeout), saves a copy in `/data/rendered/`, and uploads the verified binary STL back to `POST /api/worker/render-jobs/{order_id}/upload` (where `cleantec` stamps the `ORD:<order_id>` watermark and marks it ready in `/admin`).

## Quick commands

```bash
# Build & start
docker compose up -d --build

# Send a test SMS via MQTT
docker exec vacuum-home-worker python3 worker.py --test-sms "Test vanaf vacuum-home-worker"

# Force local STL render + upload for a specific order
docker exec vacuum-home-worker python3 worker.py --force-render VAC-2026-0002

# Inspect logs
docker logs -f vacuum-home-worker
```
