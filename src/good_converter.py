"""Convert HoYoLAB Genshin Impact detailed character data into GOOD v2 JSON."""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Mapping, Sequence

from genshin.models.genshin.chronicle.characters import (
    ArtifactProperty,
    CharacterSkill,
    GenshinDetailCharacter,
    PropertyValue,
)

GOOD_FORMAT = "GOOD"
GOOD_VERSION = 2
GOOD_SOURCE = "genshin-data-collector"

# Traveler character IDs (Aether = 10000005, Lumine = 10000007)
TRAVELER_IDS: frozenset[int] = frozenset({10000005, 10000007})

# Character ID overrides for characters whose display name may differ (e.g. renamed Wanderer)
CHARACTER_ID_KEY_OVERRIDES: Mapping[int, str] = {
    10000075: "Wanderer",
}

# HoYoLAB artifact pos (1..5) -> GOOD SlotKey
ARTIFACT_SLOT_MAP: Mapping[int, str] = {
    1: "flower",
    2: "plume",
    3: "sands",
    4: "goblet",
    5: "circlet",
}

# HoYoLAB FightProp property_type ID -> GOOD StatKey
PROPERTY_TYPE_TO_GOOD_STAT: Mapping[int, str] = {
    2: "hp",
    3: "hp_",
    5: "atk",
    6: "atk_",
    8: "def",
    9: "def_",
    20: "critRate_",
    22: "critDMG_",
    23: "enerRech_",
    26: "heal_",
    28: "eleMas",
    30: "physical_dmg_",
    40: "pyro_dmg_",
    41: "electro_dmg_",
    42: "hydro_dmg_",
    43: "dendro_dmg_",
    44: "anemo_dmg_",
    45: "geo_dmg_",
    46: "cryo_dmg_",
    # Character-level total stat IDs (used in detailed stats export if needed)
    2000: "hp",
    2001: "atk",
    2002: "def",
}

# Fallback English property name -> GOOD StatKey (for flat vs percentage disambiguation)
ENGLISH_STAT_NAME_MAP: Mapping[tuple[str, bool], str] = {
    ("hp", False): "hp",
    ("hp", True): "hp_",
    ("max hp", False): "hp",
    ("max hp", True): "hp_",
    ("atk", False): "atk",
    ("atk", True): "atk_",
    ("def", False): "def",
    ("def", True): "def_",
    ("elemental mastery", False): "eleMas",
    ("energy recharge", True): "enerRech_",
    ("energy recharge", False): "enerRech_",
    ("healing bonus", True): "heal_",
    ("crit rate", True): "critRate_",
    ("crit dmg", True): "critDMG_",
    ("physical dmg bonus", True): "physical_dmg_",
    ("pyro dmg bonus", True): "pyro_dmg_",
    ("hydro dmg bonus", True): "hydro_dmg_",
    ("electro dmg bonus", True): "electro_dmg_",
    ("anemo dmg bonus", True): "anemo_dmg_",
    ("cryo dmg bonus", True): "cryo_dmg_",
    ("geo dmg bonus", True): "geo_dmg_",
    ("dendro dmg bonus", True): "dendro_dmg_",
}

_QUOTE_CHARS_RE = re.compile(r"['’`\"“”«»]")
_NON_ALNUM_RE = re.compile(r"[^A-Za-z0-9]+")


def to_good_pascal_case(name: str) -> str:
    """Convert an English Genshin name into GOOD PascalCase key format.

    Examples:
        "Hu Tao" -> "HuTao"
        "Wolf's Gravestone" -> "WolfsGravestone"
        '"The Catch"' -> "TheCatch"
        "Primordial Jade Winged-Spear" -> "PrimordialJadeWingedSpear"
        "Emblem of Severed Fate" -> "EmblemOfSeveredFate"
    """
    normalized = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    without_quotes = _QUOTE_CHARS_RE.sub("", normalized)
    parts = [part for part in _NON_ALNUM_RE.split(without_quotes) if part]
    return "".join(part[0].upper() + part[1:] for part in parts)


def get_character_good_keys(char: GenshinDetailCharacter) -> tuple[str, str]:
    """Return (character_key, location_key) in GOOD format.

    In GOOD v2, Traveler entries in `characters` use element-specific keys such as
    `TravelerAnemo`, while `location` on equipped weapons/artifacts uses `Traveler`.
    """
    if char.id in TRAVELER_IDS or char.name.strip().lower() == "traveler":
        element = to_good_pascal_case(char.element) if char.element else "Anemo"
        return f"Traveler{element}", "Traveler"

    if char.id in CHARACTER_ID_KEY_OVERRIDES:
        key = CHARACTER_ID_KEY_OVERRIDES[char.id]
        return key, key

    key = to_good_pascal_case(char.name)
    return key, key


