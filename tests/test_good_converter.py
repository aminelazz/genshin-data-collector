"""Unit tests for the HoYoLAB -> GOOD v2 converter."""

from __future__ import annotations

import unittest

from genshin.models.genshin.chronicle.characters import GenshinDetailCharacters

from src.good_converter import (
    convert_to_detailed_summary,
    convert_to_good,
    extract_talents,
    infer_character_ascension,
    parse_stat_value,
    to_good_pascal_case,
)


def _make_sample_payload() -> dict:
    """Build a realistic HoYoLAB character/detail API payload matching genshin.py models."""
    return {
        "property_map": {
            "2": {"property_type": 2, "name": "HP", "icon": "", "filter_name": "HP"},
            "3": {"property_type": 3, "name": "HP", "icon": "", "filter_name": "HP%"},
            "5": {"property_type": 5, "name": "ATK", "icon": "", "filter_name": "ATK"},
            "6": {"property_type": 6, "name": "ATK", "icon": "", "filter_name": "ATK%"},
            "20": {"property_type": 20, "name": "CRIT\xa0Rate", "icon": "", "filter_name": "CRIT Rate"},
            "22": {"property_type": 22, "name": "CRIT\xa0DMG", "icon": "", "filter_name": "CRIT DMG"},
            "23": {"property_type": 23, "name": "Energy Recharge", "icon": "", "filter_name": "ER"},
            "28": {"property_type": 28, "name": "Elemental Mastery", "icon": "", "filter_name": "EM"},
            "40": {"property_type": 40, "name": "Pyro DMG Bonus", "icon": "", "filter_name": "Pyro DMG"},
            "2000": {"property_type": 2000, "name": "Max HP", "icon": "", "filter_name": "HP"},
            "2001": {"property_type": 2001, "name": "ATK", "icon": "", "filter_name": "ATK"},
        },
        "relic_property_options": {},
        "relic_wiki": {},
        "weapon_wiki": {},
        "avatar_wiki": {},
        "list": [
            {
                "base": {
                    "id": 10000046,
                    "icon": "https://example.com/hutao.png",
                    "name": "Hu Tao",
                    "element": "Pyro",
                    "fetter": 10,
                    "level": 90,
                    "rarity": 5,
                    "actived_constellation_num": 1,
                    "image": "https://example.com/hutao_card.png",
                    "is_chosen": False,
                    "weapon_type": 13,
                },
                "weapon": {
                    "id": 13501,
                    "icon": "https://example.com/homa.png",
                    "name": "Staff of Homa",
                    "rarity": 5,
                    "level": 90,
                    "type": 13,
                    "affix_level": 1,
                    "promote_level": 6,
                    "main_property": {"property_type": 5, "base": "608", "add": "", "final": "608"},
                    "sub_property": {"property_type": 22, "base": "66.2%", "add": "", "final": "66.2%"},
                },
                "relics": [
                    {
                        "id": 75543,
                        "icon": "https://example.com/flower.png",
                        "name": "Witch's Flower of Blaze",
                        "pos_name": "Flower of Life",
                        "pos": 1,
                        "rarity": 5,
                        "level": 20,
                        "set": {
                            "id": 15006,
                            "name": "Crimson Witch of Flames",
                            "affixes": [],
                        },
                        "main_property": {"property_type": 2, "value": "4,780", "times": 0},
                        "sub_property_list": [
                            {"property_type": 20, "value": "10.5%", "times": 2},
                            {"property_type": 22, "value": "21.0%", "times": 2},
                            {"property_type": 3, "value": "9.9%", "times": 1},
                            {"property_type": 28, "value": "23", "times": 0},
                        ],
                    },
                    {
                        "id": 75513,
                        "icon": "https://example.com/goblet.png",
                        "name": "Witch's Heart Flames",
                        "pos_name": "Goblet of Eonothem",
                        "pos": 4,
                        "rarity": 5,
                        "level": 20,
                        "set": {
                            "id": 15006,
                            "name": "Crimson Witch of Flames",
                            "affixes": [],
                        },
                        "main_property": {"property_type": 40, "value": "46.6%", "times": 0},
                        "sub_property_list": [
                            {"property_type": 20, "value": "7.0%", "times": 1},
                            {"property_type": 22, "value": "14.8%", "times": 1},
                        ],
                    },
                ],
                "constellations": [],
                "costumes": [],
                "skills": [
                    {
                        "skill_id": 10461,
                        "skill_type": 1,
                        "name": "Normal Attack: Secret Spear of Wangsheng",
                        "level": 10,
                        "desc": "",
                        "skill_affix_list": [],
                        "icon": "",
                        "is_unlock": True,
                    },
                    {
                        "skill_id": 10462,
                        "skill_type": 1,
                        "name": "Guide to Afterlife",
                        "level": 10,
                        "desc": "",
                        "skill_affix_list": [],
                        "icon": "",
                        "is_unlock": True,
                    },
                    {
                        "skill_id": 10465,
                        "skill_type": 1,
                        "name": "Spirit Soother",
                        "level": 9,
                        "desc": "",
                        "skill_affix_list": [],
                        "icon": "",
                        "is_unlock": True,
                    },
                ],
                "selected_properties": [],
                "base_properties": [
                    {"property_type": 2000, "base": "15552", "add": "17500", "final": "33052"},
                    {"property_type": 2001, "base": "715", "add": "650", "final": "1365"},
                ],
                "extra_properties": [
                    {"property_type": 20, "base": "", "add": "", "final": "72.5%"},
                    {"property_type": 22, "base": "", "add": "", "final": "224.8%"},
                ],
                "element_properties": [
                    {"property_type": 40, "base": "", "add": "", "final": "61.6%"},
                ],
            },
            {
                "base": {
                    "id": 10000005,
                    "icon": "https://example.com/traveler.png",
                    "name": "Traveler",
                    "element": "Dendro",
                    "fetter": 1,
                    "level": 80,
                    "rarity": 5,
                    "actived_constellation_num": 6,
                    "image": "https://example.com/traveler_card.png",
                    "is_chosen": False,
                    "weapon_type": 1,
                },
                "weapon": {
                    "id": 11401,
                    "icon": "https://example.com/fav.png",
                    "name": "Favonius Sword",
                    "rarity": 4,
                    "level": 90,
                    "type": 1,
                    "affix_level": 5,
                    "promote_level": 6,
                    "main_property": {"property_type": 5, "base": "454", "add": "", "final": "454"},
                    "sub_property": {"property_type": 23, "base": "61.3%", "add": "", "final": "61.3%"},
                },
                "relics": [],
                "constellations": [],
                "costumes": [],
                "skills": [
                    {
                        "skill_id": 1,
                        "skill_type": 1,
                        "name": "Normal Attack",
                        "level": 1,
                        "desc": "",
                        "skill_affix_list": [],
                        "icon": "",
                        "is_unlock": True,
                    },
                    {
                        "skill_id": 2,
                        "skill_type": 1,
                        "name": "Razorgrass Blade",
                        "level": 6,
                        "desc": "",
                        "skill_affix_list": [],
                        "icon": "",
                        "is_unlock": True,
                    },
                    {
                        "skill_id": 3,
                        "skill_type": 1,
                        "name": "Surgent Manifestation",
                        "level": 9,
                        "desc": "",
                        "skill_affix_list": [],
                        "icon": "",
                        "is_unlock": True,
                    },
                ],
                "selected_properties": [],
                "base_properties": [],
                "extra_properties": [],
                "element_properties": [],
            },
        ],
    }


class GoodConverterTests(unittest.TestCase):
    def test_pascal_case_normalization(self) -> None:
        self.assertEqual(to_good_pascal_case("Hu Tao"), "HuTao")
        self.assertEqual(to_good_pascal_case("Wolf's Gravestone"), "WolfsGravestone")
        self.assertEqual(to_good_pascal_case('"The Catch"'), "TheCatch")
        self.assertEqual(to_good_pascal_case("Primordial Jade Winged-Spear"), "PrimordialJadeWingedSpear")
        self.assertEqual(to_good_pascal_case("Emblem of Severed Fate"), "EmblemOfSeveredFate")
        self.assertEqual(to_good_pascal_case("Key of Khaj-Nisut"), "KeyOfKhajNisut")

    def test_parse_stat_value(self) -> None:
        self.assertEqual(parse_stat_value("4,780"), 4780)
        self.assertEqual(parse_stat_value("46.6%"), 46.6)
        self.assertEqual(parse_stat_value("21.0%"), 21.0)
        self.assertEqual(parse_stat_value("23"), 23)

    def test_alternate_sprint_talent_extraction(self) -> None:
        # Simulate Kamisato Ayaka with 4 active skills (Normal, Skill, Alternate Sprint, Burst)
        payload = _make_sample_payload()
        parsed = GenshinDetailCharacters(**payload)
        base_skills = list(parsed.characters[0].skills)
        sprint = base_skills[0].model_copy(update={"id": 99999, "name": "Kamisato Art: Senho", "level": 1})
        ayaka_skills = [base_skills[0], base_skills[1], sprint, base_skills[2]]

        talents = extract_talents(ayaka_skills)
        self.assertEqual(talents, {"auto": 10, "skill": 10, "burst": 9})

    def test_ascension_inference(self) -> None:
        self.assertEqual(infer_character_ascension(90, {"auto": 1, "skill": 1, "burst": 1}, []), 6)
        # Level 80 with a level 9 talent must be ascended (ascension 6)
        self.assertEqual(infer_character_ascension(80, {"auto": 1, "skill": 6, "burst": 9}, []), 6)
        self.assertEqual(infer_character_ascension(80, {"auto": 6, "skill": 6, "burst": 6}, []), 5)
        self.assertEqual(infer_character_ascension(20, {"auto": 1, "skill": 1, "burst": 1}, []), 0)

    def test_end_to_end_good_conversion(self) -> None:
        parsed = GenshinDetailCharacters(**_make_sample_payload())
        good = convert_to_good(parsed.characters)

        self.assertEqual(good["format"], "GOOD")
        self.assertEqual(good["version"], 2)
        self.assertEqual(len(good["characters"]), 2)
        self.assertEqual(len(good["weapons"]), 2)
        self.assertEqual(len(good["artifacts"]), 2)

        hutao = good["characters"][0]
        self.assertEqual(
            hutao,
            {
                "key": "HuTao",
                "level": 90,
                "constellation": 1,
                "ascension": 6,
                "talent": {"auto": 10, "skill": 10, "burst": 9},
            },
        )

        # Traveler uses TravelerDendro in characters[] and Traveler as weapon location
        traveler = good["characters"][1]
        self.assertEqual(traveler["key"], "TravelerDendro")
        self.assertEqual(traveler["ascension"], 6)
        self.assertEqual(good["weapons"][1]["location"], "Traveler")
        self.assertEqual(good["weapons"][1]["key"], "FavoniusSword")
        self.assertEqual(good["weapons"][1]["refinement"], 5)

        # Artifact mapping check
        flower = good["artifacts"][0]
        self.assertEqual(flower["setKey"], "CrimsonWitchOfFlames")
        self.assertEqual(flower["slotKey"], "flower")
        self.assertEqual(flower["mainStatKey"], "hp")
        self.assertEqual(flower["location"], "HuTao")
        self.assertEqual(
            flower["substats"],
            [
                {"key": "critRate_", "value": 10.5},
                {"key": "critDMG_", "value": 21.0},
                {"key": "hp_", "value": 9.9},
                {"key": "eleMas", "value": 23},
            ],
        )

        goblet = good["artifacts"][1]
        self.assertEqual(goblet["slotKey"], "goblet")
        self.assertEqual(goblet["mainStatKey"], "pyro_dmg_")

    def test_detailed_summary_export(self) -> None:
        parsed = GenshinDetailCharacters(**_make_sample_payload())
        detailed = convert_to_detailed_summary(parsed.characters, uid=600000001)

        self.assertEqual(detailed["uid"], 600000001)
        self.assertEqual(detailed["character_count"], 2)
        hutao = detailed["characters"][0]
        self.assertEqual(hutao["weapon"]["main_stat"]["final"], "608")
        self.assertEqual(hutao["weapon"]["sub_stat"]["final"], "66.2%")
        self.assertEqual(hutao["artifacts"][0]["substats"][0]["rolls"], 2)


if __name__ == "__main__":
    unittest.main()
