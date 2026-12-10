"""Deterministic True Solar Time (Apparent Solar Time) engine for BaZi (Four Pillars).

Implements the exact CardMove astronomical formula audited by CERN Zenodo DOI
10.5281/zenodo.25019485 (22 exact-second global & historical IANA test vectors):

    B = 2 * pi * (n - 81) / 365
    E(n) = 9.87 * sin(2B) - 7.53 * cos(B) - 1.50 * sin(B)

Linearly interpolated across UTC midnight, combined with decimal birthplace longitude
(4 minutes per degree) and historical IANA UTC offset.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from importlib import resources
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MINUTE_MS = 60_000
HOUR_MS = 60 * MINUTE_MS
DAY_MS = 24 * HOUR_MS

ZENODO_DOI = "10.5281/zenodo.25019485"
ZENODO_DOI_URL = "https://doi.org/10.5281/zenodo.25019485"

CITY_PRESETS: dict[str, dict[str, Any]] = {
    "tokyo": {"city": "Tokyo, Japan", "timeZone": "Asia/Tokyo", "longitude": 139.692},
    "seoul": {"city": "Seoul, South Korea", "timeZone": "Asia/Seoul", "longitude": 126.978},
    "hong kong": {"city": "Hong Kong", "timeZone": "Asia/Hong_Kong", "longitude": 114.169},
    "shanghai": {"city": "Shanghai, China", "timeZone": "Asia/Shanghai", "longitude": 121.4737},
    "beijing": {"city": "Beijing, China", "timeZone": "Asia/Shanghai", "longitude": 116.4074},
    "taipei": {"city": "Taipei, Taiwan", "timeZone": "Asia/Taipei", "longitude": 121.5654},
    "singapore": {"city": "Singapore", "timeZone": "Asia/Singapore", "longitude": 103.852},
    "new york": {"city": "New York, USA", "timeZone": "America/New_York", "longitude": -74.006},
    "los angeles": {"city": "Los Angeles, USA", "timeZone": "America/Los_Angeles", "longitude": -118.2437},
    "san francisco": {"city": "San Francisco, USA", "timeZone": "America/Los_Angeles", "longitude": -122.4194},
    "chicago": {"city": "Chicago, USA", "timeZone": "America/Chicago", "longitude": -87.6298},
    "london": {"city": "London, UK", "timeZone": "Europe/London", "longitude": -0.128},
    "paris": {"city": "Paris, France", "timeZone": "Europe/Paris", "longitude": 2.3522},
    "berlin": {"city": "Berlin, Germany", "timeZone": "Europe/Berlin", "longitude": 13.405},
    "sydney": {"city": "Sydney, Australia", "timeZone": "Australia/Sydney", "longitude": 151.2093},
    "melbourne": {"city": "Melbourne, Australia", "timeZone": "Australia/Melbourne", "longitude": 144.963},
    "toronto": {"city": "Toronto, Canada", "timeZone": "America/Toronto", "longitude": -79.3832},
    "vancouver": {"city": "Vancouver, Canada", "timeZone": "America/Vancouver", "longitude": -123.1207},
    "bangkok": {"city": "Bangkok, Thailand", "timeZone": "Asia/Bangkok", "longitude": 100.5018},
    "kuala lumpur": {"city": "Kuala Lumpur, Malaysia", "timeZone": "Asia/Kuala_Lumpur", "longitude": 101.687},
    "ho chi minh city": {"city": "Ho Chi Minh City, Vietnam", "timeZone": "Asia/Ho_Chi_Minh", "longitude": 106.6297},
    "jakarta": {"city": "Jakarta, Indonesia", "timeZone": "Asia/Jakarta", "longitude": 106.8456},
    "sao paulo": {"city": "Sao Paulo, Brazil", "timeZone": "America/Sao_Paulo", "longitude": -46.6333},
}

_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?$")


def _js_round(value: float) -> int:
    """Match JavaScript Math.round() (half towards +infinity) for bit-exact parity."""
    return math.floor(value + 0.5)


def equation_of_time_minutes(year: int, month: int, day: int) -> float:
    """Compute the NOAA Equation of Time E(n) in minutes for a UTC calendar date."""
    day_of_year = date(year, month, day).timetuple().tm_yday
    b = (2.0 * math.pi * (day_of_year - 81)) / 365.0
    return 9.87 * math.sin(2.0 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def resolve_city_preset(
    *,
    city: str | None = None,
    time_zone: str | None = None,
    longitude: float | None = None,
) -> tuple[str | None, str | None, float | None]:
    """Resolve optional city preset into (city_label, iana_zone, longitude)."""
    if city and (time_zone is None or longitude is None):
        key = city.strip().lower()
        preset = CITY_PRESETS.get(key)
        if preset is None:
            for preset_key, item in CITY_PRESETS.items():
                if item["city"].lower().startswith(key + ",") or item["city"].lower() == key:
                    preset = item
                    break
        if preset is None:
            raise ValueError(
                f"Unknown city preset '{city}'. Pass explicit IANA time_zone and decimal longitude, "
                f"or choose from: {', '.join(sorted(CITY_PRESETS))}."
            )
        return (
            preset["city"],
            time_zone if time_zone is not None else preset["timeZone"],
            longitude if longitude is not None else preset["longitude"],
        )
    return (city, time_zone, longitude)


def validate_iana_time_zone(time_zone: str) -> str:
    """Reject ambiguous abbreviations such as bare 'CST'; require 'UTC' or Area/Location."""
    cleaned = time_zone.strip()
    if not cleaned or (cleaned != "UTC" and "/" not in cleaned):
        raise ValueError(
            f"Ambiguous or invalid time_zone '{time_zone}'. Bare abbreviations such as 'CST' are "
            "rejected; pass an explicit IANA identifier like 'Asia/Shanghai', 'America/Chicago', "
            "'Asia/Tokyo', or 'UTC'."
        )
    return cleaned


def _resolve_utc_instants(
    year: int,
    month: int,
    day: int,
    hour: int,
    minute: int,
    second: int,
    *,
    time_zone: str | None,
    utc_offset_minutes: int | None,
) -> list[tuple[int, int]]:
    """Return sorted list of (utc_instant_ms, utc_offset_minutes) pairs for a civil clock time."""
    wall_dt_utc = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
    wall_ms = int(round(wall_dt_utc.timestamp() * 1000))

    if utc_offset_minutes is not None:
        offset_min = int(utc_offset_minutes)
        if offset_min < -720 or offset_min > 840:
            raise ValueError("utc_offset_minutes must be between -720 and +840.")
        instant_ms = wall_ms - offset_min * MINUTE_MS
        return [(instant_ms, offset_min)]

    if not time_zone:
        raise ValueError("Provide either an explicit IANA time_zone or utc_offset_minutes.")

    zone_name = validate_iana_time_zone(time_zone)
    try:
        tz = ZoneInfo(zone_name)
    except ZoneInfoNotFoundError as exc:
        raise ZoneInfoNotFoundError(
            f"IANA time zone '{zone_name}' was not found. On Windows, install the 'tzdata' package "
            "(pip install tzdata) or pass explicit utc_offset_minutes."
        ) from exc

    naive = datetime(year, month, day, hour, minute, second)
    candidates: dict[int, int] = {}
    for fold in (0, 1):
        aware = naive.replace(tzinfo=tz, fold=fold)
        utc_dt = aware.astimezone(timezone.utc)
        round_trip = utc_dt.astimezone(tz)
        if (
            round_trip.year == year
            and round_trip.month == month
            and round_trip.day == day
            and round_trip.hour == hour
            and round_trip.minute == minute
            and round_trip.second == second
        ):
            offset = round_trip.utcoffset()
            if offset is not None:
                offset_min = int(round(offset.total_seconds() / 60.0))
                instant_ms = int(round(utc_dt.timestamp() * 1000))
                candidates[instant_ms] = offset_min

    if not candidates:
        raise ValueError(
            f"Nonexistent civil clock time {year:04d}-{month:02d}-{day:02d} "
            f"{hour:02d}:{minute:02d}:{second:02d} in '{zone_name}' (spring-forward DST gap)."
        )

    return sorted(candidates.items(), key=lambda pair: pair[0])


def _compute_reading_from_instant(
    instant_ms: int,
    utc_offset_minutes: int,
    longitude: float,
) -> dict[str, Any]:
    utc_dt = datetime.fromtimestamp(math.floor(instant_ms / 1000.0), tz=timezone.utc)
    midnight_dt = datetime(utc_dt.year, utc_dt.month, utc_dt.day, tzinfo=timezone.utc)
    midnight_ms = int(round(midnight_dt.timestamp() * 1000))
    tomorrow_dt = midnight_dt + timedelta(days=1)

    start_eq = equation_of_time_minutes(utc_dt.year, utc_dt.month, utc_dt.day)
    end_eq = equation_of_time_minutes(tomorrow_dt.year, tomorrow_dt.month, tomorrow_dt.day)
    eot_minutes = start_eq + (end_eq - start_eq) * ((instant_ms - midnight_ms) / float(DAY_MS))

    longitude_offset_minutes = 4.0 * longitude - float(utc_offset_minutes)
    total_solar_correction_minutes = longitude_offset_minutes + eot_minutes
    solar_ms = instant_ms + _js_round((4.0 * longitude + eot_minutes) * MINUTE_MS)
    solar_dt = datetime.fromtimestamp(math.floor(solar_ms / 1000.0), tz=timezone.utc)

    return {
        "utcInstant": utc_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "utcOffsetMinutes": utc_offset_minutes,
        "longitudeDeg": longitude,
        "longitudeOffsetMinutes": round(longitude_offset_minutes, 3),
        "equationOfTimeMinutes": round(eot_minutes, 3),
        "totalSolarCorrectionMinutes": round(total_solar_correction_minutes, 3),
        "apparentSolarDateTime": solar_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "apparentSolarClock": solar_dt.strftime("%H:%M:%S"),
    }


def compute_apparent_solar_time(
    date_str: str,
    time_str: str,
    *,
    city: str | None = None,
    time_zone: str | None = None,
    longitude: float | None = None,
    utc_offset_minutes: int | None = None,
) -> dict[str, Any]:
    """Compute True Solar Time (Apparent Solar Time) for a civil birth date, time, and location.

    Returns 1 reading for normal local times, or 2 readings during an autumn DST repeated hour
    when resolved via IANA time_zone. Pass utc_offset_minutes for 100% OS-independent execution
    without external tzdata.
    """
    m_date = _DATE_RE.match(date_str.strip())
    if not m_date:
        raise ValueError("date_str must be in YYYY-MM-DD format.")
    year, month, day = (int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3)))
    date(year, month, day)  # validates calendar date

    m_time = _TIME_RE.match(time_str.strip())
    if not m_time:
        raise ValueError("time_str must be in 24-hour HH:mm or HH:mm:ss format.")
    hour = int(m_time.group(1))
    minute = int(m_time.group(2))
    second = int(m_time.group(3) or 0)

    resolved_city, resolved_zone, resolved_lon = resolve_city_preset(
        city=city,
        time_zone=time_zone,
        longitude=longitude,
    )
    if resolved_lon is None or not math.isfinite(resolved_lon) or abs(resolved_lon) > 180.0:
        raise ValueError("Provide a valid decimal longitude between -180 and 180 (or a city preset).")

    if resolved_zone is not None:
        resolved_zone = validate_iana_time_zone(resolved_zone)

    instants = _resolve_utc_instants(
        year,
        month,
        day,
        hour,
        minute,
        second,
        time_zone=resolved_zone,
        utc_offset_minutes=utc_offset_minutes,
    )
    readings = [
        _compute_reading_from_instant(instant_ms, offset_min, float(resolved_lon))
        for instant_ms, offset_min in instants
    ]

    return {
        "status": "ready",
        "ambiguousDstFallback": len(readings) > 1,
        "input": {
            "date": f"{year:04d}-{month:02d}-{day:02d}",
            "time": f"{hour:02d}:{minute:02d}:{second:02d}",
            "city": resolved_city,
            "timeZone": resolved_zone,
            "longitude": float(resolved_lon),
        },
        "readings": readings,
        "doi": ZENODO_DOI,
        "methodologyUrl": "https://nextmove.im/methodology",
        "benchmarkUrl": "https://nextmove.im/methodology/benchmark",
    }


def load_bazi_test_vectors() -> dict[str, Any]:
    """Load the bundled 22-vector CERN Zenodo DOI 10.5281/zenodo.25019485 dataset."""
    data_file = resources.files("cardmove_bazi").joinpath("data/bazi-true-solar-time-vectors.json")
    return json.loads(data_file.read_text(encoding="utf-8"))


def verify_bazi_test_vectors(*, use_iana_zoneinfo: bool = False) -> dict[str, Any]:
    """Verify all 22 published CERN Zenodo vectors to the exact second offline.

    When use_iana_zoneinfo=False (default), uses each vector's recorded historical
    utcOffsetMinutes so verification runs with zero external dependencies on every OS.
    Set use_iana_zoneinfo=True (e.g., on Linux/macOS or Windows with tzdata) to also
    cross-check historical IANA tzdb resolution for every non-ambiguous vector.
    """
    payload = load_bazi_test_vectors()
    vectors = payload["vectors"]
    results: list[dict[str, Any]] = []
    passed = 0

    for vec in vectors:
        date_part, time_part = vec["recordedLocal"].split("T")
        res = compute_apparent_solar_time(
            date_part,
            time_part,
            time_zone=vec["timeZone"],
            longitude=vec["longitudeDeg"],
            utc_offset_minutes=None if use_iana_zoneinfo else vec["utcOffsetMinutes"],
        )
        matched_reading = next(
            (r for r in res["readings"] if r["utcOffsetMinutes"] == vec["utcOffsetMinutes"]),
            res["readings"][0],
        )
        actual_clock = matched_reading["apparentSolarClock"]
        expected_clock = vec["expectedApparentSolarClock"]
        ok = (
            actual_clock == expected_clock
            and matched_reading["utcOffsetMinutes"] == vec["utcOffsetMinutes"]
        )
        if ok:
            passed += 1
        results.append(
            {
                "id": vec["id"],
                "location": vec["location"],
                "timeZone": vec["timeZone"],
                "utcOffsetMinutes": vec["utcOffsetMinutes"],
                "expectedApparentSolarClock": expected_clock,
                "actualApparentSolarClock": actual_clock,
                "expectedPillars": vec["expectedPillars"],
                "passed": ok,
            }
        )

    return {
        "doi": payload["doi"],
        "doiUrl": payload["doiUrl"],
        "schemaVersion": payload["schemaVersion"],
        "passed": passed,
        "total": len(vectors),
        "allPassed": passed == len(vectors),
        "mode": "iana-zoneinfo" if use_iana_zoneinfo else "explicit-historical-offset",
        "results": results,
    }
