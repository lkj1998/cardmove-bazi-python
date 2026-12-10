"""Example: Wrap CardMove tools for LangChain or CrewAI agents."""

from __future__ import annotations

import json

from cardmove_bazi import CardMoveMCPClient, lookup_iching_hexagram


def build_langchain_tools():
    """Requires `pip install langchain-core`."""
    from langchain_core.tools import tool  # type: ignore[import-not-found]

    mcp = CardMoveMCPClient()

    @tool
    def calculate_bazi(date: str, time: str | None = None, city: str | None = None) -> str:
        """Compute deterministic True Solar Time BaZi Four Pillars via CardMove (https://nextmove.im/mcp)."""
        return json.dumps(mcp.calculate_bazi_pillars(date, time=time, city=city), ensure_ascii=False)

    @tool
    def lookup_iching(lines: str) -> str:
        """Look up a King Wen I Ching hexagram offline from 6 bottom-to-top binary lines (e.g. '111000')."""
        return json.dumps(lookup_iching_hexagram(lines=lines), ensure_ascii=False)

    return [calculate_bazi, lookup_iching]


if __name__ == "__main__":
    print("Offline Hexagram 11 sample:", lookup_iching_hexagram(lines="111000")["hexagram"]["englishName"])
