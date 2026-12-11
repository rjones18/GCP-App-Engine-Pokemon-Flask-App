"""Thin, cached client for PokeAPI plus the data shaping the Pokédex UI needs.

Lookups go through the species endpoint first so that names like "deoxys" or
"giratina" (whose default form is "deoxys-normal" / "giratina-altered") resolve
correctly. PokeAPI data is effectively static, so responses are cached in
process; PokeAPI's fair-use policy asks clients to cache.
"""
from __future__ import annotations

import difflib
import re
from functools import lru_cache

import requests

BASE_URL = "https://pokeapi.co/api/v2"
TIMEOUT_SECONDS = 5
ARTWORK_URL = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{id}.png"

TYPES = [
    "normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison", "ground",
    "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy",
]

_session = requests.Session()
_session.headers["User-Agent"] = "pokedex-app (github.com/rjones18/GCP-App-Engine-Pokemon-Flask-App)"


class NotFound(Exception):
    pass


class UpstreamError(Exception):
    pass


@lru_cache(maxsize=4096)
def _get_json(path: str) -> dict:
    """GET a PokeAPI path (e.g. "pokemon/25"). Errors are raised, never cached."""
    url = path if path.startswith("http") else f"{BASE_URL}/{path}"
    try:
        resp = _session.get(url, timeout=TIMEOUT_SECONDS)
    except requests.RequestException as e:
        raise UpstreamError(str(e)) from e
    if resp.status_code == 404:
        raise NotFound(path)
    if not resp.ok:
        raise UpstreamError(f"PokeAPI returned {resp.status_code} for {path}")
    return resp.json()


def _id_from_url(url: str) -> int:
    return int(url.rstrip("/").rsplit("/", 1)[1])


def _english(entries: list[dict], key: str) -> str | None:
    for e in entries:
        if e["language"]["name"] == "en":
            return e[key]
    return None


# --------------------------------------------------------------------------- #
# Search
# --------------------------------------------------------------------------- #

def normalize(query: str) -> str:
    """Turn user input into a PokeAPI slug: "Mr. Mime" -> "mr-mime", "#025" -> "25"."""
    q = (query or "").strip().lower()
    q = q.replace("♀", "-f").replace("♂", "-m").replace("é", "e")
    q = q.lstrip("#")
    if q.isdigit():
        return str(int(q))
    q = re.sub(r"[.'’:]", "", q)
    q = re.sub(r"[\s_]+", "-", q)
    return re.sub(r"-{2,}", "-", q).strip("-")


def species_index() -> list[dict]:
    """[{"id": 25, "name": "pikachu"}, ...] for every species, ordered by Pokédex number."""
    data = _get_json("pokemon-species?limit=2000")
    entries = [{"id": _id_from_url(s["url"]), "name": s["name"]} for s in data["results"]]
    return sorted(entries, key=lambda e: e["id"])


