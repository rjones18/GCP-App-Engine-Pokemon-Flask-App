"""Thin, cached client for PokeAPI plus the data shaping the Pokédex UI needs.

Lookups go through the species endpoint first so that names like "deoxys" or
"giratina" (whose default form is "deoxys-normal" / "giratina-altered") resolve
correctly. PokeAPI data is effectively static, so responses are cached in
process; PokeAPI's fair-use policy asks clients to cache.
"""
from __future__ import annotations

import difflib
import re
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from urllib.parse import quote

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
    if "mega" in parts or "gmax" in parts:  # e.g. meowstic-male-mega, urshifu-rapid-strike-gmax
        marker = "mega" if "mega" in parts else "gmax"
        rest = display_name("-".join(p for p in parts if p != marker))
        return f"{'Mega' if marker == 'mega' else 'Gigantamax'} ({rest})"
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
    if "mega" in parts or "gmax" in parts:  # e.g. "Mega Meowstic (Male)", "Gigantamax Urshifu (Rapid Strike)"
        marker = "mega" if "mega" in parts else "gmax"
        rest = display_name("-".join(p for p in parts if p != marker))
        return f"{'Mega' if marker == 'mega' else 'Gigantamax'} {species_display} ({rest})"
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

def defensive_multipliers(defending_types: list[str]) -> dict[str, float]:
    """Damage multiplier each attacking type deals to this type combination."""
    multipliers = {t: 1.0 for t in TYPES}
    for t in defending_types:
        rel = _get_json(f"type/{t}")["damage_relations"]
        for key, factor in (("double_damage_from", 2), ("half_damage_from", 0.5), ("no_damage_from", 0)):
            for attacker in rel[key]:
                if attacker["name"] in multipliers:
                    multipliers[attacker["name"]] *= factor
    return multipliers


def defensive_matchups(defending_types: list[str]) -> dict[str, list[str]]:
    """Group attacking types by damage multiplier against this type combination."""
    multipliers = defensive_multipliers(defending_types)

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
    "the-isle-of-armor-sword": "Sword (The Isle of Armor)", "the-isle-of-armor-shield": "Shield (The Isle of Armor)",
    "the-crown-tundra-sword": "Sword (The Crown Tundra)", "the-crown-tundra-shield": "Shield (The Crown Tundra)",
    "red-japan": "Red (Japan)", "green-japan": "Green (Japan)", "blue-japan": "Blue (Japan)",
}

# Release order for sorting games; PokeAPI's ids follow when data was added, not release dates.
VERSION_ORDER = [
    "red-japan", "green-japan", "blue-japan", "red", "blue", "yellow", "gold", "silver", "crystal",
    "ruby", "sapphire", "emerald", "firered", "leafgreen", "colosseum", "xd", "diamond", "pearl", "platinum",
    "heartgold", "soulsilver", "black", "white", "black-2", "white-2", "x", "y", "omega-ruby", "alpha-sapphire",
    "sun", "moon", "ultra-sun", "ultra-moon", "lets-go-pikachu", "lets-go-eevee", "sword", "shield",
    "the-isle-of-armor-sword", "the-isle-of-armor-shield", "the-crown-tundra-sword", "the-crown-tundra-shield",
    "brilliant-diamond", "shining-pearl", "legends-arceus", "scarlet", "violet", "the-teal-mask-scarlet",
    "the-teal-mask-violet", "the-indigo-disk-scarlet", "the-indigo-disk-violet", "legends-za", "mega-dimension",
]
_VERSION_RANK = {v: i for i, v in enumerate(VERSION_ORDER)}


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
# Abilities, breeding & training
# --------------------------------------------------------------------------- #

_pool = ThreadPoolExecutor(max_workers=12)


def _fetch_all(paths: list[str]) -> list[dict]:
    """Fetch many PokeAPI paths in parallel; each response is cached by _get_json."""
    return list(_pool.map(_get_json, paths))


def ability_description(ability: dict) -> str:
    text = (_english(reversed(ability.get("effect_entries", [])), "short_effect")
            or _english(reversed(ability.get("flavor_text_entries", [])), "flavor_text") or "")
    return " ".join(text.split())


