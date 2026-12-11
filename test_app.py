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
        "gender_rate": 1, "capture_rate": 45, "base_happiness": 50, "hatch_counter": 20,
        "egg_groups": [{"name": "monster"}, {"name": "dragon"}], "growth_rate": {"name": "medium-slow"},
        "evolves_from_species": {"name": "charmeleon"},
        "pokedex_numbers": [{"entry_number": 6, "pokedex": {"name": "national"}},
                            {"entry_number": 36, "pokedex": {"name": "kitakami"}}],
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
    "pokemon-species/charmeleon": {"name": "charmeleon", "names": [{"name": "Charmeleon", "language": EN}]},
    "ability/blaze": {"effect_entries": [{"short_effect": "Strengthens fire moves\nin a pinch.", "language": EN}]},
    "ability/solar-power": {"effect_entries": [], "flavor_text_entries": [
        {"flavor_text": "Boosts Sp. Atk in harsh sunlight.", "language": EN}]},
    "ability/tough-claws": {"effect_entries": [{"short_effect": "Boosts contact moves.", "language": EN}]},
    "pokemon/6/encounters": [{
        "location_area": {"name": "route-4-area"},
        "version_details": [
            {"version": {"name": "red", "url": f"{API}/version/1/"}, "encounter_details": [
                {"min_level": 5, "max_level": 5, "chance": 10, "method": {"name": "walk"}, "condition_values": []},
                {"min_level": 7, "max_level": 7, "chance": 5, "method": {"name": "walk"}, "condition_values": []},
                {"min_level": 9, "max_level": 9, "chance": 4, "method": {"name": "surf"},
                 "condition_values": [{"name": "time-night"}, {"name": "swarm-no"}]},
            ]},
            {"version": {"name": "sword", "url": f"{API}/version/33/"}, "encounter_details": [
                {"min_level": 50, "max_level": 50, "chance": 100, "method": {"name": "wanderer"},
                 "condition_values": [{"name": "weather-intense-sun"}]},
            ]},
        ],
    }],
    "pokemon/10034/encounters": [],
    "version-group/scarlet-violet": {"name": "scarlet-violet", "versions": [{"name": "scarlet"}, {"name": "violet"}]},
    "version-group/red-blue": {"name": "red-blue", "versions": [{"name": "red"}, {"name": "blue"}]},
    "move/earthquake": {"names": [{"name": "Earthquake", "language": EN}], "type": {"name": "ground"},
                        "damage_class": {"name": "physical"}, "power": 100, "accuracy": 100, "pp": 10,
                        "machines": [{"machine": {"url": f"{API}/machine/1/"}, "version_group": {"name": "scarlet-violet"}}]},
    "move/ember": {"names": [{"name": "Ember", "language": EN}], "type": {"name": "fire"},
                   "damage_class": {"name": "special"}, "power": 40, "accuracy": 100, "pp": 25, "machines": []},
    "move/dragon-dance": {"names": [{"name": "Dragon Dance", "language": EN}], "type": {"name": "dragon"},
                          "damage_class": {"name": "status"}, "power": None, "accuracy": None, "pp": 20, "machines": []},
    f"{API}/machine/1/": {"item": {"name": "tm149"}},
    "pokemon/6": {
        "id": 6,
        "moves": [
            {"move": {"name": "ember"}, "version_group_details": [
                {"level_learned_at": 1, "move_learn_method": {"name": "level-up"},
                 "version_group": {"name": "scarlet-violet", "url": f"{API}/version-group/25/"}},
                {"level_learned_at": 9, "move_learn_method": {"name": "level-up"},
                 "version_group": {"name": "red-blue", "url": f"{API}/version-group/1/"}},
            ]},
            {"move": {"name": "earthquake"}, "version_group_details": [
                {"level_learned_at": 0, "move_learn_method": {"name": "machine"},
                 "version_group": {"name": "scarlet-violet", "url": f"{API}/version-group/25/"}},
            ]},
            {"move": {"name": "dragon-dance"}, "version_group_details": [
                {"level_learned_at": 0, "move_learn_method": {"name": "egg"},
                 "version_group": {"name": "scarlet-violet", "url": f"{API}/version-group/25/"}},
            ]},
        ],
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
        "id": 10034, "moves": [],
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
        "double_damage_to": [{"name": n} for n in ("grass", "ice", "bug", "steel")],
    }},
    "type/flying": {"damage_relations": {
        "double_damage_from": [{"name": "rock"}, {"name": "electric"}, {"name": "ice"}],
        "half_damage_from": [{"name": "fighting"}, {"name": "bug"}, {"name": "grass"}],
        "no_damage_from": [{"name": "ground"}],
        "double_damage_to": [{"name": n} for n in ("grass", "fighting", "bug")],
    }},
    "type/dragon": {"damage_relations": {
        "double_damage_from": [{"name": "ice"}, {"name": "dragon"}, {"name": "fairy"}],
        "half_damage_from": [{"name": n} for n in ("fire", "water", "grass", "electric")],
        "no_damage_from": [],
        "double_damage_to": [{"name": "dragon"}],
    }},
    "type/psychic": {"damage_relations": {
        "double_damage_from": [{"name": "bug"}, {"name": "ghost"}, {"name": "dark"}],
        "half_damage_from": [{"name": "fighting"}, {"name": "psychic"}],
        "no_damage_from": [],
        "double_damage_to": [{"name": "fighting"}, {"name": "poison"}],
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


class MovesTest(PokeapiTestCase):
    def test_moves_for_newest_game_by_default(self):
        data = pokeapi.get_moves("charizard")
        self.assertEqual(data["games"], [{"id": "scarlet-violet", "label": "Scarlet / Violet"},
                                         {"id": "red-blue", "label": "Red / Blue"}])
        self.assertEqual(data["game"], "scarlet-violet")
        moves = data["moves"]
        self.assertEqual([(m["display"], m["level"]) for m in moves["level-up"]], [("Ember", 1)])
        self.assertEqual(moves["machine"][0]["machine"], "TM149")
        self.assertEqual((moves["machine"][0]["type"], moves["machine"][0]["power"]), ("ground", 100))
        self.assertEqual(moves["egg"][0]["category"], "status")

    def test_moves_for_chosen_game(self):
        data = pokeapi.get_moves("charizard", "red-blue")
        self.assertEqual([(m["display"], m["level"]) for m in data["moves"]["level-up"]], [("Ember", 9)])
        self.assertEqual(data["moves"]["machine"], [])

    def test_unknown_game_falls_back_to_newest(self):
        self.assertEqual(pokeapi.get_moves("charizard", "nope")["game"], "scarlet-violet")

    def test_form_without_moves_uses_base_form(self):
        data = pokeapi.get_moves("mega charizard x")
        self.assertIn("base form", data["note"])
        self.assertEqual(data["game"], "scarlet-violet")


class TeamTest(PokeapiTestCase):
    def team(self):
        return [pokeapi.team_member(q) for q in ("charizard", "mega charizard x", "deoxys")]

    def test_member_shape(self):
        m = pokeapi.team_member("mega charizard x")
        self.assertEqual((m["display"], m["form"], m["types"], m["id"]),
                         ("Mega Charizard X", "charizard-mega-x", ["fire", "dragon"], 6))

    def test_defense_and_warnings(self):
        a = pokeapi.analyze_team(self.team())
        rock = next(r for r in a["defense"] if r["type"] == "rock")
        self.assertEqual(rock["multipliers"], [4, 2, 1])
        self.assertEqual((rock["weak"], rock["resist"], rock["immune"]), (2, 0, 0))
        ground = next(r for r in a["defense"] if r["type"] == "ground")
        self.assertEqual((ground["weak"], ground["immune"]), (1, 1))  # Flying is immune
        self.assertEqual([(w["type"], w["severity"]) for w in a["warnings"]], [("rock", "watch")])

    def test_major_warning_when_three_weak_and_none_resist(self):
        a = pokeapi.analyze_team([pokeapi.team_member("charizard")] * 3)
        rock = next(w for w in a["warnings"] if w["type"] == "rock")
        self.assertEqual((rock["weak"], rock["severity"]), (3, "major"))
        self.assertEqual(a["warnings"][0]["severity"], "major")  # majors sort first

    def test_severity_uses_weak_minus_resist(self):
        # 3 Charizards + Mega Charizard X: all four are weak to Rock and none resist it -> major
        team = [pokeapi.team_member("charizard")] * 3 + [pokeapi.team_member("mega charizard x")]
        rows = {w["type"]: w for w in pokeapi.analyze_team(team)["warnings"]}
        self.assertEqual((rows["rock"]["weak"], rows["rock"]["severity"]), (4, "major"))
        # Electric: 3 weak (Charizard), Mega X resists -> net 2 -> only "watch"
        self.assertEqual((rows["electric"]["weak"], rows["electric"]["resist"], rows["electric"]["severity"]), (3, 1, "watch"))

    def test_stab_coverage(self):
        cov = pokeapi.analyze_team(self.team())["coverage"]
        self.assertEqual(cov["hits"]["fighting"], ["Charizard", "Deoxys"])
        self.assertEqual(cov["hits"]["dragon"], ["Mega Charizard X"])
        self.assertEqual(sorted(cov["gaps"]), sorted(["normal", "fire", "water", "electric", "ground", "flying",
                                                      "psychic", "rock", "ghost", "dark", "fairy"]))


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
            ("meowstic", "meowstic-male-mega", "Mega (Male)", "Mega Meowstic (Male)"),
            ("urshifu", "urshifu-rapid-strike-gmax", "Gigantamax (Rapid Strike)", "Gigantamax Urshifu (Rapid Strike)"),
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
        self.assertEqual(card["abilities"], [
            {"name": "Blaze", "hidden": False, "description": "Strengthens fire moves in a pinch."},
            {"name": "Solar Power", "hidden": True, "description": "Boosts Sp. Atk in harsh sunlight."},  # flavor fallback
        ])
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
        self.assertEqual(card["abilities"], [{"name": "Tough Claws", "hidden": False, "description": "Boosts contact moves."}])
        self.assertEqual(card["artwork"], "megax.png")
        self.assertEqual(card["weight_kg"], 110.5)
        # Fire/Dragon: no 4x weakness; Rock, Ground and Dragon are 2x
        self.assertEqual(card["matchups"]["4"], [])
        self.assertEqual(sorted(card["matchups"]["2"]), ["dragon", "ground", "rock"])
        self.assertEqual(sorted(card["matchups"]["0.25"]), ["fire", "grass"])
        # Species-level data is unchanged
        self.assertEqual(card["genus"], "Flame Pokémon")
        self.assertEqual(len(card["evolution"]), 3)

    def test_breeding_and_training(self):
        b = pokeapi.get_card("charizard")["breeding"]
        self.assertEqual(b["gender"], {"female": 12.5, "male": 87.5})
        self.assertEqual(b["egg_groups"], ["Monster", "Dragon"])
        self.assertEqual((b["egg_cycles"], b["capture_rate"], b["catch_chance"]), (20, 45, 5.9))
        self.assertEqual((b["base_friendship"], b["growth_rate"]), (50, "Medium Slow"))

    def test_locations(self):
        loc = pokeapi.get_card("charizard")["locations"]
        self.assertEqual([g["game"] for g in loc["wild"]], ["Sword", "Red"])  # newest first (release order)
        sword, red = loc["wild"]
        self.assertEqual(sword["locations"], [{"area": "Route 4", "method": "Wandering",
                                               "conditions": ["Intense Sun weather"], "levels": "Lv. 50", "chance": 100}])
        walk = next(r for r in red["locations"] if r["method"] == "Walking")
        self.assertEqual((walk["levels"], walk["chance"]), ("Lv. 5–7", 15))  # two slots merged
        surf = next(r for r in red["locations"] if r["method"] == "Surfing")
        self.assertEqual(surf["conditions"], ["Night"])  # "swarm-no" dropped
        self.assertEqual(loc["evolves_from"], "Charmeleon")
        sv = next(g for g in loc["newer_games"] if g["game"] == "Scarlet / Violet")
        self.assertEqual(sv["dexes"], [{"name": "Kitakami (The Teal Mask)", "number": 36}])
        self.assertTrue(loc["bulbapedia"].startswith("https://bulbapedia.bulbagarden.net/wiki/Charizard_(Pok%C3%A9mon)"))

    def test_identical_versions_merge_and_sort_by_release(self):
        def area(version, vid, level):
            return {"location_area": {"name": "route-1-area"}, "version_details": [
                {"version": {"name": version, "url": f"{API}/version/{vid}/"}, "encounter_details": [
                    {"min_level": level, "max_level": level, "chance": 20, "method": {"name": "walk"}, "condition_values": []}]}]}
        # blue-japan has a higher PokeAPI id than red, but was released earlier
        games = pokeapi.wild_locations([area("red", 1, 3), area("blue", 2, 3), area("blue-japan", 47, 2)])
        self.assertEqual([g["game"] for g in games], ["Red / Blue", "Blue (Japan)"])

    def test_mega_locations_fall_back_to_base_form(self):
        loc = pokeapi.get_card("mega charizard x")["locations"]
        self.assertIn("isn't caught directly", loc["note"])
        self.assertEqual(len(loc["wild"]), 2)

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
        self.assertRegex(html, r'<body data-version="[\w-]+"')

    def test_index_has_instructions(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("How to use the Pokédex", html)
        self.assertEqual(html.count('class="step"'), 7)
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

    def test_moves_endpoint(self):
        resp = self.client.get("/api/moves/charizard?game=red-blue")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["game"], "red-blue")
        self.assertEqual(self.client.get("/api/moves/charizard?game=<x>").status_code, 400)

    def test_team_endpoint(self):
        resp = self.client.get("/api/team?members=charizard,mega-charizard-x,deoxys,missingno")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual([m["form"] for m in data["members"]], ["charizard", "charizard-mega-x", "deoxys-normal"])
        self.assertEqual(data["errors"], [{"query": "missingno", "error": "Pokémon not found"}])
        self.assertEqual(data["analysis"]["warnings"][0]["type"], "rock")

    def test_team_endpoint_limits(self):
        self.assertEqual(self.client.get("/api/team?members=" + ",".join(["pikachu"] * 7)).status_code, 400)
        self.assertEqual(self.client.get("/api/team?members=pikachu,<x>").status_code, 400)
        empty = self.client.get("/api/team?members=").get_json()
        self.assertEqual((empty["members"], empty["analysis"]), ([], None))

    def test_browse_and_quiz_pages(self):
        for path, marker in (("/browse", 'id="browse-grid"'), ("/quiz", 'id="quiz-img"')):
            with self.subTest(path=path):
                html = self.client.get(path).get_data(as_text=True)
                self.assertIn(marker, html)
                self.assertIn(f'href="{path}" aria-current="page"', html)  # active nav link
                self.assertRegex(html, r'data-index-url="/static/data/pokedex-index\.json\?v=')

    def test_index_file_is_complete(self):
        import json
        from pathlib import Path
        data = json.loads((Path(__file__).parent / "static" / "data" / "pokedex-index.json").read_text())
        self.assertGreaterEqual(data["species"], 1025)
        kinds = {e["kind"] for e in data["pokemon"]}
        self.assertTrue({"base", "mega", "gmax", "regional"} <= kinds)
        e = next(e for e in data["pokemon"] if e["form"] == "charizard-mega-x")
        self.assertEqual((e["display"], e["num"], e["types"], len(e["stats"])), ("Mega Charizard X", 6, ["fire", "dragon"], 6))

    def test_team_page(self):
        resp = self.client.get("/team")
        self.assertEqual(resp.status_code, 200)
        self.assertIn('id="team-slots"', resp.get_data(as_text=True))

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
