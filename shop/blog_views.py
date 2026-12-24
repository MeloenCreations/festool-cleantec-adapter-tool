"""Server-rendered bilingual (NL / EN) editorial blog views, sitemap.xml, and robots.txt."""

from __future__ import annotations

import html
import json
from typing import Any

from shop import blog_data, consent, domain
from shop.config import Settings

BLOG_STYLE = """
  :root {
    --ink: #131b23; --ink-soft: #2c3947; --muted: #526170; --line: #d8e0e8;
    --paper: #f2f5f8; --card: #ffffff; --well: #f7f9fb;
    --slate: #16202a; --cobalt: #1d5fd6; --cobalt-dark: #154ab0; --cobalt-wash: #ebf2fe;
    --emerald: #0f7a52; --emerald-wash: #e8f6f0; --mint: #4ee6ae;
  }
  * { box-sizing: border-box; }
  html, body { max-width: 100%; overflow-x: hidden; }
  body {
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 16px/1.68 "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  a { color: var(--cobalt); text-decoration: none; }
  a:hover { text-decoration: underline; }

  .topbar {
    background: var(--slate);
    color: #f8fafc;
    border-bottom: 2px solid var(--mint);
  }
  .topbar-inner {
    max-width: 1040px;
    margin: 0 auto;
    padding: 14px 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 11px;
    color: #f8fafc;
    text-decoration: none;
  }
  .brand:hover { text-decoration: none; }
  .brand-logo {
    width: 34px;
    height: 34px;
    border-radius: 8px;
    border: 1px solid #2a3948;
    display: block;
    flex: none;
  }
  .brand-name { font-weight: 800; font-size: 16px; letter-spacing: -0.02em; display: block; line-height: 1.15; }
  .brand-sub { font-size: 12px; color: #9eb0c2; display: block; margin-top: 2px; }
  .top-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .nav-link {
    display: inline-flex;
    align-items: center;
    padding: 7px 12px;
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,0.2);
    color: #e2e8f0;
    font-weight: 600;
    font-size: 13px;
    text-decoration: none;
  }
  .nav-link:hover { background: rgba(255,255,255,0.08); text-decoration: none; }
  .nav-link.active { background: var(--mint); border-color: var(--mint); color: #0c261d; font-weight: 700; }
  .lang-links {
    display: inline-flex;
    border: 1px solid rgba(255,255,255,0.22);
    border-radius: 8px;
    overflow: hidden;
  }
  .lang-links a {
    padding: 7px 10px;
    font-size: 12px;
    font-weight: 700;
    color: #cbd5e1;
    text-decoration: none;
  }
  .lang-links a.active { background: var(--cobalt); color: #fff; }

  main { max-width: 1040px; margin: 0 auto; padding: 28px 20px 72px; }

  /* Blog index */
  .hero {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 26px 28px;
    margin-bottom: 22px;
  }
  .eyebrow {
    font: 700 11.5px/1.2 "IBM Plex Mono", ui-monospace, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--emerald);
    margin-bottom: 8px;
  }
  .hero h1 {
    margin: 0 0 8px;
    font-size: clamp(24px, 3.5vw, 32px);
    line-height: 1.18;
    letter-spacing: -0.025em;
    color: var(--slate);
  }
  .hero p { margin: 0; max-width: 64ch; color: var(--muted); font-size: 16px; }
  .cat-bar { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
  .cat-pill {
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid var(--line);
    background: var(--well);
    color: var(--ink);
    font-size: 13px;
    font-weight: 600;
    text-decoration: none;
  }
  .cat-pill:hover { border-color: var(--cobalt); text-decoration: none; }
  .cat-pill.active { background: var(--slate); border-color: var(--slate); color: #fff; }

  .post-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 18px;
  }
  .post-card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    transition: border-color 0.15s ease, transform 0.15s ease;
  }
  .post-card:hover { border-color: var(--cobalt); transform: translateY(-2px); }
  .post-card-img-wrap { aspect-ratio: 16 / 9; background: #e8edf2; overflow: hidden; display: block; }
  .post-card-img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .post-card-body { padding: 18px 20px 20px; display: flex; flex-direction: column; flex: 1; }
  .meta-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: 12.5px;
    color: var(--muted);
    margin-bottom: 8px;
  }
  .cat-badge {
    display: inline-block;
    padding: 3px 8px;
    border-radius: 5px;
    background: var(--emerald-wash);
    color: var(--emerald);
    font: 700 11px/1.2 "IBM Plex Mono", ui-monospace, monospace;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }
  .post-card h2 {
    margin: 0 0 8px;
    font-size: 19px;
    line-height: 1.28;
    letter-spacing: -0.018em;
    color: var(--slate);
  }
  .post-card h2 a { color: var(--slate); text-decoration: none; }
  .post-card h2 a:hover { color: var(--cobalt); }
  .post-card p { margin: 0 0 14px; font-size: 14.5px; color: var(--muted); line-height: 1.55; flex: 1; }
  .read-more { font-size: 14px; font-weight: 700; color: var(--cobalt); }

  /* Article detail */
  .article-shell {
    max-width: 820px;
    margin: 0 auto;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    overflow: hidden;
  }
  .article-head { padding: 26px 32px 20px; }
  .breadcrumb { font-size: 13px; color: var(--muted); margin-bottom: 12px; }
  .breadcrumb a { color: var(--muted); font-weight: 600; }
  .breadcrumb a:hover { color: var(--cobalt); }
  .article-head h1 {
    margin: 0 0 12px;
    font-size: clamp(24px, 3.6vw, 34px);
    line-height: 1.18;
    letter-spacing: -0.028em;
    color: var(--slate);
  }
  .article-lead { margin: 0 0 14px; font-size: 17px; line-height: 1.58; color: var(--muted); }
  .article-figure { margin: 0; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); background: #edf1f5; }
  .article-figure img { width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
  .article-figure figcaption {
    padding: 9px 32px;
    font-size: 12.5px;
    color: var(--muted);
    background: var(--well);
  }
  .article-prose { padding: 26px 32px 32px; font-size: 16.5px; line-height: 1.72; color: var(--ink-soft); }
  .article-prose > * { max-width: 68ch; }
  .article-prose h2 {
    margin: 30px 0 10px;
    font-size: 21px;
    line-height: 1.25;
    letter-spacing: -0.018em;
    color: var(--slate);
  }
  .article-prose h2:first-child { margin-top: 0; }
  .article-prose p { margin: 0 0 15px; }
  .article-prose ul { margin: 0 0 16px; padding-left: 22px; }
  .article-prose li + li { margin-top: 7px; }
  .table-wrap { max-width: 100%; overflow-x: auto; margin: 18px 0 22px; border: 1px solid var(--line); border-radius: 10px; }
  .spec-table { width: 100%; border-collapse: collapse; font-size: 14px; line-height: 1.48; min-width: 520px; }
  .spec-table th, .spec-table td { padding: 10px 12px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
  .spec-table thead th { background: var(--slate); color: #f8fafc; font-size: 12.5px; font-weight: 700; letter-spacing: 0.02em; }
  .spec-table tbody tr:nth-child(even) td { background: var(--well); }
  .spec-table tbody tr:last-child td { border-bottom: 0; }
  .note-box {
    margin: 22px 0;
    padding: 15px 18px;
    border-radius: 10px;
    background: var(--emerald-wash);
    border-left: 4px solid var(--emerald);
    color: #134030;
    font-size: 15px;
    line-height: 1.6;
  }

  .cta-banner {
    margin-top: 28px;
    padding: 20px 22px;
    border-radius: 12px;
    background: var(--slate);
    color: #f8fafc;
    border-left: 4px solid var(--mint);
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    flex-wrap: wrap;
    max-width: 100% !important;
  }
  .cta-banner h3 { margin: 0 0 4px; font-size: 17px; color: #fff; }
  .cta-banner p { margin: 0; font-size: 14px; color: #cbd5e1; max-width: 52ch; }
  .btn-cta {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    max-width: 100%;
    padding: 11px 16px;
    border-radius: 9px;
    background: var(--cobalt);
    color: #fff;
    font-weight: 700;
    font-size: 14px;
    line-height: 1.3;
    text-decoration: none;
    white-space: nowrap;
  }
  .btn-cta:hover { background: var(--cobalt-dark); text-decoration: none; }

  .related-section { max-width: 820px; margin: 28px auto 0; }
  .related-section h2 { margin: 0 0 12px; font-size: 18px; color: var(--slate); }
  .related-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
  .related-card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 11px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    text-decoration: none;
    color: var(--ink);
  }
  .related-card:hover { border-color: var(--cobalt); text-decoration: none; }
  .related-card img { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; display: block; }
  .related-card-body { padding: 12px 13px; }
  .related-card-title { font-size: 14px; font-weight: 700; line-height: 1.3; color: var(--slate); margin-top: 5px; }

  footer {
    max-width: 1040px;
    margin: 34px auto 0;
    padding-top: 18px;
    border-top: 1px solid var(--line);
    font-size: 13px;
    color: var(--muted);
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
  }
  .footer-links { display: flex; flex-wrap: wrap; gap: 14px; }

  @media (max-width: 760px) {
    .topbar-inner { padding: 10px 14px; gap: 8px; }
    .brand-logo { width: 30px; height: 30px; }
    .brand-name { font-size: 15px; }
    .brand-sub { display: none; }
    .top-actions { width: 100%; justify-content: space-between; gap: 6px; }
    .nav-link { padding: 6px 10px; font-size: 12.5px; }
    .lang-links a { padding: 6px 9px; font-size: 11.5px; }

    main { padding: 14px 12px 52px; }
    main.is-article { padding: 0 0 52px; }
    .hero { padding: 18px 16px; border-radius: 12px; margin-bottom: 14px; }
    .hero p { font-size: 14.5px; }
    .cat-bar { flex-wrap: nowrap; overflow-x: auto; padding-bottom: 4px; -webkit-overflow-scrolling: touch; gap: 6px; }
    .cat-pill { flex: none; white-space: nowrap; font-size: 12.5px; padding: 6px 11px; }

    .post-grid { grid-template-columns: 1fr; gap: 14px; }
    .post-card-body { padding: 15px 16px 17px; }
    .post-card h2 { font-size: 17.5px; }

    .article-shell { border-radius: 0; border-left: 0; border-right: 0; border-top: 0; }
    .article-head { padding: 18px 16px 14px; }
    .article-head h1 { font-size: 23px; line-height: 1.22; }
    .article-lead { font-size: 15.5px; margin-bottom: 8px; }
    .article-figure figcaption { padding: 8px 16px; font-size: 12px; }
    .article-prose { padding: 18px 16px 24px; font-size: 15.5px; line-height: 1.66; }
    .article-prose h2 { font-size: 19px; margin-top: 24px; }
    .table-wrap { margin: 14px -2px 18px; -webkit-overflow-scrolling: touch; }
    .spec-table { min-width: 440px; font-size: 13px; }
    .spec-table th, .spec-table td { padding: 8px 10px; }
    .note-box { padding: 13px 14px; font-size: 14.5px; margin: 18px 0; }

    .cta-banner { padding: 16px; gap: 12px; margin-top: 22px; flex-direction: column; align-items: stretch; }
    .cta-banner h3 { font-size: 16px; }
    .cta-banner p { font-size: 13.5px; }
    .btn-cta { width: 100%; white-space: normal; padding: 12px 14px; font-size: 14px; }

    .related-section { padding: 0 16px; margin-top: 22px; }
    .related-grid { grid-template-columns: 1fr; gap: 10px; }
    .related-card { display: grid; grid-template-columns: 112px 1fr; align-items: stretch; }
    .related-card img { width: 100%; height: 100%; min-height: 82px; aspect-ratio: auto; }
    .related-card-body { padding: 10px 12px; display: flex; flex-direction: column; justify-content: center; }
    .related-card-title { font-size: 13.5px; margin-top: 4px; }

    main.is-article footer { padding: 18px 16px 0; margin-top: 26px; }
  }
"""


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _norm_lang(raw: str | None) -> str:
    return "en" if (raw or "").strip().lower() == "en" else "nl"


