# Vacuum Adapter Shop (`apps.meloencreations.com/vacuum`)

Bilingual (**English default / Dutch switch**) configurator and direct-to-print shop for custom PETG 3D-printed vacuum hose adapters, while keeping personal-use STL and OpenSCAD downloads free and optional.

## Phase 1 Capabilities

- **Supported Ends (H2D fit-tested at `0.2 mm` print allowance)**:
  - **Festool CLEANTEC D27 Socket**: Female twist-lock socket (`36.2 mm` nominal bore) accepting a Festool D27 bayonet hose plug.
  - **Dyson V6 Tip**: Male tip (`34.1 mm` OD, `30.7 mm` retaining groove) for Dyson V6 / DC35 / DC45 / DC52 / DC58 / DC59 only.
  - **Sized Tube**: Inner (*slides over*) or outer (*slides in*) diameter in `0.1 mm` steps, `15–60 mm` engagement length, `2.0–4.0 mm` wall thickness (soft warning `< 2.4 mm`), `0.8 mm × 45°` mating-face lead-in chamfer (clamped to `wall_thickness / 3`), centered or flush edge alignment, `−90°` to `90°` bend, and optional stopper ridge.
- **12 Config-Driven Presets**: Stored in `presets.json` (Workshop, Household, Cordless) so measured defaults can be updated without code changes.
- **Live Pricing (incl. 21% BTW, no email gate)**:
  - `€16.95` straight adapter; `€21.95` with bend, flush edge, or stopper
  - `+€11.95` per extra identical adapter (quantity > 1)
  - Shipping per country in `shipping.json`: Netherlands `€6.95` (free from `€45.00` adapter subtotal), Belgium, Germany, France, and Luxembourg `€10.95`, and Austria, Denmark, Italy, Poland, Spain, and Sweden `€13.95` (free from `€75.00`), Ireland and Portugal `€14.95`, and the other 14 EU countries `€16.95` (free from `€100.00`), United Kingdom `€14.95` (free from `€100.00`), and United States `€24.95`. Countries marked `"paused": true` there keep their rate but cannot be ordered to; remove that line to open one
- **Mollie iDEAL | Wero Checkout & Async Production Rendering**:
  - Direct `httpx` Mollie Payments API v2 (`method: "ideal"`, atomic idempotent webhook + redirect fallback)
  - Restart-safe SQLite-backed render worker archiving `<order_id>.stl`, `<order_id>.scad`, and `<order_id>.json` under `DATA_DIR/orders/<order_id>/` using `openscad-nightly` (`--backend=manifold`)
  - Priority-isolated, rate-limited, content-hash-cached `POST /vacuum/api/stl` endpoint for free personal-use STL downloads
- **Discount & Gift Codes (`/vacuum/admin/discounts`)**:
  - Euro amount, percentage, or free shipping, each with an optional minimum order, number of uses, and last valid day
  - One code per order, entered at checkout and re-checked by `POST /vacuum/api/orders`; an open payment reserves a limited code for up to 60 minutes
  - An order discounted to `€0` skips Mollie and goes straight to production
- **Workshop Operations (`/vacuum/admin`)**:
  - Env-authenticated order dashboard, Production File downloads, "Open in configurator" URL links, printable packing slips (`@media print`), bilingual NL/EN confirmation & posted emails (Resend + SMTP fallback), and linked `-R1` reprint creation (`€0` fit error / `€9.95 + shipping` customer measurement error).

## Local Development

Rebuild the standalone page after editing `scad/cleantec_adapter.scad`, `presets.json`, or `web/page.template.html`:

```bash
python3 generate.py --build-page
```

Run the FastAPI shop locally:

```bash
cp .env.example .env
# Edit .env with your MOLLIE_API_KEY (test_...) and ADMIN_PASSWORD_HASH
uvicorn shop.app:app --reload --port 8000
# Open http://127.0.0.1:8000/vacuum/
```

Generate a SHA-256 password hash for `ADMIN_PASSWORD_HASH`:

```bash
python3 -c 'import hashlib, getpass; print("sha256:" + hashlib.sha256(getpass.getpass().encode()).hexdigest())'
```

Regenerate measuring-guide photos with Nano Banana 3 (optional; images live in `static/guide/`):

```bash
NANO_BANANA_API_KEY="..." python3 scripts/generate_guide_images.py --overwrite
```

## Production Deployment (Docker)

```bash
cp .env.example .env
# Fill MOLLIE_API_KEY (live_...), PUBLIC_BASE_URL=https://apps.meloencreations.com,
# ADMIN_PASSWORD_HASH, RESEND_API_KEY, SHOP_KVK, SHOP_BTW_ID
docker compose up -d --build
```

### Reverse Proxy (`apps.meloencreations.com/vacuum`)

Example Caddyfile block:

```caddy
apps.meloencreations.com {
    handle /vacuum* {
        reverse_proxy 127.0.0.1:8000
    }
}
```

### Daily SQLite & Production File Backup (cron)

Run a safe online SQLite snapshot daily alongside archiving `data/orders/`:

```cron
15 3 * * * sqlite3 /srv/vacuum-shop/data/vacuum_shop.sqlite3 ".backup '/srv/backups/vacuum_shop-$(date +\%F).sqlite3'"
```

### Linking from `meloencreations.com`

```html
<a href="https://apps.meloencreations.com/vacuum">
  Stofzuigeradapter op maat configureren (PETG of gratis STL)
</a>
```

## Command Line & OpenSCAD

```bash
python3 generate.py --diameter 32 --measurement inner --length 30 --thickness 3 --optimize-print -o adapter.scad
python3 generate.py --top dyson --diameter 32 --measurement inner --optimize-print -o adapter.stl
```

### Language

The dropdown in the header lists the languages in `shop/language_menu.py`, with their flags in `static/flags/`; another language also needs its own texts. Pages are English unless the URL has `?lang=nl`; the browser language is not used. In `web/page.template.html`, write visible markup text as `[[Dutch||English]]` so the first HTML is already in the right language, and keep it in step with `COPY` in the page script.

## Running Tests

```bash
python3 -m unittest tests.test_domain tests.test_shop_api tests.test_adapter.GenerateTests -v
```

*(Note: `tests.test_adapter.RenderTests` additionally requires `openscad` and `numpy`, available in the Docker image.)*

## Trademark & Safety Notice

Compatible part. Not an official Festool, Dyson, Miele, Numatic, Kärcher, Bosch, Makita, Philips, or Shark product.
Suction and dust extraction only. Not compressed air, gas, drinking water, or hot exhaust.
