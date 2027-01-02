"""The header's language dropdown, shared by the homepage template and every other public page."""

from __future__ import annotations

import html
from typing import Callable, NamedTuple


class Language(NamedTuple):
    code: str
    name: str  # in the language itself
    flag: str  # file name in static/flags
    label: str  # the word "Language" in the language itself


LANGUAGES = (
    Language("en", "English", "gb.svg", "Language"),
    Language("nl", "Nederlands", "nl.svg", "Taal"),
)

CSS = """
  .lang-menu { position: relative; flex: none; font-weight: 500; }
  .lang-menu summary {
    list-style: none;
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    cursor: pointer;
    user-select: none;
  }
  .lang-menu summary::-webkit-details-marker { display: none; }
  .lang-menu summary:hover { color: var(--orange-text); }
  .lang-menu summary::after {
    content: "";
    width: 7px;
    height: 7px;
    margin: -4px 2px 0 1px;
    border: solid currentColor;
    border-width: 0 2px 2px 0;
    transform: rotate(45deg);
  }
  .lang-menu[open] summary::after { margin-top: 4px; transform: rotate(225deg); }
  .lang-menu img { display: block; flex: none; width: 24px; height: 16px; outline: 1px solid var(--tile-line); }
  .lang-menu-list {
    position: absolute;
    right: 0;
    top: calc(100% + 4px);
    z-index: 61;
    min-width: 190px;
    padding: 8px 20px;
    background: var(--ink);
  }
  .lang-menu-list a {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 48px;
    color: var(--paper);
    text-decoration: none;
    border-bottom: 1px solid #303431;
  }
  .lang-menu-list a:last-child { border-bottom: 0; }
  .lang-menu-list a:hover, .lang-menu-list a[aria-current] { color: var(--orange-on-dark); }
  .lang-menu-list a[aria-current] { font-weight: 600; }
  .lang-menu-list a:focus-visible { outline-color: var(--paper); outline-offset: -2px; box-shadow: none; }
  @media (max-width: 1023px) {
    /* Flag only, and a list flush under the header like the menu next to it */
    .lang-menu { position: static; margin-right: -16px; }
    .lang-menu summary { padding: 0 4px; }
    .lang-menu-current { display: none; }
    .lang-menu-list { top: 100%; min-width: 260px; padding: 8px 24px; font-size: 19px; }
  }
"""

# Links keep the rest of the address (chosen filters, anchor), so a switch stays on the same view.
_SCRIPT = """
  <script>
    (function(){
      const menu = document.getElementById("lang-menu");
      const toggle = menu.querySelector("summary");
      document.addEventListener("keydown", function(e){
        if (e.key === "Escape" && menu.open) { menu.open = false; toggle.focus(); }
      });
      document.addEventListener("click", function(e){ if (!menu.contains(e.target)) menu.open = false; });
      menu.addEventListener("toggle", function(){
        if (!menu.open) return;
        document.querySelectorAll("header details").forEach(function(d){ if (d !== menu) d.open = false; });
      });
      menu.querySelectorAll("a[data-lang]").forEach(function(a){
        a.addEventListener("click", function(){
          const url = new URL(location.href);
          url.searchParams.set("lang", a.dataset.lang);
          a.href = url.href;
          menu.open = false;
        });
      });
    })();
  </script>"""


def render(*, lang: str, base: str, href: Callable[[str], str]) -> str:
    """Dropdown with the current language on the button; `href` gives the page's address per language."""
    esc = html.escape
    current = next((x for x in LANGUAGES if x.code == lang), LANGUAGES[0])

    def flag(language: Language) -> str:
        return f'<img src="{esc(base)}/static/flags/{language.flag}" width="24" height="16" alt="">'

    # The homepage switches without a reload and reads these to update the button's label
    labels = " ".join(f'data-aria-{x.code}="{esc(x.label)}: {esc(x.name)}"' for x in LANGUAGES)
    links = "\n        ".join(
        f'<a href="{esc(href(x.code))}" data-lang="{x.code}" lang="{x.code}" hreflang="{x.code}"'
        f'{" aria-current=\"true\"" if x is current else ""}>{flag(x)}<span>{esc(x.name)}</span></a>'
        for x in LANGUAGES
    )
    return f"""<details class="lang-menu" id="lang-menu">
      <summary aria-label="{esc(current.label)}: {esc(current.name)}" {labels}>{flag(current)}<span class="lang-menu-current">{esc(current.name)}</span></summary>
      <div class="lang-menu-list">
        {links}
      </div>
    </details>{_SCRIPT}"""
