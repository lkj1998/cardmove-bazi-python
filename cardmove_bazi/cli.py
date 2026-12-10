"""Command-line interface for cardmove-bazi."""

from __future__ import annotations

import argparse
import json
import sys

from .iching import lookup_iching_hexagram
from .mcp_client import CardMoveMCPClient
from .solar_time import compute_apparent_solar_time, verify_bazi_test_vectors


def _emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cardmove-bazi",
        description="Deterministic True Solar Time BaZi, I Ching, Qi Men Dun Jia & Remote MCP CLI (https://nextmove.im)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_verify = sub.add_parser("verify", help="Run all 22 CERN Zenodo exact-second vectors offline")
    p_verify.add_argument("--iana", action="store_true", help="Resolve historical offsets via system IANA zoneinfo")
    p_verify.add_argument("--remote", action="store_true", help="Verify full 4-pillar parity live on https://nextmove.im/mcp")

    p_solar = sub.add_parser("solar-time", help="Compute offline Apparent Solar Time (True Solar Time)")
    p_solar.add_argument("--date", required=True, help="YYYY-MM-DD")
    p_solar.add_argument("--time", required=True, help="HH:mm or HH:mm:ss")
    p_solar.add_argument("--city", help="City preset (e.g. tokyo, seoul, hong kong, new york)")
    p_solar.add_argument("--tz", dest="time_zone", help="IANA time zone (e.g. Asia/Tokyo)")
    p_solar.add_argument("--lon", dest="longitude", type=float, help="Decimal longitude (-180..180)")
    p_solar.add_argument("--offset-minutes", type=int, help="Explicit historical UTC offset in minutes")

    p_iching = sub.add_parser("iching", help="Look up any of the 64 King Wen I Ching hexagrams offline")
    p_iching.add_argument("--number", type=int, help="King Wen number (1-64)")
    p_iching.add_argument("--lines", help="6 bottom-to-top binary digits (e.g. 111000)")
    p_iching.add_argument("--upper", help="Upper trigram name")
    p_iching.add_argument("--lower", help="Lower trigram name")
    p_iching.add_argument("--query", help="English, Chinese, or pinyin query")

    p_bazi = sub.add_parser("bazi", help="Compute full BaZi Four Pillars via https://nextmove.im/mcp")
    p_bazi.add_argument("--date", required=True, help="YYYY-MM-DD")
    p_bazi.add_argument("--time", help="Optional local 24-hour HH:mm")
    p_bazi.add_argument("--city", help="City preset (e.g. tokyo, seoul, new york)")
    p_bazi.add_argument("--tz", dest="time_zone", help="IANA time zone")
    p_bazi.add_argument("--lon", dest="longitude", type=float, help="Decimal longitude")

    p_qimen = sub.add_parser("qimen", help="Compute Hourly Qi Men Dun Jia via https://nextmove.im/mcp")
    p_qimen.add_argument("--date", required=True, help="YYYY-MM-DD")
    p_qimen.add_argument("--time", required=True, help="HH:mm")
    p_qimen.add_argument("--offset", default="+08:00", help="UTC offset (±HH:mm)")

    p_almanac = sub.add_parser("almanac", help="Look up Chinese Lunar Almanac via https://nextmove.im/mcp")
    p_almanac.add_argument("--date", help="Optional Gregorian YYYY-MM-DD")

    args = parser.parse_args(argv)

    if args.command == "verify":
        if args.remote:
            res = CardMoveMCPClient().verify_bazi_test_vectors()
            _emit(res)
            return 0 if res.get("allPassed") else 1
        res = verify_bazi_test_vectors(use_iana_zoneinfo=args.iana)
        _emit(res)
        return 0 if res["allPassed"] else 1

    if args.command == "solar-time":
        res = compute_apparent_solar_time(
            args.date,
            args.time,
            city=args.city,
            time_zone=args.time_zone,
            longitude=args.longitude,
            utc_offset_minutes=args.offset_minutes,
        )
        _emit(res)
        return 0

    if args.command == "iching":
        res = lookup_iching_hexagram(
            number=args.number,
            lines=args.lines,
            upper_trigram=args.upper,
            lower_trigram=args.lower,
            query=args.query,
        )
        _emit(res)
        return 0 if res.get("status") != "error" else 1

    client = CardMoveMCPClient()
    if args.command == "bazi":
        res = client.calculate_bazi_pillars(
            args.date,
            time=args.time,
            city=args.city,
            time_zone=args.time_zone,
            longitude=args.longitude,
        )
        _emit(res)
        return 0

    if args.command == "qimen":
        res = client.calculate_qimen_dunjia(args.date, args.time, offset=args.offset)
        _emit(res)
        return 0

    if args.command == "almanac":
        res = client.get_chinese_almanac(date=args.date)
        _emit(res)
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
