# AGENTS.md — elyzium-territory

## Purpose
Capturable 10x10 points and 20x20 factories with timers, boss bars, boosters and income. Endstone plugin `territory` (package `endstone_territory`), entry point in `pyproject.toml`.
Live copy runs on Elysium (`/opt/endstone/endstone-territory`, editable install) — this repo is the source of truth after 2026-11-30.

## Structure
- `src/endstone_territory/__init__.py` — plugin class, commands, events
- `src/endstone_territory/config.toml` — default config (copied to the data folder on first start)
- `src/endstone_territory/i18n.py` — `T()` client-side lang keys, `tr(player, …)` server-side by `player.locale` (bundled `lang.json`, Elyzium uses `/opt/endstone/i18n/lang.json`)

## Rules
- All player texts are lang keys `ely.*` (source: repo `elyzium-i18n`, `strings/*.toml`). No hard-coded Ukrainian strings.
- No emoji / Unicode icons in game strings; form buttons: main text `§2`, subtitle `§6`, Back/Close `§8`.
- Endstone `usages`: never repeat a literal word in several lines (duplicate enum → "Syntax error").
- Never commit server data (db, player files, tokens).

## Build and release
`python -m build --wheel` → `dist/*.whl` → GitHub Release asset. Server deploy: backup to `/opt/backup/`, copy sources, restart `endstone.service`, check the log.
