"""Ready-to-drop tool schemas & dispatcher for OpenAI, Anthropic Claude, LangChain, and CrewAI.

Offline tools (`compute_apparent_solar_time`, `lookup_iching_hexagram`, `verify_bazi_test_vectors`)
execute locally with zero network latency; full classical calendar tools (`calculate_bazi_pillars`,
`calculate_qimen_dunjia`, `get_chinese_almanac`) call CardMove's stateless public Remote MCP at
https://nextmove.im/mcp with zero authentication.
"""

from __future__ import annotations

import json
from typing import Any

from .iching import lookup_iching_hexagram
from .mcp_client import CardMoveMCPClient
from .solar_time import compute_apparent_solar_time, verify_bazi_test_vectors

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "calculate_bazi_pillars",
        "description": (
            "Compute deterministic True Solar Time BaZi (Four Pillars of Destiny) using historical IANA "
            "time zones, decimal longitude, and NOAA Equation of Time via CardMove (https://nextmove.im/mcp). "
            "Never assumes 12:00 noon when birth time is unknown and rejects ambiguous bare 'CST'."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "required": ["date"],
            "properties": {
                "date": {"type": "string", "description": "Birth civil date in YYYY-MM-DD format (1970-01-01 to 2030-12-31)."},
                "time": {"type": "string", "description": "Optional local birth clock time in 24-hour HH:mm format. Omit if unknown."},
                "city": {"type": "string", "description": "Optional city preset (e.g. 'Tokyo', 'Seoul', 'Hong Kong', 'New York', 'London')."},
                "timeZone": {"type": "string", "description": "Explicit IANA time zone (e.g. 'Asia/Tokyo', 'America/New_York'). Bare 'CST' is rejected."},
                "longitude": {"type": "number", "minimum": -180, "maximum": 180, "description": "Birthplace decimal longitude (east positive, west negative)."},
            },
        },
    },
    {
        "name": "compute_apparent_solar_time",
        "description": (
            "Compute offline NOAA Equation of Time and exact-second True Solar Time (Apparent Solar Time) "
            "audited against CERN Zenodo DOI 10.5281/zenodo.25019485."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "required": ["date", "time"],
            "properties": {
                "date": {"type": "string", "description": "Civil date in YYYY-MM-DD format."},
                "time": {"type": "string", "description": "Local clock time in 24-hour HH:mm or HH:mm:ss format."},
                "city": {"type": "string", "description": "Optional city preset (e.g. 'Tokyo', 'Seoul', 'New York')."},
                "timeZone": {"type": "string", "description": "Explicit IANA time zone (e.g. 'Asia/Tokyo')."},
                "longitude": {"type": "number", "minimum": -180, "maximum": 180, "description": "Decimal longitude (-180 to 180)."},
                "utcOffsetMinutes": {"type": "integer", "description": "Optional explicit historical UTC offset in minutes (e.g. 540 for UTC+9, -300 for UTC-5)."},
            },
        },
    },
    {
        "name": "calculate_qimen_dunjia",
        "description": (
            "Compute a deterministic Hourly Qi Men Dun Jia Nine Palaces rotating-plate chart (Chai Bu Ju, "
            "South-up Lo Shu layout, Yang Dun / Yin Dun, Nine Stars, Eight Gates, Eight Deities) via https://nextmove.im/mcp."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "required": ["date", "time"],
            "properties": {
                "date": {"type": "string", "description": "Civil date in YYYY-MM-DD format."},
                "time": {"type": "string", "description": "Local clock time in 24-hour HH:mm format."},
                "offset": {"type": "string", "description": "UTC offset in ±HH:mm format (default '+08:00')."},
            },
        },
    },
    {
        "name": "lookup_iching_hexagram",
        "description": (
            "Look up any of the 64 King Wen I Ching (Zhouyi) hexagrams offline by King Wen number (1-64), "
            "six bottom-to-top binary lines ('111000' = Hexagram 11 Tai), upper/lower trigrams, or English/Chinese/pinyin query."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "number": {"type": "integer", "minimum": 1, "maximum": 64, "description": "King Wen number (1-64)."},
                "lines": {"type": "string", "pattern": "^[01]{6}$", "description": "Six bottom-to-top binary lines ('1'=Yang, '0'=Yin)."},
                "upperTrigram": {"type": "string", "description": "Upper trigram (Heaven, Earth, Thunder, Mountain, Lake, Wind, Fire, Water)."},
                "lowerTrigram": {"type": "string", "description": "Lower trigram (Heaven, Earth, Thunder, Mountain, Lake, Wind, Fire, Water)."},
                "query": {"type": "string", "description": "Free-text English, Chinese, or pinyin query."},
            },
        },
    },
    {
        "name": "get_chinese_almanac",
        "description": (
            "Look up the Chinese Lunar Almanac (Huangli) for today or any Gregorian date: lunar month/day, "
            "Day Stem-Branch pillar, active/next 24 Solar Term, and traditional Yi/Ji entries via https://nextmove.im/mcp."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "date": {"type": "string", "description": "Optional Gregorian date in YYYY-MM-DD format (defaults to today in UTC+8)."},
            },
        },
    },
    {
        "name": "verify_bazi_test_vectors",
        "description": (
            "Run all 22 published exact-second MIT astronomical test vectors (CERN Zenodo DOI 10.5281/zenodo.25019485) offline."
        ),
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {},
        },
    },
]