EGG_GROUPS = {
    "water1": "Water 1", "water2": "Water 2", "water3": "Water 3", "ground": "Field",
    "humanshape": "Human-Like", "indeterminate": "Amorphous", "plant": "Grass", "no-eggs": "Undiscovered",
}
GROWTH_RATES = {"slow-then-very-fast": "Erratic", "fast-then-very-slow": "Fluctuating"}


def breeding_info(species: dict, pokemon: dict) -> dict:
    rate = species.get("gender_rate", -1)
    capture = species.get("capture_rate")
    growth = (species.get("growth_rate") or {}).get("name", "")
    return {
        # gender_rate is the chance of being female, in eighths; -1 means genderless
        "gender": None if rate == -1 else {"female": rate * 12.5, "male": 100 - rate * 12.5},
        "egg_groups": [EGG_GROUPS.get(e["name"], display_name(e["name"])) for e in species.get("egg_groups", [])],
        "egg_cycles": species.get("hatch_counter"),
        "capture_rate": capture,
        # Gen III+ formula: at full HP with a Poké Ball and no status, catch chance ≈ rate / 3 / 255
        "catch_chance": round(capture / 3 / 255 * 100, 1) if capture is not None else None,
        "base_friendship": species.get("base_happiness"),
        "growth_rate": GROWTH_RATES.get(growth, display_name(growth)) if growth else None,
        "base_experience": pokemon.get("base_experience"),
    }


# --------------------------------------------------------------------------- #
# Where to find it
# --------------------------------------------------------------------------- #

ENCOUNTER_METHODS = {
    "walk": "Walking", "surf": "Surfing", "old-rod": "Old Rod", "good-rod": "Good Rod", "super-rod": "Super Rod",
    "rock-smash": "Rock Smash", "headbutt": "Headbutt", "gift": "Gift", "gift-egg": "Gift Egg",
    "only-one": "One-time encounter", "wanderer": "Wandering", "overworld": "Overworld",
    "dark-grass": "Dark grass", "grass-spots": "Rustling grass", "surf-spots": "Rippling water",
    "super-rod-spots": "Super Rod (rippling water)", "cave-spots": "Dust clouds", "bridge-spots": "Bridge shadows",
}
CONDITIONS = {
    "time-morning": "Morning", "time-day": "Day", "time-night": "Night", "time-dusk": "Dusk",
    "swarm-yes": "During a swarm", "radar-on": "Poké Radar", "radio-hoenn": "Hoenn Sound (radio)",
    "radio-sinnoh": "Sinnoh Sound (radio)",
}
# Conditions that only say something is NOT required.
_NEGATIVE = ("-no", "-off", "-none", "-not-mentioned")


def condition_label(name: str) -> str | None:
    if name.endswith(_NEGATIVE):
        return None
    if name in CONDITIONS:
        return CONDITIONS[name]
    if name.startswith("season-"):
        return display_name(name[len("season-"):])
    if name.startswith("weather-"):
        return f"{display_name(name[len('weather-'):])} weather"
    if name.startswith("slot2-"):
        return f"{display_name(name[len('slot2-'):])} in GBA slot"
    return display_name(name)


def area_name(slug: str) -> str:
    return display_name(re.sub(r"-area$", "", slug))


