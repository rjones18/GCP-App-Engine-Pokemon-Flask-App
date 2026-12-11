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


def variety_names() -> list[str]:
    """Every Pokémon slug PokeAPI knows, including forms like "charizard-mega-x"."""
    return [p["name"] for p in _get_json("pokemon?limit=2000")["results"]]


# --------------------------------------------------------------------------- #
# Forms (Mega Evolutions, Gigantamax, regional forms, ...)
# --------------------------------------------------------------------------- #

REGIONAL = {"alola": "Alolan", "galar": "Galarian", "hisui": "Hisuian", "paldea": "Paldean"}

# Words people type before a name ("Mega Charizard", "Alolan Raichu") -> PokeAPI's form suffix.
FORM_PREFIXES = {
    "mega": "mega", "gigantamax": "gmax", "gmax": "gmax",
    "alolan": "alola", "galarian": "galar", "hisuian": "hisui", "paldean": "paldea",
}


def species_of(slug: str, index: list[dict]) -> dict | None:
    """The species a form slug belongs to, by longest species-name prefix ("mr-mime-galar" -> mr-mime)."""
    best = None
    for e in index:
        if (slug == e["name"] or slug.startswith(e["name"] + "-")) and (not best or len(e["name"]) > len(best["name"])):
            best = e
    return best


def _form_suffix(species: str, variety: str) -> list[str]:
    return variety[len(species) + 1:].split("-") if variety.startswith(species + "-") else variety.split("-")


def form_label(species: str, variety: str) -> str:
    """Short label for a form button: "Mega X", "Gigantamax", "Alolan", "Galarian Zen"."""
    if variety == species:
        return display_name(species)
    parts = _form_suffix(species, variety)
    if parts[0] == "mega":
        return " ".join(["Mega", *(p.upper() for p in parts[1:])])
    if parts[0] == "gmax":
        return "Gigantamax"
    if parts[0] in REGIONAL and parts[-1] != "cap":
        return " ".join([REGIONAL[parts[0]], *(p.capitalize() for p in parts[1:])])
    return display_name("-".join(parts))


def form_title(species: str, species_display: str, variety: str) -> str:
    """Full name for a form: "Mega Charizard X", "Gigantamax Charizard", "Alolan Raichu"."""
    if variety == species:
        return species_display
    parts = _form_suffix(species, variety)
    if parts[0] == "mega":
        return " ".join(["Mega", species_display, *(p.upper() for p in parts[1:])])
    if parts[0] == "gmax":
        return f"Gigantamax {species_display}"
    if parts[0] in REGIONAL and parts[-1] != "cap":
        extra = " ".join(p.capitalize() for p in parts[1:])
        return f"{REGIONAL[parts[0]]} {species_display}" + (f" ({extra})" if extra else "")
    return f"{species_display} ({form_label(species, variety)})"


def canonical_form(q: str, index: list[dict]) -> str:
    """Rewrite "mega-charizard-x" -> "charizard-mega-x", "alolan-raichu" -> "raichu-alola"."""
    head, _, rest = q.partition("-")
    if head not in FORM_PREFIXES or not rest:
        return q
    species = species_of(rest, index)
    if not species:
        return q
    tail = rest[len(species["name"]) + 1:]
    return "-".join(p for p in (species["name"], FORM_PREFIXES[head], tail) if p)


# --------------------------------------------------------------------------- #
# Search
# --------------------------------------------------------------------------- #

def search(query: str, limit: int = 8) -> list[dict]:
    """Autocomplete: Pokédex-number match, then species prefix/substring matches, then forms."""
    q = normalize(query)
    if not q:
        return []
    index = species_index()
    if q.isdigit():
        hits = [e for e in index if str(e["id"]).startswith(q)]
        return [{**e, "display": display_name(e["name"])} for e in hits[:limit]]

    prefix = [e for e in index if e["name"].startswith(q)]
    inner = [e for e in index if q in e["name"] and not e["name"].startswith(q)]
    results = [{**e, "display": display_name(e["name"])} for e in prefix + inner][:limit]

    if len(results) < limit and len(q) >= 3:
        species_names = {e["name"] for e in index}
        head, _, rest = q.partition("-")
        if head in FORM_PREFIXES:
            # "mega-char" -> forms whose name starts with "char" and include "-mega"
            marker = f"-{FORM_PREFIXES[head]}"
            forms = [v for v in variety_names() if marker in v and v.startswith(rest)]
        else:
            forms = [v for v in variety_names() if q in v and v not in species_names]
        for v in forms[: limit - len(results)]:
            sp = species_of(v, index)
            if sp:
                results.append({"id": sp["id"], "name": v,
                                "display": form_title(sp["name"], display_name(sp["name"]), v)})
    return results