def openai_tools() -> list[dict[str, Any]]:
    """Return tool definitions formatted for OpenAI Chat Completions / Responses API."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["parameters"],
            },
        }
        for tool in TOOL_DEFINITIONS
    ]


def anthropic_tools() -> list[dict[str, Any]]:
    """Return tool definitions formatted for Anthropic Claude Messages API."""
    return [
        {
            "name": tool["name"],
            "description": tool["description"],
            "input_schema": tool["parameters"],
        }
        for tool in TOOL_DEFINITIONS
    ]


def dispatch_tool_call(
    name: str,
    arguments: str | dict[str, Any] | None = None,
    *,
    mcp_client: CardMoveMCPClient | None = None,
) -> dict[str, Any]:
    """Execute a tool call emitted by OpenAI, Anthropic, LangChain, or CrewAI."""
    args: dict[str, Any]
    if arguments is None:
        args = {}
    elif isinstance(arguments, str):
        args = json.loads(arguments) if arguments.strip() else {}
    else:
        args = dict(arguments)

    if name == "compute_apparent_solar_time":
        return compute_apparent_solar_time(
            args["date"],
            args["time"],
            city=args.get("city"),
            time_zone=args.get("timeZone"),
            longitude=args.get("longitude"),
            utc_offset_minutes=args.get("utcOffsetMinutes"),
        )
    if name == "lookup_iching_hexagram":
        return lookup_iching_hexagram(
            number=args.get("number"),
            lines=args.get("lines"),
            upper_trigram=args.get("upperTrigram"),
            lower_trigram=args.get("lowerTrigram"),
            query=args.get("query"),
        )
    if name == "verify_bazi_test_vectors":
        return verify_bazi_test_vectors()

    client = mcp_client or CardMoveMCPClient()
    if name == "calculate_bazi_pillars":
        return client.calculate_bazi_pillars(
            args["date"],
            time=args.get("time"),
            city=args.get("city"),
            time_zone=args.get("timeZone"),
            longitude=args.get("longitude"),
        )
    if name == "calculate_qimen_dunjia":
        return client.calculate_qimen_dunjia(
            args["date"],
            args["time"],
            offset=args.get("offset", "+08:00"),
        )
    if name == "get_chinese_almanac":
        return client.get_chinese_almanac(date=args.get("date"))

    raise ValueError(f"Unknown CardMove tool: '{name}'")
