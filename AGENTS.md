# Agent Instructions — Vacuum Adapter Shop

## Agent skills

### Issue tracker

GitHub Issues on `MeloenCreations/festool-cleantec-adapter-tool` via `gh` CLI (native sub-issues and blocking dependencies for wayfinder). See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context layout (`GLOSSARY.md` + `docs/adr/` at repo root, created lazily). See `docs/agents/domain.md`.

### UI/UX design manual

Non-AI-looking, de-slopified workshop-manual UI principles apply to every UI prototype and frontend screen. See `docs/agents/ui-design-principles.md`.

## Product guardrails (from the developer brief)

- Never publish a named connector until a physical fit test on the Bambu H2D has passed.
- Keep the personal-use STL download free and optional; never paywall the STL or gate live pricing behind email capture.
- English is the default language, Dutch is a switch (`?lang=nl`); keep both languages on every label, preset, error, and email.
- Always include the compatibility trademark disclaimer and the suction/dust-extraction-only use notice.
- Keep `scad/cleantec_adapter.scad` and `web/page.template.html` rebuilt into `index.html` via `python3 generate.py --build-page` when applicable, and keep `tests/test_adapter.py` passing.