def resolve(query: str) -> tuple[str, str | None]:
    """Return (species slug, form slug or None for the default form), or raise NotFound with suggestions."""
    q = normalize(query)
    index = species_index()
    by_name = {e["name"]: e for e in index}
    if q.isdigit():
        for e in index:
            if e["id"] == int(q):
                return e["name"], None
    elif q in by_name:
        return q, None
    elif q:
        form = canonical_form(q, index)
        if form in set(variety_names()):
            species = species_of(form, index)
            if species:
                return species["name"], form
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
# Sprite gallery and Pokédex entries by game
# --------------------------------------------------------------------------- #

GENERATIONS = {f"generation-{r}": i for i, r in enumerate(
    ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix"], start=1)}

# (generation key, game key in sprites.versions, label), oldest to newest.
SPRITE_GAMES = [
    ("generation-i", "red-blue", "Red / Blue"),
    ("generation-i", "yellow", "Yellow"),
    ("generation-ii", "gold", "Gold"),
    ("generation-ii", "silver", "Silver"),
    ("generation-ii", "crystal", "Crystal"),
    ("generation-iii", "ruby-sapphire", "Ruby / Sapphire"),
    ("generation-iii", "firered-leafgreen", "FireRed / LeafGreen"),
    ("generation-iii", "emerald", "Emerald"),
    ("generation-iv", "diamond-pearl", "Diamond / Pearl"),
    ("generation-iv", "platinum", "Platinum"),
    ("generation-iv", "heartgold-soulsilver", "HeartGold / SoulSilver"),
    ("generation-v", "black-white", "Black / White"),
    ("generation-vi", "x-y", "X / Y"),
    ("generation-vi", "omega-ruby-alpha-sapphire", "Omega Ruby / Alpha Sapphire"),
    ("generation-vii", "ultra-sun-ultra-moon", "Ultra Sun / Ultra Moon"),
    ("generation-vii", "lets-go-pikachu-lets-go-eevee", "Let's Go, Pikachu! / Eevee!"),
    ("generation-viii", "sword-shield", "Sword / Shield"),
    ("generation-viii", "brilliant-diamond-shining-pearl", "Brilliant Diamond / Shining Pearl"),
    ("generation-viii", "legends-arceus", "Legends: Arceus"),
    ("generation-ix", "scarlet-violet", "Scarlet / Violet"),
    ("generation-ix", "legends-za", "Legends: Z-A"),
    ("generation-ix", "champions", "Pokémon Champions"),
]

SPRITE_KEYS = ("front_default", "back_default", "front_shiny", "back_shiny")
# Gen I-II default sprites have opaque white backgrounds; PokeAPI also ships transparent copies.
TRANSPARENT_KEYS = {
    "front_default": "front_transparent", "back_default": "back_transparent",
    "front_shiny": "front_shiny_transparent", "back_shiny": "back_shiny_transparent",
}

VERSION_NAMES = {
    "firered": "FireRed", "leafgreen": "LeafGreen", "heartgold": "HeartGold", "soulsilver": "SoulSilver",
    "omega-ruby": "Omega Ruby", "alpha-sapphire": "Alpha Sapphire", "black-2": "Black 2", "white-2": "White 2",
    "ultra-sun": "Ultra Sun", "ultra-moon": "Ultra Moon", "lets-go-pikachu": "Let's Go, Pikachu!",
    "lets-go-eevee": "Let's Go, Eevee!", "brilliant-diamond": "Brilliant Diamond", "shining-pearl": "Shining Pearl",
    "legends-arceus": "Legends: Arceus", "legends-za": "Legends: Z-A", "xd": "XD",
    "the-teal-mask-scarlet": "Scarlet (The Teal Mask)", "the-teal-mask-violet": "Violet (The Teal Mask)",
    "the-indigo-disk-scarlet": "Scarlet (The Indigo Disk)", "the-indigo-disk-violet": "Violet (The Indigo Disk)",
}


def version_name(slug: str) -> str:
    return VERSION_NAMES.get(slug, display_name(slug))


def sprite_gallery(sprites: dict, first_generation: int) -> list[dict]:
    """One tile per game, oldest first, limited to games from the Pokémon's own generation onward.

    PokeAPI also carries fan-made "Gen 5 style" sprites for newer Pokémon; filtering by
    generation keeps the gallery to games the Pokémon actually appeared in.
    """
    tiles = []
    versions = sprites.get("versions") or {}
    for gen_key, game_key, label in SPRITE_GAMES:
        if GENERATIONS[gen_key] < first_generation:
            continue
        game = (versions.get(gen_key) or {}).get(game_key) or {}
        still = {k: game.get(TRANSPARENT_KEYS[k]) or game.get(k) for k in SPRITE_KEYS}
        if not any(still.values()):
            continue
        animated = {k: (game.get("animated") or {}).get(k) for k in SPRITE_KEYS}
        tiles.append({
            "game": label,
            "generation": GENERATIONS[gen_key],
            "sprites": still,
            "animated": animated if any(animated.values()) else None,
        })
    home = (sprites.get("other") or {}).get("home") or {}
    if home.get("front_default"):
        tiles.append({
            "game": "Pokémon HOME (3D)",
            "generation": None,
            "sprites": {"front_default": home.get("front_default"), "back_default": None,
                        "front_shiny": home.get("front_shiny"), "back_shiny": None},
            "animated": None,
        })
    return tiles


def flavor_texts(species: dict) -> list[dict]:
    """English Pokédex entries, newest game first, with games that share identical text grouped."""
    grouped: dict[str, list[str]] = {}
    for e in species.get("flavor_text_entries", []):
        if e["language"]["name"] != "en":
            continue
        text = " ".join(e["flavor_text"].split())
        grouped.setdefault(text, []).append(version_name(e["version"]["name"]))
    entries = [{"games": games, "text": text} for text, games in grouped.items()]
    return list(reversed(entries))


# --------------------------------------------------------------------------- #
# Card
# --------------------------------------------------------------------------- #

def get_card(query: str) -> dict:
    slug, form = resolve(query)
    species = _get_json(f"pokemon-species/{slug}")
    varieties = species["varieties"]
    if form:
        chosen = next((v for v in varieties if v["pokemon"]["name"] == form), None)
        if not chosen:
            raise NotFound([])
    else:
        chosen = next(v for v in varieties if v["is_default"])
    pokemon = _get_json(f"pokemon/{_id_from_url(chosen['pokemon']['url'])}")
    species_display = _english(species.get("names", []), "name") or display_name(species["name"])
    variety = chosen["pokemon"]["name"]
    chain = _get_json(species["evolution_chain"]["url"])["chain"] if species.get("evolution_chain") else None

    types = [t["type"]["name"] for t in sorted(pokemon["types"], key=lambda t: t["slot"])]
    artwork = pokemon["sprites"].get("other", {}).get("official-artwork", {})
    flavor = _english(reversed(species.get("flavor_text_entries", [])), "flavor_text") or ""

    return {
        "id": species["id"],
        "name": species["name"],
        "display": species_display if chosen["is_default"] else form_title(species["name"], species_display, variety),
        "species_display": species_display,
        "form": variety,
        "forms": [
            {"name": v["pokemon"]["name"],
             "label": species_display if v["pokemon"]["name"] == species["name"]
             else form_label(species["name"], v["pokemon"]["name"]),
             "default": v["is_default"]}
            for v in varieties
        ] if len(varieties) > 1 else [],
        "genus": _english(species.get("genera", []), "genus"),
        "flavor_text": " ".join(flavor.split()),
        "flavor_texts": flavor_texts(species),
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
        "cry_legacy": (pokemon.get("cries") or {}).get("legacy"),
        "sprite_gallery": sprite_gallery(pokemon["sprites"], GENERATIONS.get(species["generation"]["name"], 1)),
        "matchups": defensive_matchups(types),
        "evolution": evolution_stages(chain) if chain else [],
    }