def _wrap_tables(html_body: str) -> str:
    return html_body.replace('<table class="spec-table">', '<div class="table-wrap"><table class="spec-table">').replace(
        "</table>", "</table></div>"
    )


def _render_blog_shell(
    *,
    settings: Settings,
    lang: str,
    title: str,
    meta_description: str,
    path_without_query: str,
    og_image_path: str,
    og_image_alt: str = "vacuumadapter.com",
    og_type: str,
    body_html: str,
    json_ld: dict[str, Any] | None = None,
    published_at: str | None = None,
    updated_at: str | None = None,
) -> str:
    base = settings.external_path_prefix
    canonical_url = settings.absolute_url(f"{path_without_query}?lang={lang}")
    nl_url = settings.absolute_url(f"{path_without_query}?lang=nl")
    en_url = settings.absolute_url(f"{path_without_query}?lang=en")
    og_img_url = settings.absolute_url(og_image_path)
    ld_script = ""
    if json_ld is not None:
        safe_ld = json.dumps(json_ld, ensure_ascii=False).replace("<", "\\u003c")
        ld_script = f'<script type="application/ld+json">{safe_ld}</script>'
    article_meta = ""
    if og_type == "article" and published_at:
        article_meta = (
            f'\n  <meta property="article:published_time" content="{_esc(published_at)}">'
            f'\n  <meta property="article:modified_time" content="{_esc(updated_at or published_at)}">'
        )

    legal = domain.LEGAL_COPY[lang]
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#16202a">
  <title>{_esc(title)} — vacuumadapter.com</title>
  <meta name="description" content="{_esc(meta_description)}">
  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
  <link rel="canonical" href="{_esc(canonical_url)}">
  <link rel="alternate" hreflang="nl" href="{_esc(nl_url)}">
  <link rel="alternate" hreflang="en" href="{_esc(en_url)}">
  <link rel="alternate" hreflang="x-default" href="{_esc(nl_url)}">
  <meta property="og:type" content="{_esc(og_type)}">
  <meta property="og:site_name" content="vacuumadapter.com">
  <meta property="og:title" content="{_esc(title)}">
  <meta property="og:description" content="{_esc(meta_description)}">
  <meta property="og:url" content="{_esc(canonical_url)}">
  <meta property="og:image" content="{_esc(og_img_url)}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="675">
  <meta property="og:image:alt" content="{_esc(og_image_alt)}">
  <meta property="og:locale" content="{"en_US" if lang == "en" else "nl_NL"}">
  <meta property="og:locale:alternate" content="{"nl_NL" if lang == "en" else "en_US"}">{article_meta}
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{_esc(title)}">
  <meta name="twitter:description" content="{_esc(meta_description)}">
  <meta name="twitter:image" content="{_esc(og_img_url)}">
  <link rel="icon" type="image/svg+xml" href="{_esc(base)}/static/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="{_esc(base)}/static/favicon-32x32.png">
  <link rel="icon" href="{_esc(base)}/favicon.ico" sizes="any">
  <link rel="apple-touch-icon" sizes="180x180" href="{_esc(base)}/apple-touch-icon.png">
  {ld_script}
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>{BLOG_STYLE}</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="{_esc(base)}/?lang={lang}">
        <img class="brand-logo" src="{_esc(base)}/apple-touch-icon.png" width="34" height="34" alt="vacuumadapter.com">
        <span>
          <span class="brand-name">vacuumadapter.com</span>
          <span class="brand-sub">by Meloen Creations</span>
        </span>
      </a>
      <div class="top-actions">
        <a class="nav-link" href="{_esc(base)}/?lang={lang}">{"Configurator" if lang == "nl" else "Configurator"}</a>
        <a class="nav-link" href="{_esc(base)}/adapters?lang={lang}">{"Alle adapters" if lang == "nl" else "All adapters"}</a>
        <a class="nav-link active" href="{_esc(base)}/blog?lang={lang}">{"Kennisbank" if lang == "nl" else "Blog"}</a>
        <a class="nav-link" href="{_esc(base)}/contact?lang={lang}">Contact</a>
        <div class="lang-links" aria-label="Language">
          <a href="{_esc(base)}{_esc(path_without_query)}?lang=nl" class="{"active" if lang == "nl" else ""}">NL</a>
          <a href="{_esc(base)}{_esc(path_without_query)}?lang=en" class="{"active" if lang == "en" else ""}">EN</a>
        </div>
      </div>
    </div>
  </header>

  <main class="{"is-article" if og_type == "article" else ""}">
    {body_html}
    <footer>
      <div>
        <strong>{_esc(settings.shop_company_name)}</strong> ({_esc(settings.shop_owner_name)}) · {_esc(settings.shop_address)} · KvK {_esc(settings.shop_kvk)}<br>
        <span>{_esc(legal['trademark'])}</span>
      </div>
      <div class="footer-links">
        <a href="{_esc(base)}/?lang={lang}">Configurator</a>
        <a href="{_esc(base)}/adapters?lang={lang}">{"Alle adapters" if lang == "nl" else "All adapters"}</a>
        <a href="{_esc(base)}/blog?lang={lang}">{"Kennisbank" if lang == "nl" else "Blog"}</a>
        <a href="{_esc(base)}/contact?lang={lang}">Contact</a>
        <a href="{_esc(base)}/voorwaarden?lang={lang}">{"Voorwaarden" if lang == "nl" else "Terms"}</a>
        <a href="{_esc(base)}/retour-en-pasgarantie?lang={lang}">{"Retour & pasgarantie" if lang == "nl" else "Returns"}</a>
        <a href="{_esc(base)}/privacy?lang={lang}">Privacy</a>
        <a href="#cookie-settings" onclick="window.openCookieSettings&&window.openCookieSettings();return false;">{"Cookie-instellingen" if lang == "nl" else "Cookie settings"}</a>
      </div>
    </footer>
  </main>
  {consent.render_consent_widget(base_prefix=base, lang=lang)}