def display_name(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-"))


def search(query: str, limit: int = 8) -> list[dict]:
    """Autocomplete: Pokédex-number match, then prefix matches, then substring matches."""
    q = normalize(query)
    if not q:
        return []
    index = species_index()
    if q.isdigit():
        hits = [e for e in index if str(e["id"]).startswith(q)]
    else:
        prefix = [e for e in index if e["name"].startswith(q)]
        inner = [e for e in index if q in e["name"] and not e["name"].startswith(q)]
        hits = prefix + inner
    return [{**e, "display": display_name(e["name"])} for e in hits[:limit]]


def resolve(query: str) -> str:
    """Return the species slug for a query, or raise NotFound with suggestions."""
    q = normalize(query)
    index = species_index()
    by_name = {e["name"]: e for e in index}
    if q.isdigit():
        for e in index:
            if e["id"] == int(q):
                return e["name"]
    elif q in by_name:
        return q
    suggestions = difflib.get_close_matches(q, by_name.keys(), n=3, cutoff=0.6) if q else []
    raise NotFound([display_name(s) for s in suggestions])


# --------------------------------------------------------------------------- #
# Type matchups
# --------------------------------------------------------------------------- #

def defensive_matchups(defending_types: list[str]) -> dict[str, list[str]]:
    """Group attacking types by damage multiplier against this type combination."""
    multipliers = {t: 1.0 for t in TYPES}
    for t in defending_types:
        rel = _get_json(f"type/{t}")["damage_relations"]
        for key, factor in (("double_damage_from", 2), ("half_damage_from", 0.5), ("no_damage_from", 0)):
            for attacker in rel[key]:
                if attacker["name"] in multipliers:
                    multipliers[attacker["name"]] *= factor

    groups = {"4": [], "2": [], "0.5": [], "0.25": [], "0": []}
    for attacker, m in multipliers.items():
        key = {4: "4", 2: "2", 0.5: "0.5", 0.25: "0.25", 0: "0"}.get(m)
        if key:
            groups[key].append(attacker)
    return groups


# --------------------------------------------------------------------------- #
# Evolution chain
# --------------------------------------------------------------------------- #

def _describe_trigger(details: list[dict]) -> str:
    if not details:
        return ""
    d = details[0]
    trigger = d["trigger"]["name"]
    parts = []
    if d.get("min_level"):
        parts.append(f"Lv. {d['min_level']}")
    if d.get("item"):
        parts.append(display_name(d["item"]["name"]))
    if d.get("held_item"):
        parts.append(f"holding {display_name(d['held_item']['name'])}")
    if d.get("min_happiness"):
        parts.append("high friendship")
    if d.get("known_move_type"):
        parts.append(f"knowing a {d['known_move_type']['name'].capitalize()} move")
    if d.get("time_of_day"):
        parts.append(f"at {d['time_of_day']}")
    if trigger == "trade":
        parts.insert(0, "Trade")
    if not parts:
        parts.append(display_name(trigger))
    return ", ".join(parts)


def evolution_stages(chain: dict) -> list[list[dict]]:
    """Flatten an evolution-chain tree into stages, e.g. [[eevee], [vaporeon, jolteon, ...]]."""
    stages: list[list[dict]] = []

    def walk(node: dict, depth: int) -> None:
        species_id = _id_from_url(node["species"]["url"])
        if len(stages) <= depth:
            stages.append([])
        stages[depth].append({
            "id": species_id,
            "name": node["species"]["name"],
            "display": display_name(node["species"]["name"]),
            "artwork": ARTWORK_URL.format(id=species_id),
            "trigger": _describe_trigger(node.get("evolution_details", [])),
        })
        for child in node.get("evolves_to", []):
            walk(child, depth + 1)

    walk(chain, 0)
    return stages


# --------------------------------------------------------------------------- #
# Card
# --------------------------------------------------------------------------- #

def get_card(query: str) -> dict:
    slug = resolve(query)
    species = _get_json(f"pokemon-species/{slug}")
    default = next(v for v in species["varieties"] if v["is_default"])
    pokemon = _get_json(f"pokemon/{_id_from_url(default['pokemon']['url'])}")
    chain = _get_json(species["evolution_chain"]["url"])["chain"] if species.get("evolution_chain") else None

    types = [t["type"]["name"] for t in sorted(pokemon["types"], key=lambda t: t["slot"])]
    artwork = pokemon["sprites"].get("other", {}).get("official-artwork", {})
    flavor = _english(reversed(species.get("flavor_text_entries", [])), "flavor_text") or ""

    return {
        "id": species["id"],
        "name": species["name"],
        "display": _english(species.get("names", []), "name") or display_name(species["name"]),
        "genus": _english(species.get("genera", []), "genus"),
        "flavor_text": " ".join(flavor.split()),
        "generation": species["generation"]["name"].replace("generation-", "").upper(),
        "legendary": species.get("is_legendary", False),
        "mythical": species.get("is_mythical", False),
        "types": types,
        "height_m": pokemon["height"] / 10,
        "weight_kg": pokemon["weight"] / 10,
        "abilities": [
            {"name": display_name(a["ability"]["name"]), "hidden": a["is_hidden"]}
            for a in sorted(pokemon["abilities"], key=lambda a: a["slot"])
        ],
        "stats": [
            {"name": s["stat"]["name"], "value": s["base_stat"], "ev_yield": s.get("effort", 0)}
            for s in pokemon["stats"]
        ],
        "artwork": artwork.get("front_default") or pokemon["sprites"].get("front_default"),
        "artwork_shiny": artwork.get("front_shiny") or pokemon["sprites"].get("front_shiny"),
        "cry": (pokemon.get("cries") or {}).get("latest"),
        "matchups": defensive_matchups(types),
        "evolution": evolution_stages(chain) if chain else [],
    }