def wild_locations(encounters: list[dict]) -> list[dict]:
    """Group raw encounter slots by game, newest game first, then by area/method/conditions."""
    games: dict[str, dict] = {}
    for area in encounters:
        where = area_name(area["location_area"]["name"])
        for vd in area["version_details"]:
            version = vd["version"]["name"]
            game = games.setdefault(version, {"order": _VERSION_RANK.get(version, _id_from_url(vd["version"]["url"])),
                                              "rows": {}})
            for ed in vd["encounter_details"]:
                conds = tuple(sorted(filter(None, (condition_label(c["name"]) for c in ed["condition_values"]))))
                method = ENCOUNTER_METHODS.get(ed["method"]["name"], display_name(ed["method"]["name"]))
                row = game["rows"].setdefault((where, method, conds), {"min": ed["min_level"], "max": ed["max_level"], "chance": 0})
                row["min"] = min(row["min"], ed["min_level"])
                row["max"] = max(row["max"], ed["max_level"])
                row["chance"] += ed["chance"]
    result: list[dict] = []
    for version, game in sorted(games.items(), key=lambda kv: -kv[1]["order"]):
        rows = [
            {"area": where, "method": method, "conditions": list(conds),
             "levels": f"Lv. {r['min']}" if r["min"] == r["max"] else f"Lv. {r['min']}–{r['max']}",
             "chance": min(r["chance"], 100)}
            for (where, method, conds), r in sorted(game["rows"].items())
        ]
        # Paired versions (Red/Blue, Sword/Shield...) usually share every location: show them once.
        same = next((g for g in result if g["locations"] == rows), None)
        if same:
            same["games"].insert(0, version_name(version))
            same["game"] = " / ".join(same["games"])
        else:
            result.append({"game": version_name(version), "games": [version_name(version)], "locations": rows})
    return result


# Games PokeAPI has no location data for: show regional Pokédex membership instead.
DEX_GAMES = [
    ("Legends: Z-A", [("lumiose-city", "Lumiose City"), ("hyperspace", "Hyperspace Lumiose (Mega Dimension)")]),
    ("Scarlet / Violet", [("paldea", "Paldea"), ("kitakami", "Kitakami (The Teal Mask)"),
                          ("blueberry", "Blueberry Academy (The Indigo Disk)")]),
    ("Legends: Arceus", [("hisui", "Hisui")]),
    ("Brilliant Diamond / Shining Pearl", [("original-sinnoh", "Sinnoh")]),
]


def dex_availability(species: dict) -> list[dict]:
    numbers = {d["pokedex"]["name"]: d["entry_number"] for d in species.get("pokedex_numbers", [])}
    return [
        {"game": game, "dexes": [{"name": label, "number": numbers[key]} for key, label in dexes if key in numbers]}
        for game, dexes in DEX_GAMES
    ]


def bulbapedia_url(species_display: str) -> str:
    page = quote(f"{species_display.replace(' ', '_')}_(Pokémon)", safe="()_'.")
    return f"https://bulbapedia.bulbagarden.net/wiki/{page}#Game_locations"


# --------------------------------------------------------------------------- #
# Card
# --------------------------------------------------------------------------- #

def _load(query: str) -> tuple[dict, dict, dict]:
    """Resolve a query to (species, chosen variety, pokemon) for the requested or default form."""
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
    return species, chosen, pokemon


def _default_pokemon(species: dict) -> dict:
    default = next(v for v in species["varieties"] if v["is_default"])
    return _get_json(f"pokemon/{_id_from_url(default['pokemon']['url'])}")


def _species_display(species: dict) -> str:
    return _english(species.get("names", []), "name") or display_name(species["name"])


