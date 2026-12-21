# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root (created lazily when domain terms are resolved).
- **`docs/adr/`**: read ADRs that touch the area you're about to work in (created lazily when hard-to-reverse architectural decisions are made).

If any of these files don't exist yet, **proceed silently**. Do not suggest creating them upfront; `/domain-modeling` creates them lazily when terms or decisions actually crystallise.

## File structure

Single-context repo:

```text
/
├── GLOSSARY.md
├── docs/
│   ├── adr/
│   └── agents/
└── ...
```

## Use the glossary's vocabulary

When output names a domain concept (in an issue title, spec, preset config, UI copy, or test name), use the term as defined in `GLOSSARY.md`. Do not drift to synonyms the glossary explicitly avoids.

## Flag ADR conflicts

If output contradicts an existing ADR, surface it explicitly rather than silently overriding.
