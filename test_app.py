import unittest
from unittest import mock

import pokeapi
from main import app

API = "https://pokeapi.co/api/v2"


def species_ref(id_, name):
    return {"name": name, "url": f"{API}/pokemon-species/{id_}/"}


def chain_node(id_, name, evolves_to=(), details=None):
    return {"species": species_ref(id_, name), "evolution_details": details or [], "evolves_to": list(evolves_to)}


EN = {"name": "en", "url": f"{API}/language/9/"}

FIXTURES = {
    "pokemon?limit=2000": {"results": [{"name": n, "url": f"{API}/pokemon/{i}/"} for i, n in [
        (1, "bulbasaur"), (4, "charmander"), (5, "charmeleon"), (6, "charizard"), (25, "pikachu"),
        (122, "mr-mime"), (386, "deoxys-normal"), (10001, "deoxys-attack"),
        (10034, "charizard-mega-x"), (10035, "charizard-mega-y"), (10196, "charizard-gmax"),
    ]]},
    "pokemon-species?limit=2000": {"results": [
        species_ref(6, "charizard"), species_ref(1, "bulbasaur"), species_ref(4, "charmander"),
        species_ref(5, "charmeleon"), species_ref(25, "pikachu"), species_ref(122, "mr-mime"),
        species_ref(386, "deoxys"), species_ref(29, "nidoran-f"),
    ]},
    "pokemon-species/charizard": {
        "id": 6, "name": "charizard",
        "names": [{"name": "Charizard", "language": EN}],
        "genera": [{"genus": "Flame Pokémon", "language": EN}],
        "flavor_text_entries": [{"flavor_text": "Spits fire that\nis hot enough\fto melt boulders.", "language": EN,
                                 "version": {"name": "red"}}],
        "generation": {"name": "generation-i"},
        "is_legendary": False, "is_mythical": False,
        "evolution_chain": {"url": f"{API}/evolution-chain/2/"},
        "varieties": [
            {"is_default": True, "pokemon": {"name": "charizard", "url": f"{API}/pokemon/6/"}},
            {"is_default": False, "pokemon": {"name": "charizard-mega-x", "url": f"{API}/pokemon/10034/"}},
            {"is_default": False, "pokemon": {"name": "charizard-mega-y", "url": f"{API}/pokemon/10035/"}},
            {"is_default": False, "pokemon": {"name": "charizard-gmax", "url": f"{API}/pokemon/10196/"}},
        ],
    },
    "pokemon-species/deoxys": {
        "id": 386, "name": "deoxys", "names": [], "genera": [], "flavor_text_entries": [],
        "generation": {"name": "generation-iii"}, "is_legendary": False, "is_mythical": True,
        "evolution_chain": None,
        "varieties": [{"is_default": True, "pokemon": {"name": "deoxys-normal", "url": f"{API}/pokemon/386/"}}],
    },
    "pokemon/6": {
        "height": 17, "weight": 905,
        "types": [{"slot": 2, "type": {"name": "flying"}}, {"slot": 1, "type": {"name": "fire"}}],
        "abilities": [
            {"slot": 3, "is_hidden": True, "ability": {"name": "solar-power"}},
            {"slot": 1, "is_hidden": False, "ability": {"name": "blaze"}},
        ],
        "stats": [{"base_stat": 78, "effort": 0, "stat": {"name": "hp"}},
                  {"base_stat": 100, "effort": 3, "stat": {"name": "special-attack"}}],
        "sprites": {"front_default": "front.png", "front_shiny": "shiny.png",
                    "other": {"official-artwork": {"front_default": "art.png", "front_shiny": "art-shiny.png"}}},
        "cries": {"latest": "6.ogg"},
    },
    "pokemon/10034": {
        "height": 17, "weight": 1105,
        "types": [{"slot": 1, "type": {"name": "fire"}}, {"slot": 2, "type": {"name": "dragon"}}],
        "abilities": [{"slot": 1, "is_hidden": False, "ability": {"name": "tough-claws"}}],
        "stats": [{"base_stat": 130, "effort": 3, "stat": {"name": "attack"}}],
        "sprites": {"other": {"official-artwork": {"front_default": "megax.png", "front_shiny": "megax-shiny.png"}}},
        "cries": {"latest": "6.ogg"},
    },
    "pokemon/386": {
        "height": 17, "weight": 608, "types": [{"slot": 1, "type": {"name": "psychic"}}],
        "abilities": [], "stats": [], "sprites": {"front_default": "deoxys.png"}, "cries": None,
    },
    f"{API}/evolution-chain/2/": {"chain": chain_node(4, "charmander", [
        chain_node(5, "charmeleon", [
            chain_node(6, "charizard", details=[{"trigger": {"name": "level-up"}, "min_level": 36}]),
        ], details=[{"trigger": {"name": "level-up"}, "min_level": 16}]),
    ])},
    "type/fire": {"damage_relations": {
        "double_damage_from": [{"name": "ground"}, {"name": "rock"}, {"name": "water"}],
        "half_damage_from": [{"name": n} for n in ("bug", "steel", "fire", "grass", "ice", "fairy")],
        "no_damage_from": [],
    }},
    "type/flying": {"damage_relations": {
        "double_damage_from": [{"name": "rock"}, {"name": "electric"}, {"name": "ice"}],
        "half_damage_from": [{"name": "fighting"}, {"name": "bug"}, {"name": "grass"}],
        "no_damage_from": [{"name": "ground"}],
    }},
    "type/dragon": {"damage_relations": {
        "double_damage_from": [{"name": "ice"}, {"name": "dragon"}, {"name": "fairy"}],
        "half_damage_from": [{"name": n} for n in ("fire", "water", "grass", "electric")],
        "no_damage_from": [],
    }},
    "type/psychic": {"damage_relations": {
        "double_damage_from": [{"name": "bug"}, {"name": "ghost"}, {"name": "dark"}],
        "half_damage_from": [{"name": "fighting"}, {"name": "psychic"}],
        "no_damage_from": [],
    }},
}


def fake_get_json(path):
    if path not in FIXTURES:
        raise pokeapi.NotFound(path)
    return FIXTURES[path]


class PokeapiTestCase(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(pokeapi, "_get_json", side_effect=fake_get_json)
        self.get_json = patcher.start()
        self.addCleanup(patcher.stop)


class NormalizeTest(unittest.TestCase):
    def test_cases(self):
        cases = {
            "Mr. Mime": "mr-mime", "  PIKACHU ": "pikachu", "#025": "25", "0006": "6",
            "Nidoran♀": "nidoran-f", "Farfetch'd": "farfetchd", "Type: Null": "type-null",
            "Flabébé": "flabebe", "ho oh": "ho-oh",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(pokeapi.normalize(raw), expected)


class SearchTest(PokeapiTestCase):
    def test_prefix_before_substring(self):
        names = [r["name"] for r in pokeapi.search("char")]
        # Species first (prefix order), then forms that contain the query
        self.assertEqual(names, ["charmander", "charmeleon", "charizard",
                                 "charizard-mega-x", "charizard-mega-y", "charizard-gmax"])

    def test_substring_match(self):
        self.assertEqual([r["name"] for r in pokeapi.search("mime")], ["mr-mime"])

    def test_number_search(self):
        self.assertEqual([r["name"] for r in pokeapi.search("#25")], ["pikachu"])

    def test_results_include_display_name(self):
        self.assertEqual(pokeapi.search("mr. mime")[0]["display"], "Mr Mime")

    def test_resolve_by_number_and_name(self):
        self.assertEqual(pokeapi.resolve("6"), ("charizard", None))
        self.assertEqual(pokeapi.resolve("Mr. Mime"), ("mr-mime", None))

    def test_resolve_forms(self):
        cases = {
            "Mega Charizard X": ("charizard", "charizard-mega-x"),
            "charizard-mega-y": ("charizard", "charizard-mega-y"),
            "Gigantamax Charizard": ("charizard", "charizard-gmax"),
            "deoxys attack": ("deoxys", "deoxys-attack"),
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(pokeapi.resolve(query), expected)

    def test_search_mega_prefix(self):
        results = pokeapi.search("mega char")
        self.assertEqual([r["display"] for r in results], ["Mega Charizard X", "Mega Charizard Y"])
        self.assertEqual(results[0]["id"], 6)  # species number, not the form's internal id

    def test_search_includes_forms_after_species(self):
        names = [r["name"] for r in pokeapi.search("charizard")]
        self.assertEqual(names, ["charizard", "charizard-mega-x", "charizard-mega-y", "charizard-gmax"])

    def test_resolve_typo_suggests(self):
        with self.assertRaises(pokeapi.NotFound) as ctx:
            pokeapi.resolve("pikachuu")
        self.assertEqual(ctx.exception.args[0], ["Pikachu"])


class FormLabelTest(unittest.TestCase):
    def test_labels_and_titles(self):
        cases = [
            ("charizard", "charizard", "Charizard", "Charizard"),
            ("charizard", "charizard-mega-x", "Mega X", "Mega Charizard X"),
            ("garchomp", "garchomp-mega", "Mega", "Mega Garchomp"),
            ("charizard", "charizard-gmax", "Gigantamax", "Gigantamax Charizard"),
            ("raichu", "raichu-alola", "Alolan", "Alolan Raichu"),
            ("darmanitan", "darmanitan-galar-zen", "Galarian Zen", "Galarian Darmanitan (Zen)"),
            ("deoxys", "deoxys-attack", "Attack", "Deoxys (Attack)"),
            ("pikachu", "pikachu-alola-cap", "Alola Cap", "Pikachu (Alola Cap)"),
        ]
        for species, variety, label, title in cases:
            with self.subTest(variety=variety):
                self.assertEqual(pokeapi.form_label(species, variety), label)
                self.assertEqual(pokeapi.form_title(species, pokeapi.display_name(species), variety), title)

    def test_species_of_prefers_longest_match(self):
        index = [{"id": 122, "name": "mr-mime"}, {"id": 1, "name": "mr"}]
        self.assertEqual(pokeapi.species_of("mr-mime-galar", index)["id"], 122)


class GalleryTest(unittest.TestCase):
    SPRITES = {
        "versions": {
            "generation-i": {"red-blue": {"front_default": "rb.png", "front_transparent": "rb-t.png",
                                          "back_default": "rb-back.png"}},
            "generation-v": {"black-white": {
                "front_default": "bw.png", "front_shiny": "bw-s.png",
                "animated": {"front_default": "bw.gif", "front_shiny": "bw-s.gif"},
            }},
            "generation-ix": {"scarlet-violet": {"front_default": "sv.png"}, "legends-za": {"front_default": None}},
        },
        "other": {"home": {"front_default": "home.png", "front_shiny": "home-s.png"}},
    }

    def test_oldest_first_with_home_last(self):
        tiles = pokeapi.sprite_gallery(self.SPRITES, first_generation=1)
        self.assertEqual([t["game"] for t in tiles], ["Red / Blue", "Black / White", "Scarlet / Violet", "Pokémon HOME (3D)"])
        self.assertIsNone(tiles[0]["animated"])
        self.assertEqual(tiles[0]["sprites"]["front_default"], "rb-t.png")  # transparent copy preferred
        self.assertEqual(tiles[0]["sprites"]["back_default"], "rb-back.png")  # falls back when no copy
        self.assertEqual(tiles[1]["animated"]["front_default"], "bw.gif")

    def test_skips_games_before_the_pokemons_generation(self):
        # e.g. a Gen 9 Pokémon with fan-made Black/White-style sprites
        tiles = pokeapi.sprite_gallery(self.SPRITES, first_generation=9)
        self.assertEqual([t["game"] for t in tiles], ["Scarlet / Violet", "Pokémon HOME (3D)"])

    def test_flavor_texts_grouped_newest_first(self):
        species = {"flavor_text_entries": [
            {"flavor_text": "Old\ntext.", "language": EN, "version": {"name": "red"}},
            {"flavor_text": "Old text.", "language": EN, "version": {"name": "blue"}},
            {"flavor_text": "Ignore me.", "language": {"name": "ja"}, "version": {"name": "red"}},
            {"flavor_text": "New text.", "language": EN, "version": {"name": "lets-go-pikachu"}},
        ]}
        self.assertEqual(pokeapi.flavor_texts(species), [
            {"games": ["Let's Go, Pikachu!"], "text": "New text."},
            {"games": ["Red", "Blue"], "text": "Old text."},
        ])


class MatchupTest(PokeapiTestCase):
    def test_dual_type_multipliers(self):
        m = pokeapi.defensive_matchups(["fire", "flying"])
        self.assertEqual(m["4"], ["rock"])
        self.assertEqual(sorted(m["2"]), ["electric", "water"])
        self.assertEqual(sorted(m["0.25"]), ["bug", "grass"])
        self.assertEqual(sorted(m["0.5"]), ["fairy", "fighting", "fire", "steel"])
        self.assertEqual(m["0"], ["ground"])
        # Ice: 2x vs flying, 0.5x vs fire -> neutral, so it appears nowhere.
        self.assertFalse(any("ice" in v for v in m.values()))


class EvolutionTest(unittest.TestCase):
    def test_branching_chain(self):
        chain = chain_node(133, "eevee", [
            chain_node(134, "vaporeon", details=[{"trigger": {"name": "use-item"}, "item": {"name": "water-stone"}}]),
            chain_node(196, "espeon", details=[{"trigger": {"name": "level-up"}, "min_happiness": 160, "time_of_day": "day"}]),
            chain_node(700, "sylveon", details=[{"trigger": {"name": "level-up"}, "known_move_type": {"name": "fairy"}}]),
        ])
        stages = pokeapi.evolution_stages(chain)
        self.assertEqual([[m["name"] for m in s] for s in stages], [["eevee"], ["vaporeon", "espeon", "sylveon"]])
        self.assertEqual([m["trigger"] for m in stages[1]],
                         ["Water Stone", "high friendship, at day", "knowing a Fairy move"])
        self.assertTrue(stages[0][0]["artwork"].endswith("/133.png"))

    def test_trade_trigger(self):
        chain = chain_node(64, "kadabra", [chain_node(65, "alakazam", details=[{"trigger": {"name": "trade"}}])])
        self.assertEqual(pokeapi.evolution_stages(chain)[1][0]["trigger"], "Trade")


class CardTest(PokeapiTestCase):
    def test_full_card(self):
        card = pokeapi.get_card("Charizard")
        self.assertEqual(card["display"], "Charizard")
        self.assertEqual(card["types"], ["fire", "flying"])  # ordered by slot
        self.assertEqual((card["height_m"], card["weight_kg"]), (1.7, 90.5))
        self.assertEqual(card["abilities"], [{"name": "Blaze", "hidden": False}, {"name": "Solar Power", "hidden": True}])
        self.assertEqual(card["flavor_text"], "Spits fire that is hot enough to melt boulders.")
        self.assertEqual(card["generation"], "I")
        self.assertEqual(card["flavor_texts"][0]["text"], "Spits fire that is hot enough to melt boulders.")
        self.assertIn("cry_legacy", card)
        self.assertEqual(card["sprite_gallery"], [])  # fixture has no per-game sprites
        self.assertEqual((card["artwork"], card["artwork_shiny"], card["cry"]), ("art.png", "art-shiny.png", "6.ogg"))
        self.assertEqual([[m["name"] for m in s] for s in card["evolution"]],
                         [["charmander"], ["charmeleon"], ["charizard"]])
        self.assertEqual(card["evolution"][2][0]["trigger"], "Lv. 36")
        self.assertEqual(card["stats"][1], {"name": "special-attack", "value": 100, "ev_yield": 3})

    def test_default_card_lists_forms(self):
        card = pokeapi.get_card("charizard")
        self.assertEqual(card["form"], "charizard")
        self.assertEqual([f["label"] for f in card["forms"]], ["Charizard", "Mega X", "Mega Y", "Gigantamax"])
        self.assertEqual([f["default"] for f in card["forms"]], [True, False, False, False])

    def test_mega_form_card(self):
        card = pokeapi.get_card("Mega Charizard X")
        self.assertEqual(card["display"], "Mega Charizard X")
        self.assertEqual((card["id"], card["name"], card["form"]), (6, "charizard", "charizard-mega-x"))
        self.assertEqual(card["types"], ["fire", "dragon"])
        self.assertEqual(card["abilities"], [{"name": "Tough Claws", "hidden": False}])
        self.assertEqual(card["artwork"], "megax.png")
        self.assertEqual(card["weight_kg"], 110.5)
        # Fire/Dragon: no 4x weakness; Rock, Ground and Dragon are 2x
        self.assertEqual(card["matchups"]["4"], [])
        self.assertEqual(sorted(card["matchups"]["2"]), ["dragon", "ground", "rock"])
        self.assertEqual(sorted(card["matchups"]["0.25"]), ["fire", "grass"])
        # Species-level data is unchanged
        self.assertEqual(card["genus"], "Flame Pokémon")
        self.assertEqual(len(card["evolution"]), 3)

    def test_species_default_variety_used(self):
        card = pokeapi.get_card("deoxys")
        self.assertEqual(card["id"], 386)
        self.assertTrue(card["mythical"])
        self.assertEqual(card["evolution"], [])
        self.assertEqual(card["artwork"], "deoxys.png")  # falls back to the regular sprite
        self.assertEqual(card["display"], "Deoxys")  # default form keeps the plain species name
        self.assertEqual(card["form"], "deoxys-normal")
        self.assertIsNone(card["cry"])


class RouteTest(PokeapiTestCase):
    def setUp(self):
        super().setUp()
        self.client = app.test_client()

    def test_index(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'id="search-input"', resp.data)

    def test_assets_are_versioned(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertRegex(html, r'/static/scripts\.js\?v=[\w-]+')
        self.assertRegex(html, r'<body data-version="[\w-]+">')

    def test_index_has_instructions(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("How to use the Pokédex", html)
        self.assertEqual(html.count('class="step"'), 5)
        self.assertIn('data-try="charizard-mega-x"', html)

    def test_pokemon_found(self):
        resp = self.client.get("/api/pokemon/charizard")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["id"], 6)
        self.assertIn("max-age", resp.headers["Cache-Control"])

    def test_pokemon_not_found_with_suggestions(self):
        resp = self.client.get("/api/pokemon/charizrd")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["suggestions"], ["Charizard"])

    def test_invalid_query_rejected_before_upstream(self):
        resp = self.client.get("/api/pokemon/<script>alert(1)<%2Fscript>")
        self.assertEqual(resp.status_code, 400)
        self.get_json.assert_not_called()

    def test_upstream_failure_is_502(self):
        self.get_json.side_effect = pokeapi.UpstreamError("boom")
        resp = self.client.get("/api/pokemon/pikachu")
        self.assertEqual(resp.status_code, 502)
        self.assertIn("unavailable", resp.get_json()["error"])

    def test_mega_via_api(self):
        resp = self.client.get("/api/pokemon/mega-charizard-x")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["form"], "charizard-mega-x")

    def test_search_endpoint(self):
        resp = self.client.get("/api/search?q=pika")
        self.assertEqual([r["name"] for r in resp.get_json()["results"]], ["pikachu"])

    def test_search_long_query_ignored(self):
        resp = self.client.get("/api/search?q=" + "a" * 41)
        self.assertEqual(resp.get_json()["results"], [])

    def test_security_headers(self):
        headers = self.client.get("/").headers
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")


class UpstreamTest(unittest.TestCase):
    """_get_json itself, with the HTTP session mocked."""

    def setUp(self):
        pokeapi._get_json.cache_clear()

    def test_timeout_becomes_upstream_error(self):
        with mock.patch.object(pokeapi._session, "get", side_effect=pokeapi.requests.Timeout("slow")):
            with self.assertRaises(pokeapi.UpstreamError):
                pokeapi._get_json("pokemon/1")

    def test_404_becomes_not_found(self):
        resp = mock.Mock(status_code=404, ok=False)
        with mock.patch.object(pokeapi._session, "get", return_value=resp) as get:
            with self.assertRaises(pokeapi.NotFound):
                pokeapi._get_json("pokemon/nope")
            self.assertEqual(get.call_args.kwargs["timeout"], pokeapi.TIMEOUT_SECONDS)

    def test_success_is_cached(self):
        resp = mock.Mock(status_code=200, ok=True)
        resp.json.return_value = {"ok": 1}
        with mock.patch.object(pokeapi._session, "get", return_value=resp) as get:
            pokeapi._get_json("pokemon/1")
            pokeapi._get_json("pokemon/1")
            self.assertEqual(get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
