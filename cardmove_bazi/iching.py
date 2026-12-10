"""Offline lookup engine for all 64 King Wen I Ching (Zhouyi) hexagrams.

Data bundled directly from CardMove's open dataset at https://nextmove.im/datasets/iching-64-hexagrams.json.
"""

from __future__ import annotations

import json
import re
import unicodedata
from importlib import resources
from typing import Any

_HEXAGRAMS_CACHE: list[dict[str, Any]] | None = None

TRIGRAM_ALIASES: dict[str, str] = {
    "heaven": "Heaven", "qian": "Heaven", "乾": "Heaven", "天": "Heaven", "111": "Heaven",
    "earth": "Earth", "kun": "Earth", "坤": "Earth", "地": "Earth", "000": "Earth",
    "thunder": "Thunder", "zhen": "Thunder", "震": "Thunder", "雷": "Thunder", "100": "Thunder",
    "mountain": "Mountain", "gen": "Mountain", "艮": "Mountain", "山": "Mountain", "001": "Mountain",
    "lake": "Lake", "dui": "Lake", "兑": "Lake", "兌": "Lake", "泽": "Lake", "澤": "Lake", "110": "Lake",
    "wind": "Wind", "xun": "Wind", "巽": "Wind", "风": "Wind", "風": "Wind", "011": "Wind",
    "fire": "Fire", "li": "Fire", "离": "Fire", "離": "Fire", "火": "Fire", "101": "Fire",
    "water": "Water", "kan": "Water", "坎": "Water", "水": "Water", "010": "Water",
}


def load_hexagrams() -> list[dict[str, Any]]:
    """Load and cache all 64 King Wen I Ching hexagrams."""
    global _HEXAGRAMS_CACHE
    if _HEXAGRAMS_CACHE is None:
        data_file = resources.files("cardmove_bazi").joinpath("data/hexagrams.json")
        _HEXAGRAMS_CACHE = json.loads(data_file.read_text(encoding="utf-8"))
    return _HEXAGRAMS_CACHE


def _normalize_trigram(value: str | None) -> str | None:
    if not value:
        return None
    stripped = value.strip()
    return TRIGRAM_ALIASES.get(stripped.lower()) or TRIGRAM_ALIASES.get(stripped)


def _normalize_text(value: str | None) -> str:
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFD", value)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", stripped)


def _enrich_hexagram(hexagram: dict[str, Any], all_hexagrams: list[dict[str, Any]]) -> dict[str, Any]:
    inverse_key = "".join(str(bit) for bit in reversed(hexagram["lines"]))
    opposite_key = "".join("0" if bit == 1 else "1" for bit in hexagram["lines"])
    inverse = next((h for h in all_hexagrams if h["linesKey"] == inverse_key), None)
    opposite = next((h for h in all_hexagrams if h["linesKey"] == opposite_key), None)

    def _pair_summary(item: dict[str, Any] | None) -> dict[str, Any] | None:
        if item is None:
            return None
        return {
            "number": item["number"],
            "chinese": item["chinese"],
            "englishName": item["englishName"],
            "cardmoveUrl": item["cardmoveUrl"],
        }

    enriched = dict(hexagram)
    enriched["lineOrderNote"] = (
        "Lines are ordered bottom-to-top (line 1 = bottom, line 6 = top; 1 = solid/Yang, 0 = broken/Yin)."
    )
    enriched["pairedHexagram"] = {
        "inverse": _pair_summary(inverse),
        "opposite": _pair_summary(opposite),
    }
    enriched["references"] = {
        "cardPage": hexagram["cardmoveUrl"],
        "lookupTool": "https://nextmove.im/i-ching/hexagram-lookup",
        "all64Cards": "https://nextmove.im/home/en/cards",
        "museumMotifs": "https://nextmove.im/en/fangcun/motif-archive",
    }
    return enriched


def lookup_iching_hexagram(
    *,
    number: int | None = None,
    lines: str | list[int] | None = None,
    upper_trigram: str | None = None,
    lower_trigram: str | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    """Look up any of the 64 King Wen I Ching hexagrams offline."""
    hexagrams = load_hexagrams()

    if number is not None:
        if not isinstance(number, int) or isinstance(number, bool) or number < 1 or number > 64:
            return {
                "status": "error",
                "code": "invalid-number",
                "message": "number must be an integer from 1 to 64.",
            }
        return {
            "status": "ready",
            "matchType": "number",
            "hexagram": _enrich_hexagram(hexagrams[number - 1], hexagrams),
        }

    if lines is not None:
        cleaned = (
            "".join(str(b) for b in lines)
            if isinstance(lines, list)
            else re.sub(r"[^01]", "", str(lines))
        )
        if not re.fullmatch(r"[01]{6}", cleaned):
            return {
                "status": "error",
                "code": "invalid-lines",
                "message": 'lines must contain exactly 6 binary digits bottom-to-top (e.g. "111000" for Hexagram 11 Tai).',
            }
        found = next((h for h in hexagrams if h["linesKey"] == cleaned), None)
        if found is None:
            return {
                "status": "error",
                "code": "not-found",
                "message": f'No hexagram found for lines "{cleaned}".',
            }
        return {
            "status": "ready",
            "matchType": "lines",
            "hexagram": _enrich_hexagram(found, hexagrams),
        }

    if upper_trigram or lower_trigram:
        upper = _normalize_trigram(upper_trigram)
        lower = _normalize_trigram(lower_trigram)
        if not upper or not lower:
            return {
                "status": "error",
                "code": "invalid-trigrams",
                "message": "Provide both upper_trigram and lower_trigram using Heaven, Earth, Thunder, Mountain, Lake, Wind, Fire, or Water.",
            }
        found = next(
            (h for h in hexagrams if h["upperTrigram"] == upper and h["lowerTrigram"] == lower),
            None,
        )
        if found is None:
            return {
                "status": "error",
                "code": "not-found",
                "message": f"No hexagram found for {upper} over {lower}.",
            }
        return {
            "status": "ready",
            "matchType": "trigrams",
            "hexagram": _enrich_hexagram(found, hexagrams),
        }

    if query:
        norm = _normalize_text(query)
        exact = next(
            (
                h
                for h in hexagrams
                if _normalize_text(h["chinese"]) == norm
                or _normalize_text(h["traditionalChapter"]) == norm
                or _normalize_text(h["pinyin"]) == norm
                or _normalize_text(h["englishName"]) == norm
            ),
            None,
        )
        if exact is not None:
            return {
                "status": "ready",
                "matchType": "exact-query",
                "hexagram": _enrich_hexagram(exact, hexagrams),
            }
        matches = [
            h
            for h in hexagrams
            if norm in _normalize_text(h["chinese"])
            or norm in _normalize_text(h["pinyin"])
            or norm in _normalize_text(h["englishName"])
            or norm in _normalize_text(h["subtitle"])
        ]
        if len(matches) == 1:
            return {
                "status": "ready",
                "matchType": "query",
                "hexagram": _enrich_hexagram(matches[0], hexagrams),
            }
        if len(matches) > 1:
            return {
                "status": "multiple",
                "count": len(matches),
                "matches": [_enrich_hexagram(h, hexagrams) for h in matches[:10]],
            }
        return {
            "status": "error",
            "code": "not-found",
            "message": f'No I Ching hexagram matched "{query}".',
        }

    return {
        "status": "error",
        "code": "missing-argument",
        "message": "Provide number (1-64), lines ('111000'), upper_trigram + lower_trigram, or query.",
    }
