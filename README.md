# Pokédex on Google App Engine

[![CI](https://github.com/rjones18/GCP-App-Engine-Pokemon-Flask-App/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/rjones18/GCP-App-Engine-Pokemon-Flask-App/actions/workflows/ci-cd.yml)

A fast, mobile-friendly Pokédex built with Flask on **Google App Engine (Python 3.13)**. Search any of the 1,025 Pokémon by name or number to see stats, type weaknesses and the full evolution chain. Deployments run through **GitHub Actions** with keyless auth, and every release is smoke-tested on its own URL before it receives any traffic.

**Live:** https://pythonapp.reggietestgcpdomain.com

## Features

- **Built-in guide:** the home page explains how to use each part of the site, with one-click examples (Pikachu, Mega Charizard X, Alolan Raichu…)
- **Forgiving search:** autocomplete as you type, by name or Pokédex number (`25`, `#025`). Handles punctuation (`Mr. Mime`, `Farfetch'd`, `Nidoran♀`) and suggests a match for typos ("charizrd" → *Did you mean Charizard?*)
- **Full card:** official artwork with a shiny toggle, the Pokémon's cry, type badges, genus and Pokédex entry, height and weight in metric and imperial, abilities (hidden ones marked), and color-coded base-stat bars
- **Stat potential table:** each stat's EV yield, plus a table showing how high or low every stat can go at Lv. 50 and Lv. 100 depending on training: from minimum (0 IVs, 0 EVs, lowering nature) through perfect IVs with no EVs, up to max (31 IVs, 252 EVs) with a lowering, neutral or raising nature. A calculator takes your own Pokémon's level, nature, IVs and EVs and shows its real stats against the possible range. The formulas use the games' integer math and are verified against Bulbapedia's worked example
- **Mega Evolutions and other forms:** switch between every form PokeAPI has (97 Megas, including the Legends: Z-A ones, plus Gigantamax, Alolan, Galarian, Hisuian and Paldean forms, Deoxys formes…). Types, abilities, stats, stat potential and matchups all update. Search understands "Mega Charizard X", "Gigantamax Pikachu" and "Alolan Raichu", and autocomplete suggests forms ("mega char")
- **Sprite gallery:** every game's sprite from Red/Blue to Legends: Z-A plus the 3D Pokémon HOME render, with front/back, shiny and animated toggles
- **Pokédex entries by game:** pick any game's entry from a dropdown (identical entries are grouped), and play both the modern and original 8-bit cries
- **Looks:** a glow behind the artwork in the Pokémon's type colors, and a light/dark/auto theme switch that's remembered
- **Moves:** level-up, TM/HM, egg and tutor moves for any game, with type, category, power, accuracy and PP. Loaded in the background with parallel, cached lookups so the card stays fast
- **Abilities:** tap an ability to read what it does
- **Where to find it:** exact wild locations for Red/Blue through Sword/Shield and their DLC (method, levels, rate, time/weather conditions), merged across paired versions; for the newest games (BDSP, Legends: Arceus, Scarlet/Violet, Legends: Z-A) it shows regional Pokédex membership plus a Bulbapedia link, since PokeAPI has no locations for them yet
- **Breeding & training:** gender ratio, egg groups, egg cycles, catch rate (with approximate catch chance), base friendship, growth rate and EV yield
- **Team builder (`/team`):** pick up to six Pokémon (or tap **Add to team** on any card) to see shared weaknesses ("weak to Electric: 5 members, 1 resists"), a full defensive chart, and STAB coverage gaps. The team lives in the URL, so one link shares it
- **Browse (`/browse`):** every Pokémon and form in a grid, filterable by generation, type, Legendary/Mythical/Mega/regional/Gigantamax and favorites, sortable by any stat ("fastest Fire types"); the view is kept in the URL
- **Discovery:** 🎲 random Pokémon, a Pokémon of the Day on the home page (same for everyone each day), and ☆ favorites saved in your browser
- **Who's that Pokémon? (`/quiz`):** guess from a silhouette with hints after each miss: a daily puzzle with streaks and a spoiler-free share button, plus endless practice by generation
- **Type matchups:** 4×/2× weaknesses, ½×/¼× resistances and immunities, calculated for dual types
- **Evolution chain:** includes branching lines (all eight Eevee evolutions) and how each evolution happens (Lv. 36, Water Stone, Trade, high friendship…). Click any stage to open it
- **Shareable links:** `?p=charizard` opens straight to a Pokémon, and the back button works
- Dark mode, keyboard-accessible autocomplete, and respects reduced-motion settings

## Architecture

```mermaid
flowchart LR
  U[Browser] -->|HTTPS only| AE[App Engine Standard<br/>Python 3.13 · gunicorn<br/>max 2 instances]
  AE -->|cached, 5s timeout| P[PokeAPI]
  U -->|artwork + cries| GH[raw.githubusercontent.com]
  subgraph GA [GitHub Actions: push to main]
    T[Python + JS tests, pip-audit] --> D[deploy --no-promote]
    D --> S[smoke test new version] --> M[shift 100% traffic] --> C[prune old sha-* versions]
  end
  D -.-> AE
```

**Requests are resolved through the species endpoint**, so forms whose default name differs (Deoxys → `deoxys-normal`, Giratina → `giratina-altered`) still work. PokeAPI responses are cached in process, as PokeAPI's fair-use policy asks, and API responses carry `Cache-Control` headers.

## Security

| Control | Implementation |
|---|---|
| Least privilege | The app runs as a dedicated service account with **zero IAM roles** (not the Editor-level App Engine default account). No service-account keys exist anywhere: GitHub Actions deploys through Workload Identity Federation as `gha-pokedex-deploy`, which only `main` of this repo can impersonate and which can only deploy versions that run as `pokedex-runtime` |
| Safe releases | New versions deploy with **no traffic**, get smoke-tested, and are only then promoted. A bad build never goes live |
| Strict Content Security Policy | `script-src 'self'`, no inline scripts or styles, no third-party CDNs. Images and audio load only from PokeAPI's asset host. Also `frame-ancestors 'none'`, HSTS and `nosniff` |
| Input validation | Queries are normalized and must match `^[a-z0-9-]{1,40}$` before anything is sent upstream. The DOM is only written through `textContent`, never `innerHTML` |
| Supply chain | Dependencies pinned and scanned with `pip-audit` in every build and PR. GitHub Actions pinned to commit SHAs |
| Cost guardrail | `max_instances: 2` caps spend under abuse. HTTPS enforced with `secure: always` |

## Run locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 main.py                         # http://127.0.0.1:5001 (set PORT to change)
python -m unittest -v test_app          # 23 tests, PokeAPI mocked (no network needed)
node --test tests/stats.test.js tests/common.test.js   # stat formulas + shared helpers
python scripts/build_index.py           # refresh static/data/pokedex-index.json (new Pokémon releases)
```

## Deployment

Pushes to `main` deploy through **GitHub Actions** (`.github/workflows/ci-cd.yml`):

1. Python and JavaScript tests plus a `pip-audit` dependency scan
2. `gcloud app deploy --no-promote`: the new version (`sha-<commit>`) gets **no traffic**
3. Smoke tests against that version's own URL: the page, the Pokémon and team APIs, the index file and the security headers
4. Only then is 100% of traffic shifted to it; a failed smoke test stops the job and the live site is untouched
5. Older `sha-*` versions with no traffic are deleted, keeping the newest 3 for instant rollback

Pull requests run step 1 only; they never get Google Cloud credentials.

**Roll back** by sending traffic to an earlier version:
`gcloud app services set-traffic default --splits sha-<older-commit>=1`

## Project history

The first version (2023) was a single-endpoint Flask app on the Python 3.9 runtime, deployed through Cloud Source Repositories and Cloud Build. In 2026 it was rebuilt:

- **Runtime:** Python 3.9 → 3.13. New Cloud Build pipeline with tests, a dependency audit, and blue/green-style promotion (deploy with no traffic, smoke test, then switch)
- **App:** autocomplete, type matchups, evolution chains, shiny sprites and cries, correct units
- **Reliability and security:** caching, timeouts, upstream error handling, CSP and security headers, input validation
- **Tests:** two tests against the live API → 23 offline, deterministic tests
- **Deploys:** Cloud Build triggers (running as a project Owner) → GitHub Actions with Workload Identity Federation and a deploy-only service account

---

Data from [PokeAPI](https://pokeapi.co). Unofficial fan project; Pokémon and its names are trademarks of Nintendo, Creatures Inc. and GAME FREAK inc.