</body>
</html>"""


def render_blog_index(settings: Settings, raw_lang: str | None = "nl", category: str = "") -> str:
    lang = _norm_lang(raw_lang)
    base = settings.external_path_prefix
    posts = blog_data.list_posts()

    categories = []
    for p in posts:
        cat = p[lang]["category"]
        if cat not in categories:
            categories.append(cat)

    filtered = [p for p in posts if not category or p[lang]["category"] == category]
    if not filtered:
        filtered = posts

    cat_pills = [
        f'<a class="cat-pill {"active" if not category else ""}" href="{_esc(base)}/blog?lang={lang}">{"Alle artikelen" if lang == "nl" else "All articles"}</a>'
    ]
    for cat in categories:
        active = "active" if cat == category else ""
        cat_pills.append(
            f'<a class="cat-pill {active}" href="{_esc(base)}/blog?lang={lang}&amp;cat={_esc(cat)}">{_esc(cat)}</a>'
        )

    cards_html = []
    for p in filtered:
        loc = p[lang]
        href = f"{base}/blog/{p['slug']}?lang={lang}"
        cards_html.append(f"""
          <article class="post-card">
            <a class="post-card-img-wrap" href="{_esc(href)}">
              <img class="post-card-img" src="{_esc(base)}{_esc(p['image'])}" alt="{_esc(loc['image_alt'])}" width="1200" height="675" loading="lazy">
            </a>
            <div class="post-card-body">
              <div class="meta-row">
                <span class="cat-badge">{_esc(loc['category'])}</span>
                <span>{_esc(loc['read_time'])}</span>
                <span>·</span>
                <time datetime="{_esc(p['published_at'])}">{_esc(p['published_at'])}</time>
              </div>
              <h2><a href="{_esc(href)}">{_esc(loc['title'])}</a></h2>
              <p>{_esc(loc['excerpt'])}</p>
              <a class="read-more" href="{_esc(href)}">{"Lees artikel →" if lang == "nl" else "Read article →"}</a>
            </div>
          </article>
        """)

    if lang == "en":
        title = "Vacuum Cleaners, Filters, Bags & Hose Adapters — Practical Guides"
        meta_desc = "Plain-language technical articles on vacuum cleaner bags, EN 1822 HEPA filters, hose diameters (32 mm, 35 mm, D27), and workshop dust extraction."
        eyebrow = "Workshop Knowledge Base"
        h1 = "Practical guides on vacuum cleaners, filters, bags, and hose sizing"
        intro = "Straightforward technical notes from the workshop on dust bags, HEPA ratings, hose diameters, and connecting power tools without losing suction."
        cta_h = "Looking for an adapter that actually fits your vacuum or sander?"
        cta_p = "Pick a tested preset or type your own caliper readings to 0.1 mm. Made to spec in tough PETG."
        cta_b = "Open adapter configurator →"
    else:
        title = "Kennisbank: stofzuigerzakken, HEPA-filters, slangmaten & stofafzuiging"
        meta_desc = "Praktische, eerlijke uitleg over stofzuigerzakken (papier vs microvezel), HEPA-filters (E12, H13, H14), slangdiameters (32 mm, 35 mm, D27) en bouwstofzuigers."
        eyebrow = "Kennisbank & Praktijkgidsen"
        h1 = "Eerlijke uitleg over stofzuigers, zakken, HEPA-filters en slangmaten"
        intro = "Praktische artikelen zonder verkooppraatjes over stofzuigerzakken, EN 1822 HEPA-klassen, aansluitdiameters en stofafzuiging bij gereedschap."
        cta_h = "Zoek je een stofzuigeradapter die wél zonder speling past?"
        cta_p = "Kies een bekend startpunt of vul je eigen schuifmaatwaarden tot op 0,1 mm in. Professioneel op maat gemaakt in slagvast PETG."
        cta_b = "Open de configurator →"

    body_html = f"""
      <section class="hero">
        <div class="eyebrow">{_esc(eyebrow)}</div>
        <h1>{_esc(h1)}</h1>
        <p>{_esc(intro)}</p>
        <nav class="cat-bar" aria-label="Categories">{"".join(cat_pills)}</nav>
      </section>
      <section class="post-grid">{"".join(cards_html)}</section>
      <div class="cta-banner">
        <div>
          <h3>{_esc(cta_h)}</h3>
          <p>{_esc(cta_p)}</p>
        </div>
        <a class="btn-cta" href="{_esc(base)}/?lang={lang}">{_esc(cta_b)}</a>
      </div>
    """

    json_ld = {
        "@context": "https://schema.org",
        "@type": "Blog",
        "name": title,
        "description": meta_desc,
        "inLanguage": lang,
        "url": settings.absolute_url(f"/blog?lang={lang}"),
        "publisher": {"@type": "Organization", "name": settings.shop_company_name},
    }
    return _render_blog_shell(
        settings=settings,
        lang=lang,
        title=title,
        meta_description=meta_desc,
        path_without_query="/blog",
        og_image_path=posts[0]["image"],
        og_type="website",
        body_html=body_html,
        json_ld=json_ld,
    )


def render_blog_post(post: dict[str, Any], settings: Settings, raw_lang: str | None = "nl") -> str:
    lang = _norm_lang(raw_lang)
    base = settings.external_path_prefix
    loc = post[lang]
    slug = post["slug"]
    cta_href = f"{base}/?preset={post['cta_preset']}&lang={lang}"

    related = [p for p in blog_data.list_posts() if p["slug"] != slug][:3]
    related_cards = []
    for rp in related:
        rloc = rp[lang]
        rhref = f"{base}/blog/{rp['slug']}?lang={lang}"
        related_cards.append(f"""
          <a class="related-card" href="{_esc(rhref)}">
            <img src="{_esc(base)}{_esc(rp['image'])}" alt="{_esc(rloc['image_alt'])}" width="1200" height="675" loading="lazy">
            <div class="related-card-body">
              <span class="cat-badge">{_esc(rloc['category'])}</span>
              <div class="related-card-title">{_esc(rloc['title'])}</div>
            </div>
          </a>
        """)

    body_html = f"""
      <article class="article-shell">
        <header class="article-head">
          <div class="breadcrumb">
            <a href="{_esc(base)}/?lang={lang}">Home</a> &nbsp;/&nbsp;
            <a href="{_esc(base)}/blog?lang={lang}">{"Kennisbank" if lang == "nl" else "Blog"}</a> &nbsp;/&nbsp;
            <span>{_esc(loc['category'])}</span>
          </div>
          <div class="meta-row">
            <span class="cat-badge">{_esc(loc['category'])}</span>
            <span>{_esc(loc['read_time'])}</span>
            <span>·</span>
            <time datetime="{_esc(post['published_at'])}">{_esc(post['published_at'])}</time>
            <span>·</span>
            <span>{_esc(post['author'])}</span>
          </div>
          <h1>{_esc(loc['title'])}</h1>
          <p class="article-lead">{_esc(loc['excerpt'])}</p>
        </header>

        <figure class="article-figure">
          <img src="{_esc(base)}{_esc(post['image'])}" alt="{_esc(loc['image_alt'])}" width="1200" height="675">
          <figcaption>{_esc(loc['image_alt'])}</figcaption>
        </figure>

        <div class="article-prose">
          {_wrap_tables(loc['body_html'])}

          <div class="cta-banner">
            <div>
              <h3>{_esc(loc['cta_title'])}</h3>
              <p>{_esc(loc['cta_text'])}</p>
            </div>
            <a class="btn-cta" href="{_esc(cta_href)}">{_esc(loc['cta_button'])} →</a>
          </div>
        </div>
      </article>

      <section class="related-section">
        <h2>{"Meer in de kennisbank" if lang == "nl" else "More from the knowledge base"}</h2>
        <div class="related-grid">{"".join(related_cards)}</div>
      </section>
    """

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BlogPosting",
                "headline": loc["title"],
                "description": loc["meta_description"],
                "image": [settings.absolute_url(post["image"])],
                "datePublished": post["published_at"],
                "dateModified": post["updated_at"],
                "inLanguage": lang,
                "author": {"@type": "Person", "name": post["author"]},
                "publisher": {
                    "@type": "Organization",
                    "name": settings.shop_company_name,
                    "logo": {"@type": "ImageObject", "url": settings.absolute_url("/apple-touch-icon.png")},
                },
                "mainEntityOfPage": settings.absolute_url(f"/blog/{slug}?lang={lang}"),
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": settings.absolute_url("/" if lang == "nl" else "/?lang=en")},
                    {"@type": "ListItem", "position": 2, "name": "Kennisbank" if lang == "nl" else "Blog", "item": settings.absolute_url(f"/blog?lang={lang}")},
                    {"@type": "ListItem", "position": 3, "name": loc["title"], "item": settings.absolute_url(f"/blog/{slug}?lang={lang}")},
                ],
            },
        ],
    }
    return _render_blog_shell(
        settings=settings,
        lang=lang,
        title=loc["title"],
        meta_description=loc["meta_description"],
        path_without_query=f"/blog/{slug}",
        og_image_path=post["image"],
        og_image_alt=loc["image_alt"],
        og_type="article",
        body_html=body_html,
        json_ld=json_ld,
        published_at=post["published_at"],
        updated_at=post["updated_at"],
    )


def render_robots_txt(settings: Settings) -> str:
    sitemap_url = settings.absolute_url("/sitemap.xml")
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /api/\n"
        "Disallow: /orders/\n"
        f"Sitemap: {sitemap_url}\n"
    )


def render_sitemap_xml(settings: Settings) -> str:
    entries: list[str] = []

    def add_bilingual(nl_path: str, en_path: str, lastmod: str, freq: str, priority: str) -> None:
        nl_loc = _esc(settings.absolute_url(nl_path))
        en_loc = _esc(settings.absolute_url(en_path))
        for loc in (nl_loc, en_loc):
            entries.append(
                f"  <url>\n"
                f"    <loc>{loc}</loc>\n"
                f"    <lastmod>{_esc(lastmod)}</lastmod>\n"
                f"    <changefreq>{freq}</changefreq>\n"
                f"    <priority>{priority}</priority>\n"
                f'    <xhtml:link rel="alternate" hreflang="nl" href="{nl_loc}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="en" href="{en_loc}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="x-default" href="{nl_loc}"/>\n'
                f"  </url>"
            )

    add_bilingual("/", "/?lang=en", "2026-12-24", "weekly", "1.0")
    add_bilingual("/adapters?lang=nl", "/adapters?lang=en", "2026-12-24", "weekly", "0.9")
    add_bilingual("/blog?lang=nl", "/blog?lang=en", "2026-12-24", "weekly", "0.9")
    for p in blog_data.list_posts():
        add_bilingual(
            f"/blog/{p['slug']}?lang=nl",
            f"/blog/{p['slug']}?lang=en",
            p["updated_at"],
            "monthly",
            "0.8",
        )
    for path in ("/contact", "/voorwaarden", "/retour-en-pasgarantie", "/privacy"):
        add_bilingual(f"{path}?lang=nl", f"{path}?lang=en", "2026-12-24", "monthly", "0.5")

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )
