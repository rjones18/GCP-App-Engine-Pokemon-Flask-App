#!/usr/bin/env python3
"""Build static/data/pokedex-index.json: one compact record per Pokémon (and notable forms).

The browse grid, random button, Pokémon of the Day and quiz all need every Pokémon's
types and stats at once. Fetching that per visit would take ~2,000 REST calls, so this
script pulls it in a single query from PokeAPI's GraphQL endpoint and writes a static
file the site serves directly. The (beta) GraphQL API is only used here, at build time;
the running site never depends on it.

Re-run when new Pokémon are released:  python scripts/build_index.py
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pokeapi  # noqa: E402  (for consistent form names/labels)

GRAPHQL_URL = "https://graphql.pokeapi.co/v1beta2"
OUTPUT = ROOT / "static" / "data" / "pokedex-index.json"
STAT_ORDER = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"]

QUERY = """query {
  pokemon(order_by: {id: asc}) {
    id name is_default
    pokemonspecy { id name is_legendary is_mythical generation_id
      pokemonspeciesnames(where: {language_id: {_eq: 9}}) { name } }
    pokemontypes(order_by: {slot: asc}) { type { name } }
    pokemonstats { base_stat stat { name } }
  }
}"""


def form_kind(row: dict) -> str | None:
    """"base", "mega", "gmax", "regional", "other"; None for cosmetic forms we leave out."""
    if row["is_default"]:
        return "base"
    species = row["pokemonspecy"]["name"]
    parts = row["name"][len(species) + 1:].split("-") if row["name"].startswith(species + "-") else []
    if any(p in ("totem", "cap", "cosplay", "starter") for p in parts) or row["name"].startswith("pikachu-"):
        return None  # cosplay/cap Pikachu, totem and Let's Go starter variants: same stats as the base form
    if "mega" in parts:  # also meowstic-male-mega, tatsugiri-curly-mega
        return "mega"
    if "gmax" in parts:  # also urshifu-rapid-strike-gmax
        return "gmax"
    if parts and parts[0] in pokeapi.REGIONAL:
        return "regional"
    return "other"


def build_entries(rows: list[dict]) -> list[dict]:
    entries = []
    for row in rows:
        kind = form_kind(row)
        if kind is None:
            continue
        sp = row["pokemonspecy"]
        names = sp.get("pokemonspeciesnames") or []
        species_display = names[0]["name"] if names else pokeapi.display_name(sp["name"])
        stats = {s["stat"]["name"]: s["base_stat"] for s in row["pokemonstats"]}
        entries.append({
            "form": row["name"],                 # what /?p= and /api/pokemon accept
            "species": sp["name"],
            "display": species_display if kind == "base" else pokeapi.form_title(sp["name"], species_display, row["name"]),
            "num": sp["id"],                     # National Pokédex number
            "art": row["id"],                    # pokemon id, for the official-artwork URL
            "gen": sp["generation_id"],
            "types": [t["type"]["name"] for t in row["pokemontypes"]],
            "stats": [stats.get(k, 0) for k in STAT_ORDER],
            "legendary": sp["is_legendary"],
            "mythical": sp["is_mythical"],
            "kind": kind,
        })
    entries.sort(key=lambda e: (e["num"], e["kind"] != "base", e["art"]))
    return entries


def fetch_rows() -> list[dict]:
    req = urllib.request.Request(
        GRAPHQL_URL, data=json.dumps({"query": QUERY}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": pokeapi._session.headers["User-Agent"]},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.load(resp)
    if body.get("errors"):
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]["pokemon"]


def main() -> int:
    entries = build_entries(fetch_rows())
    species = sum(e["kind"] == "base" for e in entries)
    if species < 1000:  # sanity check before overwriting a good file with a partial one
        raise SystemExit(f"Only {species} species returned; refusing to write {OUTPUT}")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {"generated": dt.date.today().isoformat(), "species": species, "pokemon": entries}
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    print(f"Wrote {len(entries)} entries ({species} species) to {OUTPUT.relative_to(ROOT)} "
          f"({OUTPUT.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
