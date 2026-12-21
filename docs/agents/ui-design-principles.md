# UI/UX Design Principles (De-Slopify Manual)

Every UI redesign, UI prototype, and customer-facing screen for the vacuum adapter configurator and shop must follow these anti-slop principles (grounded in Maya Brennan's *"How to de-slopify your designs"* and this repo's existing workshop-manual aesthetic).

## 1. Defaults are not design decisions
- Never ship first-draft generic AI templates. Treat initial layouts as sketches to critique and strip back.
- For UI exploration (`wayfinder:prototype` / UI branch), build structurally distinct variants (different layout, hierarchy, and primary affordance) — never three copies of the same card grid with swapped colours.

## 2. Strip AI clichés and decorative fluff
Explicitly forbid:
- Generic dark-mode + neon/purple-blue gradients, glowing borders, glassmorphism / frosted cards, floating blobs, or decorative badges ("AI-powered", "Popular!", gratuitous pills).
- Centered hero banners with oversized marketing slogans, three-column generic icon feature strips, or symmetrical SaaS card walls.
- Gratuitous animations, hover bounce, or micro-interactions that compete with measuring and configuring a real physical part.
- Placeholder fluff copy — every line must serve a concrete measurement, fit, price, or ordering decision.

## 3. Keep the grounded workshop-manual identity
Build on (or deliberately evolve) the existing tactile, physical-spec aesthetic already present in `web/page.template.html`:
- **Palette**: Warm paper (`#f3efe6`), off-white card (`#fffcf7`), crisp ink (`#1c1915`), muted pencil grey (`#5c564c`), hairline rules (`#d7d0c4`), workshop green accent (`#0e5c32` / `#0a4023`), and earthy warning/error red (`#8d2e24` on `#f8e8e4`). Keep the palette restrained and high-contrast.
- **Typography**: Purposeful, legible, non-default typefaces (avoid generic Inter-only SaaS defaults). Maintain clear hierarchy between headings, measurement readouts (`tabular-nums` for millimetre values and euro prices), labels, and field hints.
- **Visual craft & diagrams**: Prefer crisp technical cross-section SVGs, dimensioned caliper/measurement callouts, and real physical-part photos for the measuring guide over generic stock vectors or emoji icons. If icons are needed, use one consistent minimal stroke set (e.g., Lucide-style 1.5px stroke) sparingly.

## 4. Layout driven by the physical task
- Optimize for a customer holding a vernier caliper or tape measure next to a vacuum hose (often on a phone in a workshop or utility closet).
- Keep the cross-section preview and live price visible without hunting (including on mobile), and ensure tap targets (especially preset selectors) are at least 44 px tall.
- Show exact dimensions, inner/outer face semantics, print allowance, and price transparently — never hide price behind an email gate or multi-step marketing funnel.
- Make Dutch (default) and English switches effortless without breaking layout density when Dutch compound words are longer than English equivalents.