def get_card(query: str) -> dict:
    species, chosen, pokemon = _load(query)
    varieties = species["varieties"]
    species_display = _species_display(species)
    variety = chosen["pokemon"]["name"]
    title = species_display if chosen["is_default"] else form_title(species["name"], species_display, variety)
    chain = _get_json(species["evolution_chain"]["url"])["chain"] if species.get("evolution_chain") else None

    types = [t["type"]["name"] for t in sorted(pokemon["types"], key=lambda t: t["slot"])]
    artwork = pokemon["sprites"].get("other", {}).get("official-artwork", {})
    flavor = _english(reversed(species.get("flavor_text_entries", [])), "flavor_text") or ""
    abilities = sorted(pokemon["abilities"], key=lambda a: a["slot"])
    ability_data = _fetch_all([f"ability/{a['ability']['name']}" for a in abilities])

    encounters = _get_json(f"pokemon/{pokemon['id']}/encounters") if "id" in pokemon else []
    location_note = None
    if not encounters and not chosen["is_default"]:
        # Megas, Gigantamax and similar forms aren't caught directly: show the base form's locations.
        base = _default_pokemon(species)
        encounters = _get_json(f"pokemon/{base['id']}/encounters") if "id" in base else []
        location_note = f"{title} isn't caught directly. Locations below are for {species_display}."
    evolves_from = species.get("evolves_from_species")

    return {
        "id": species["id"],
        "name": species["name"],
        "display": title,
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
            {"name": display_name(a["ability"]["name"]), "hidden": a["is_hidden"],
             "description": ability_description(data)}
            for a, data in zip(abilities, ability_data)
        ],
        "stats": [
            {"name": s["stat"]["name"], "value": s["base_stat"], "ev_yield": s.get("effort", 0)}
            for s in pokemon["stats"]
        ],
        "breeding": breeding_info(species, pokemon),
        "locations": {
            "wild": wild_locations(encounters),
            "newer_games": dex_availability(species),
            "evolves_from": _species_display(_get_json(f"pokemon-species/{evolves_from['name']}")) if evolves_from else None,
            "note": location_note,
            "bulbapedia": bulbapedia_url(species_display),
        },
        "artwork": artwork.get("front_default") or pokemon["sprites"].get("front_default"),
        "artwork_shiny": artwork.get("front_shiny") or pokemon["sprites"].get("front_shiny"),
        "cry": (pokemon.get("cries") or {}).get("latest"),
        "cry_legacy": (pokemon.get("cries") or {}).get("legacy"),
        "sprite_gallery": sprite_gallery(pokemon["sprites"], GENERATIONS.get(species["generation"]["name"], 1)),
        "matchups": defensive_matchups(types),
        "evolution": evolution_stages(chain) if chain else [],
    }


# --------------------------------------------------------------------------- #
# Moves
# --------------------------------------------------------------------------- #

LEARN_METHODS = {"level-up": "level-up", "machine": "machine", "egg": "egg", "tutor": "tutor"}


def version_group_label(group: dict) -> str:
    return " / ".join(version_name(v["name"]) for v in group.get("versions", [])) or display_name(group["name"])


def _machine_label(item_name: str) -> str:
    """"tm149" -> "TM149", "hm03" -> "HM03"."""
    m = re.match(r"([a-z]+)(\d+)$", item_name)
    return f"{m.group(1).upper()}{m.group(2)}" if m else display_name(item_name)


def get_moves(query: str, game: str | None = None) -> dict:
    species, chosen, pokemon = _load(query)
    note = None
    if not pokemon.get("moves") and not chosen["is_default"]:
        pokemon = _default_pokemon(species)
        note = "This form uses the same moves as its base form."

    groups: dict[str, int] = {}
    for m in pokemon.get("moves", []):
        for d in m["version_group_details"]:
            groups[d["version_group"]["name"]] = _id_from_url(d["version_group"]["url"])
    order = sorted(groups, key=groups.get, reverse=True)  # newest games first
    if not order:
        return {"games": [], "game": None, "moves": {}, "note": note}
    with_level_up = {d["version_group"]["name"] for m in pokemon.get("moves", []) for d in m["version_group_details"]
                     if d["move_learn_method"]["name"] == "level-up"}
    if game not in groups:
        # Battle-only games (e.g. Pokémon Champions) have no level-up learnset; skip them by default.
        game = next((g for g in order if g in with_level_up), order[0])
    labels = _fetch_all([f"version-group/{g}" for g in order])

    learned = [(m["move"]["name"], d) for m in pokemon["moves"] for d in m["version_group_details"]
               if d["version_group"]["name"] == game]
    names = sorted({name for name, _ in learned})
    details = dict(zip(names, _fetch_all([f"move/{n}" for n in names])))

    machine_urls = {}
    for name, d in learned:
        if d["move_learn_method"]["name"] == "machine":
            url = next((x["machine"]["url"] for x in details[name].get("machines", [])
                        if x["version_group"]["name"] == game), None)
            if url:
                machine_urls[name] = url
    machines = dict(zip(machine_urls, _fetch_all(list(machine_urls.values()))))

    buckets: dict[str, dict[str, dict]] = {"level-up": {}, "machine": {}, "egg": {}, "tutor": {}, "other": {}}
    for name, d in learned:
        mv = details[name]
        method = LEARN_METHODS.get(d["move_learn_method"]["name"], "other")
        entry = {
            "name": name,
            "display": _english(mv.get("names", []), "name") or display_name(name),
            "type": (mv.get("type") or {}).get("name"),
            "category": (mv.get("damage_class") or {}).get("name"),
            "power": mv.get("power"),
            "accuracy": mv.get("accuracy"),
            "pp": mv.get("pp"),
        }
        if method == "level-up":
            entry["level"] = d["level_learned_at"]
            key = f"{name}@{d['level_learned_at']}"  # a move can be learned at two levels
        else:
            key = name
            if method == "machine" and name in machines:
                entry["machine"] = _machine_label(machines[name]["item"]["name"])
        buckets[method][key] = entry

    def machine_order(e):
        m = re.search(r"\d+", e.get("machine", ""))
        rank = {"TM": 0, "TR": 1, "HM": 2}.get(e.get("machine", "")[:2], 3)
        return (rank, int(m.group()) if m else 9999, e["display"])

    return {
        "games": [{"id": g, "label": version_group_label(lbl)} for g, lbl in zip(order, labels)],
        "game": game,
        "note": note,
        "moves": {
            "level-up": sorted(buckets["level-up"].values(), key=lambda e: (e["level"], e["display"])),
            "machine": sorted(buckets["machine"].values(), key=machine_order),
            "egg": sorted(buckets["egg"].values(), key=lambda e: e["display"]),
            "tutor": sorted(buckets["tutor"].values(), key=lambda e: e["display"]),
            "other": sorted(buckets["other"].values(), key=lambda e: e["display"]),
        },
    }


