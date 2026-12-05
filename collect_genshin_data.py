#!/usr/bin/env python3
"""Collect Genshin Impact character & equipped gear data from HoYoLAB into GOOD v2 JSON.

Requires Python 3.10+.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Sequence

import genshin
from dotenv import load_dotenv
from genshin.models.genshin.chronicle.characters import GenshinDetailCharacter

from src.good_converter import convert_to_detailed_summary, convert_to_good


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export your Genshin Impact characters and equipped gear from HoYoLAB to GOOD v2 JSON."
    )
    parser.add_argument(
        "--uid",
        type=int,
        default=None,
        help="Your Genshin Impact UID. If omitted, uses HOYOLAB_UID or auto-detects from HoYoLAB.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("genshin_good.json"),
        help="Output path for the GOOD v2 JSON file (default: genshin_good.json).",
    )
    parser.add_argument(
        "--detailed-output",
        type=Path,
        default=None,
        help=(
            "Optional path to also save a detailed JSON including computed character stats "
            "(HP/ATK/DEF/Crit/EM/ER), weapon stats, and artifact substat roll counts."
        ),
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=20,
        help="Number of characters to fetch per HoYoLAB detail request (default: 20).",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Path to the .env file containing HoYoLAB credentials (default: .env).",
    )
    return parser.parse_args(argv)


def build_cookies_from_env() -> str | dict[str, str]:
    """Read HoYoLAB cookies from environment variables."""
    cookie_string = os.getenv("HOYOLAB_COOKIE_STRING", "").strip()
    if cookie_string:
        return cookie_string

    cookies: dict[str, str] = {}

    ltuid_v2 = os.getenv("HOYOLAB_LTUID_V2", "").strip()
    ltoken_v2 = os.getenv("HOYOLAB_LTOKEN_V2", "").strip()
    ltmid_v2 = os.getenv("HOYOLAB_LTMID_V2", "").strip()

    if ltuid_v2 and ltoken_v2:
        cookies["ltuid_v2"] = ltuid_v2
        cookies["ltoken_v2"] = ltoken_v2
        if ltmid_v2:
            cookies["ltmid_v2"] = ltmid_v2
        return cookies

    # Fallback to legacy v1 cookie names if supplied
    ltuid = os.getenv("HOYOLAB_LTUID", "").strip()
    ltoken = os.getenv("HOYOLAB_LTOKEN", "").strip()
    if ltuid and ltoken:
        cookies["ltuid"] = ltuid
        cookies["ltoken"] = ltoken
        return cookies

    raise RuntimeError(
        "Missing HoYoLAB credentials. Copy .env.example to .env and set either "
        "HOYOLAB_LTUID_V2 + HOYOLAB_LTOKEN_V2 or HOYOLAB_COOKIE_STRING."
    )


async def resolve_genshin_uid(client: genshin.Client, cli_uid: int | None) -> int:
    """Resolve Genshin UID from CLI argument, environment variable, or HoYoLAB account lookup."""
    if cli_uid is not None:
        return cli_uid

    env_uid = os.getenv("HOYOLAB_UID", "").strip()
    if env_uid:
        return int(env_uid)

    accounts = await client.get_game_accounts()
    genshin_accounts = [acc for acc in accounts if acc.game_biz.startswith("hk4e_")]
    if not genshin_accounts:
        raise RuntimeError(
            "No Genshin Impact account was found on this HoYoLAB profile. "
            "Pass --uid <YOUR_UID> explicitly or check that your cookies belong to the right account."
        )

    if len(genshin_accounts) > 1:
        # Pick the highest Adventure Rank account by default
        genshin_accounts.sort(key=lambda acc: acc.level, reverse=True)
        print(
            f"Found {len(genshin_accounts)} Genshin accounts; auto-selected "
            f"{genshin_accounts[0].nickname} (UID {genshin_accounts[0].uid}, AR {genshin_accounts[0].level}). "
            "Use --uid to pick a different one."
        )

    return int(genshin_accounts[0].uid)


async def fetch_all_detailed_characters(
    client: genshin.Client,
    uid: int,
    *,
    batch_size: int = 20,
) -> list[GenshinDetailCharacter]:
    """Fetch full details for all owned Genshin characters in polite batches."""
    basic_characters = await client.get_genshin_characters(uid, lang="en-us")
    char_ids = [char.id for char in basic_characters]
    if not char_ids:
        return []

    print(f"Found {len(char_ids)} characters for UID {uid}. Fetching detailed builds...")

    detailed: list[GenshinDetailCharacter] = []
    safe_batch_size = max(1, batch_size)

    for start in range(0, len(char_ids), safe_batch_size):
        batch = char_ids[start : start + safe_batch_size]
        result = await client.get_genshin_detailed_characters(
            uid,
            characters=batch,
            lang="en-us",
        )
        detailed.extend(result.characters)

        fetched = min(start + safe_batch_size, len(char_ids))
        print(f"  Fetched {fetched}/{len(char_ids)} characters...")

        if fetched < len(char_ids):
            await asyncio.sleep(0.3)

    return detailed


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


async def run(args: argparse.Namespace) -> int:
    if args.env_file.exists():
        load_dotenv(dotenv_path=args.env_file)

    try:
        cookies = build_cookies_from_env()
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    client = genshin.Client(cookies, lang="en-us")

    try:
        uid = await resolve_genshin_uid(client, args.uid)
        characters = await fetch_all_detailed_characters(
            client,
            uid,
            batch_size=args.batch_size,
        )
    except genshin.InvalidCookies:
        print(
            "Error: HoYoLAB rejected your cookies (expired or invalid). "
            "Log in to https://www.hoyolab.com again and update your .env cookies.",
            file=sys.stderr,
        )
        return 1
    except genshin.DataNotPublic:
        print(
            "Error: Your Genshin Battle Chronicle data is set to private on HoYoLAB. "
            "Open HoYoLAB -> Battle Chronicle -> Settings and enable your Genshin Impact record.",
            file=sys.stderr,
        )
        return 1
    except genshin.AccountNotFound:
        print(
            "Error: Genshin Impact UID not found. Double-check your UID and HoYoLAB account.",
            file=sys.stderr,
        )
        return 1
    except genshin.GenshinException as exc:
        print(f"HoYoLAB API error: {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    good_data = convert_to_good(characters)
    write_json(args.output, good_data)

    print(
        f"\nExported GOOD v2 JSON to {args.output.resolve()}\n"
        f"  Characters: {len(good_data['characters'])}\n"
        f"  Weapons:    {len(good_data['weapons'])}\n"
        f"  Artifacts:  {len(good_data['artifacts'])}"
    )

    if args.detailed_output is not None:
        detailed_data = convert_to_detailed_summary(characters, uid=uid)
        write_json(args.detailed_output, detailed_data)
        print(f"Exported detailed stats JSON to {args.detailed_output.resolve()}")

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
