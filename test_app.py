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
    "pokemon-species?limit=2000": {"results": [
        species_ref(6, "charizard"), species_ref(1, "bulbasaur"), species_ref(4, "charmander"),
        species_ref(5, "charmeleon"), species_ref(25, "pikachu"), species_ref(122, "mr-mime"),
        species_ref(386, "deoxys"), species_ref(29, "nidoran-f"),
    ]},
    "pokemon-species/charizard": {
        "id": 6, "name": "charizard",
        "names": [{"name": "Charizard", "language": EN}],
        "genera": [{"genus": "Flame Pokémon", "language": EN}],
        "flavor_text_entries": [{"flavor_text": "Spits fire that\nis hot enough\fto melt boulders.", "language": EN}],
        "generation": {"name": "generation-i"},
        "is_legendary": False, "is_mythical": False,
        "evolution_chain": {"url": f"{API}/evolution-chain/2/"},
        "varieties": [
            {"is_default": True, "pokemon": {"name": "charizard", "url": f"{API}/pokemon/6/"}},
            {"is_default": False, "pokemon": {"name": "charizard-mega-x", "url": f"{API}/pokemon/10034/"}},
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
        self.assertEqual(names, ["charmander", "charmeleon", "charizard"])

    def test_substring_match(self):
        self.assertEqual([r["name"] for r in pokeapi.search("mime")], ["mr-mime"])

    def test_number_search(self):
        self.assertEqual([r["name"] for r in pokeapi.search("#25")], ["pikachu"])

    def test_results_include_display_name(self):
        self.assertEqual(pokeapi.search("mr. mime")[0]["display"], "Mr Mime")

    def test_resolve_by_number_and_name(self):
        self.assertEqual(pokeapi.resolve("6"), "charizard")
        self.assertEqual(pokeapi.resolve("Mr. Mime"), "mr-mime")

    def test_resolve_typo_suggests(self):
        with self.assertRaises(pokeapi.NotFound) as ctx:
            pokeapi.resolve("pikachuu")
        self.assertEqual(ctx.exception.args[0], ["Pikachu"])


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
        self.assertEqual((card["artwork"], card["artwork_shiny"], card["cry"]), ("art.png", "art-shiny.png", "6.ogg"))
        self.assertEqual([[m["name"] for m in s] for s in card["evolution"]],
                         [["charmander"], ["charmeleon"], ["charizard"]])
        self.assertEqual(card["evolution"][2][0]["trigger"], "Lv. 36")
        self.assertEqual(card["stats"][1], {"name": "special-attack", "value": 100, "ev_yield": 3})

    def test_species_default_variety_used(self):
        card = pokeapi.get_card("deoxys")
        self.assertEqual(card["id"], 386)
        self.assertTrue(card["mythical"])
        self.assertEqual(card["evolution"], [])
        self.assertEqual(card["artwork"], "deoxys.png")  # falls back to the regular sprite
        self.assertIsNone(card["cry"])


class RouteTest(PokeapiTestCase):
    def setUp(self):
        super().setUp()
        self.client = app.test_client()

    def test_index(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'id="search-input"', resp.data)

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