# --------------------------------------------------------------------------- #
# Team builder
# --------------------------------------------------------------------------- #

MAX_TEAM = 6


def team_member(query: str) -> dict:
    """The little a team slot needs: identity, types and artwork."""
    species, chosen, pokemon = _load(query)
    species_display = _species_display(species)
    variety = chosen["pokemon"]["name"]
    artwork = pokemon["sprites"].get("other", {}).get("official-artwork", {})
    return {
        "id": species["id"],
        "name": species["name"],
        "form": variety,
        "display": species_display if chosen["is_default"] else form_title(species["name"], species_display, variety),
        "types": [t["type"]["name"] for t in sorted(pokemon["types"], key=lambda t: t["slot"])],
        "artwork": artwork.get("front_default") or pokemon["sprites"].get("front_default"),
    }


def analyze_team(members: list[dict]) -> dict:
    """Defensive weaknesses and STAB offensive coverage for a team (types only; abilities ignored)."""
    member_multipliers = [defensive_multipliers(m["types"]) for m in members]
    defense = []
    for attacker in TYPES:
        values = [mm[attacker] for mm in member_multipliers]
        defense.append({
            "type": attacker,
            "multipliers": values,
            "weak": sum(v > 1 for v in values),
            "resist": sum(0 < v < 1 for v in values),
            "immune": sum(v == 0 for v in values),
        })

    # Flag a type when 3+ members are weak to it, or 2+ are weak and nobody resists it.
    # "major" when weak members outnumber resisting ones by 3 or more (e.g. 5 weak, 1 resists).
    warnings = []
    for row in defense:
        covered = row["resist"] + row["immune"]
        if row["weak"] >= 3 or (row["weak"] >= 2 and covered == 0):
            net = row["weak"] - covered
            warnings.append({**{k: row[k] for k in ("type", "weak", "resist", "immune")},
                             "severity": "major" if row["weak"] >= 3 and net >= 3 else "watch"})
    warnings.sort(key=lambda w: (w["severity"] != "major", -(w["weak"] - w["resist"] - w["immune"]), -w["weak"]))

    # Offense: which defending types each member's own types hit super-effectively (STAB).
    hits: dict[str, list[str]] = {t: [] for t in TYPES}
    for m in members:
        for t in m["types"]:
            for target in _get_json(f"type/{t}")["damage_relations"].get("double_damage_to", []):
                if target["name"] in hits and m["display"] not in hits[target["name"]]:
                    hits[target["name"]].append(m["display"])
    return {
        "defense": defense,
        "warnings": warnings,
        "coverage": {
            "hits": {t: who for t, who in hits.items() if who},
            "gaps": [t for t, who in hits.items() if not who],
        },
    }