def parse_stat_value(raw_value: str) -> int | float:
    """Parse a HoYoLAB stat string (e.g. '46.6%', '4,780', '19') into a number."""
    cleaned = raw_value.strip().replace(",", "").replace("%", "")
    if not cleaned:
        return 0
    num = float(cleaned)
    return int(num) if num.is_integer() and "." not in cleaned else num


def map_artifact_stat_key(prop: ArtifactProperty) -> str:
    """Map a HoYoLAB ArtifactProperty to a GOOD StatKey."""
    if prop.info.type in PROPERTY_TYPE_TO_GOOD_STAT:
        return PROPERTY_TYPE_TO_GOOD_STAT[prop.info.type]

    is_percent = "%" in prop.value
    normalized_name = " ".join(prop.info.name.strip().lower().split())
    if (normalized_name, is_percent) in ENGLISH_STAT_NAME_MAP:
        return ENGLISH_STAT_NAME_MAP[(normalized_name, is_percent)]

    raise ValueError(
        f"Unsupported artifact stat: type={prop.info.type}, name={prop.info.name!r}, value={prop.value!r}"
    )


def extract_talents(skills: Sequence[CharacterSkill]) -> dict[str, int]:
    """Extract base Normal Attack, Elemental Skill, and Elemental Burst levels.

    Active combat talents in HoYoLAB have `skill_type == 1`. Characters with an
    alternate sprint (e.g. Ayaka, Mona) have 4 active skills where index 2 is the
    level-1 sprint and index 3 is the Elemental Burst.
    """
    active_skills = [skill for skill in skills if skill.skill_type == 1]

    if len(active_skills) >= 4:
        # [Normal Attack, Elemental Skill, Alternate Sprint, Elemental Burst]
        auto_lvl = active_skills[0].level
        skill_lvl = active_skills[1].level
        burst_lvl = active_skills[-1].level
    elif len(active_skills) == 3:
        auto_lvl = active_skills[0].level
        skill_lvl = active_skills[1].level
        burst_lvl = active_skills[2].level
    else:
        levels = [skill.level for skill in active_skills]
        auto_lvl = levels[0] if len(levels) > 0 else 1
        skill_lvl = levels[1] if len(levels) > 1 else 1
        burst_lvl = levels[2] if len(levels) > 2 else 1

    # GOOD stores base talent levels in [1, 10]
    return {
        "auto": max(1, min(10, int(auto_lvl))),
        "skill": max(1, min(10, int(skill_lvl))),
        "burst": max(1, min(10, int(burst_lvl))),
    }


def infer_character_ascension(
    level: int,
    talents: Mapping[str, int],
    skills: Sequence[CharacterSkill],
) -> int:
    """Infer character ascension phase (0..6) from level, talents, and passives.

    HoYoLAB's character/detail response does not expose character `promote_level`
    directly, so we infer the exact minimum ascension from level and refine
    boundary levels (20, 40, 50, 60, 70, 80) using unlocked passives and talent levels.
    """
    if level > 80:
        ascension = 6
    elif level > 70:
        ascension = 5
    elif level > 60:
        ascension = 4
    elif level > 50:
        ascension = 3
    elif level > 40:
        ascension = 2
    elif level > 20:
        ascension = 1
    else:
        ascension = 0

    # Talent caps by ascension: A2->2, A3->4, A4->6, A5->8, A6->10
    max_talent = max(talents.values(), default=1)
    if max_talent >= 9:
        ascension = max(ascension, 6)
    elif max_talent >= 7:
        ascension = max(ascension, 5)
    elif max_talent >= 5:
        ascension = max(ascension, 4)
    elif max_talent >= 3:
        ascension = max(ascension, 3)
    elif max_talent >= 2:
        ascension = max(ascension, 2)

    # Passive skills (skill_type == 2): A1 unlocks at ascension 1, A4 unlocks at ascension 4.
    # Most characters have 3 passives: [A1, A4, Utility] (some have 4 with an extra passive).
    passives = [skill for skill in skills if skill.skill_type == 2]
    if level == 20 and len(passives) >= 1 and passives[0].is_unlocked:
        ascension = max(ascension, 1)
    if level == 60 and len(passives) >= 2 and passives[1].is_unlocked:
        ascension = max(ascension, 4)

    return min(6, max(0, ascension))


def convert_to_good(
    characters: Sequence[GenshinDetailCharacter],
    *,
    source: str = GOOD_SOURCE,
) -> dict[str, Any]:
    """Convert HoYoLAB detailed characters into a GOOD v2 dictionary."""
    good_characters: list[dict[str, Any]] = []
    good_weapons: list[dict[str, Any]] = []
    good_artifacts: list[dict[str, Any]] = []

    for char in characters:
        char_key, location_key = get_character_good_keys(char)
        talents = extract_talents(char.skills)
        ascension = infer_character_ascension(char.level, talents, char.skills)

        good_characters.append(
            {
                "key": char_key,
                "level": int(char.level),
                "constellation": int(char.constellation),
                "ascension": ascension,
                "talent": talents,
            }
        )

        # Equipped weapon
        weapon = char.weapon
        good_weapons.append(
            {
                "key": to_good_pascal_case(weapon.name),
                "level": int(weapon.level),
                "ascension": int(weapon.ascension),
                "refinement": int(weapon.refinement),
                "location": location_key,
                "lock": False,
            }
        )

        # Equipped artifacts
        for artifact in char.artifacts:
            slot_key = ARTIFACT_SLOT_MAP.get(artifact.pos)
            if slot_key is None:
                continue

            substats = [
                {
                    "key": map_artifact_stat_key(sub),
                    "value": parse_stat_value(sub.value),
                }
                for sub in artifact.sub_stats
            ]

            good_artifacts.append(
                {
                    "setKey": to_good_pascal_case(artifact.set.name),
                    "slotKey": slot_key,
                    "level": int(artifact.level),
                    "rarity": int(artifact.rarity),
                    "mainStatKey": map_artifact_stat_key(artifact.main_stat),
                    "location": location_key,
                    "lock": False,
                    "substats": substats,
                }
            )

    return {
        "format": GOOD_FORMAT,
        "version": GOOD_VERSION,
        "source": source,
        "characters": good_characters,
        "weapons": good_weapons,
        "artifacts": good_artifacts,
    }


def _format_property_value(prop: PropertyValue) -> dict[str, Any]:
    return {
        "name": prop.info.name,
        "property_type": prop.info.type,
        "base": prop.base,
        "add": prop.add,
        "final": prop.final,
    }


def convert_to_detailed_summary(
    characters: Sequence[GenshinDetailCharacter],
    *,
    uid: int | None = None,
) -> dict[str, Any]:
    """Export full HoYoLAB stats (including computed character/weapon stats & roll counts)."""
    detailed_chars: list[dict[str, Any]] = []

    for char in characters:
        char_key, _ = get_character_good_keys(char)
        talents = extract_talents(char.skills)
        ascension = infer_character_ascension(char.level, talents, char.skills)

        all_stats: list[dict[str, Any]] = []
        seen_types: set[int] = set()
        for prop in (
            *char.base_properties,
            *char.extra_properties,
            *char.element_properties,
            *char.selected_properties,
        ):
            if prop.info.type not in seen_types:
                seen_types.add(prop.info.type)
                all_stats.append(_format_property_value(prop))

        weapon = char.weapon
        weapon_data: dict[str, Any] = {
            "key": to_good_pascal_case(weapon.name),
            "name": weapon.name,
            "rarity": int(weapon.rarity),
            "level": int(weapon.level),
            "ascension": int(weapon.ascension),
            "refinement": int(weapon.refinement),
            "main_stat": _format_property_value(weapon.main_stat),
            "sub_stat": _format_property_value(weapon.sub_stat) if weapon.sub_stat else None,
        }

        artifacts_data = [
            {
                "set_key": to_good_pascal_case(artifact.set.name),
                "set_name": artifact.set.name,
                "name": artifact.name,
                "slot": ARTIFACT_SLOT_MAP.get(artifact.pos, artifact.pos_name),
                "rarity": int(artifact.rarity),
                "level": int(artifact.level),
                "main_stat": {
                    "key": map_artifact_stat_key(artifact.main_stat),
                    "name": artifact.main_stat.info.name,
                    "value": parse_stat_value(artifact.main_stat.value),
                    "raw_value": artifact.main_stat.value,
                },
                "substats": [
                    {
                        "key": map_artifact_stat_key(sub),
                        "name": sub.info.name,
                        "value": parse_stat_value(sub.value),
                        "raw_value": sub.value,
                        "rolls": int(sub.times),
                    }
                    for sub in artifact.sub_stats
                ],
            }
            for artifact in char.artifacts
        ]

        detailed_chars.append(
            {
                "id": int(char.id),
                "key": char_key,
                "name": char.name,
                "element": char.element,
                "rarity": int(char.rarity),
                "level": int(char.level),
                "ascension": ascension,
                "friendship": int(char.friendship),
                "constellation": int(char.constellation),
                "talents": talents,
                "stats": all_stats,
                "weapon": weapon_data,
                "artifacts": artifacts_data,
            }
        )

    return {
        "uid": uid,
        "character_count": len(detailed_chars),
        "characters": detailed_chars,
    }
