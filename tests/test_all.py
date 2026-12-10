"""Unit & optional live E2E test suite for cardmove-bazi-python."""

from __future__ import annotations

import json
import os
import unittest
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cardmove_bazi import (
    CardMoveMCPClient,
    anthropic_tools,
    compute_apparent_solar_time,
    dispatch_tool_call,
    equation_of_time_minutes,
    fetch_dataset,
    load_hexagrams,
    lookup_iching_hexagram,
    openai_tools,
    verify_bazi_test_vectors,
)


def _has_iana_tzdb() -> bool:
    try:
        ZoneInfo("Asia/Tokyo")
        return True
    except ZoneInfoNotFoundError:
        return False


class TestSolarTimeAndVectors(unittest.TestCase):
    def test_22_zenodo_vectors_exact_second_offline(self) -> None:
        report = verify_bazi_test_vectors(use_iana_zoneinfo=False)
        self.assertEqual(report["doi"], "10.5281/zenodo.25019485")
        self.assertEqual(report["total"], 22)
        self.assertEqual(report["passed"], 22, f"Failed vectors: {[r for r in report['results'] if not r['passed']]}")
        self.assertTrue(report["allPassed"])

    @unittest.skipUnless(_has_iana_tzdb(), "System IANA tzdb (or tzdata) not installed")
    def test_22_zenodo_vectors_via_iana_zoneinfo(self) -> None:
        report = verify_bazi_test_vectors(use_iana_zoneinfo=True)
        self.assertEqual(report["passed"], 22)
        self.assertTrue(report["allPassed"])

    @unittest.skipUnless(_has_iana_tzdb(), "System IANA tzdb (or tzdata) not installed")
    def test_autumn_dst_fallback_emits_two_readings(self) -> None:
        res = compute_apparent_solar_time("2025-11-02", "01:30", city="new york")
        self.assertTrue(res["ambiguousDstFallback"])
        self.assertEqual(len(res["readings"]), 2)
        self.assertEqual(res["readings"][0]["apparentSolarClock"], "00:50:23")
        self.assertEqual(res["readings"][1]["apparentSolarClock"], "01:50:23")

    def test_tokyo_vs_seoul_same_timezone_51_minute_gap(self) -> None:
        tokyo = compute_apparent_solar_time("2024-03-20", "11:15", city="tokyo", utc_offset_minutes=540)
        seoul = compute_apparent_solar_time("2024-03-20", "11:15", city="seoul", utc_offset_minutes=540)
        self.assertEqual(tokyo["readings"][0]["apparentSolarClock"], "11:25:57")
        self.assertEqual(seoul["readings"][0]["apparentSolarClock"], "10:35:05")

    def test_rejects_ambiguous_bare_cst(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            compute_apparent_solar_time("2025-01-15", "12:00", time_zone="CST", longitude=121.4737, utc_offset_minutes=480)
        self.assertIn("CST", str(ctx.exception))

    def test_equation_of_time_bounds(self) -> None:
        # NOAA EOT stays within approximately [-15, +17] minutes year-round
        for month, day in ((2, 11), (5, 14), (7, 26), (11, 3)):
            eot = equation_of_time_minutes(2026, month, day)
            self.assertGreater(eot, -16.0)
            self.assertLess(eot, 17.5)


class TestIChingOffline(unittest.TestCase):
    def test_all_64_hexagrams_round_trip(self) -> None:
        hexagrams = load_hexagrams()
        self.assertEqual(len(hexagrams), 64)
        for idx, h in enumerate(hexagrams, start=1):
            by_num = lookup_iching_hexagram(number=idx)
            self.assertEqual(by_num["status"], "ready")
            self.assertEqual(by_num["hexagram"]["number"], idx)
            by_lines = lookup_iching_hexagram(lines=h["linesKey"])
            self.assertEqual(by_lines["status"], "ready")
            self.assertEqual(by_lines["hexagram"]["number"], idx)

    def test_hexagram_11_tai_lookup_variants(self) -> None:
        res_lines = lookup_iching_hexagram(lines="111000")
        self.assertEqual(res_lines["hexagram"]["number"], 11)
        self.assertEqual(res_lines["hexagram"]["chinese"], "泰")
        self.assertEqual(res_lines["hexagram"]["pairedHexagram"]["inverse"]["number"], 12)
        self.assertEqual(res_lines["hexagram"]["pairedHexagram"]["opposite"]["number"], 12)

        res_tri = lookup_iching_hexagram(upper_trigram="Earth", lower_trigram="Heaven")
        self.assertEqual(res_tri["hexagram"]["number"], 11)

        res_query = lookup_iching_hexagram(query="泰")
        self.assertEqual(res_query["hexagram"]["number"], 11)

    def test_invalid_inputs_return_error(self) -> None:
        self.assertEqual(lookup_iching_hexagram(number=65)["status"], "error")
        self.assertEqual(lookup_iching_hexagram(lines="1010")["status"], "error")


class TestAgentToolSchemas(unittest.TestCase):
    def test_openai_and_anthropic_schemas(self) -> None:
        oa = openai_tools()
        an = anthropic_tools()
        self.assertEqual(len(oa), 6)
        self.assertEqual(len(an), 6)
        self.assertEqual(oa[0]["type"], "function")
        self.assertIn("input_schema", an[0])

    def test_offline_tool_dispatch(self) -> None:
        hex_res = dispatch_tool_call("lookup_iching_hexagram", json.dumps({"lines": "111000"}))
        self.assertEqual(hex_res["hexagram"]["number"], 11)

        solar_res = dispatch_tool_call(
            "compute_apparent_solar_time",
            {"date": "2024-03-20", "time": "11:15", "city": "tokyo", "utcOffsetMinutes": 540},
        )
        self.assertEqual(solar_res["readings"][0]["apparentSolarClock"], "11:25:57")

        vec_res = dispatch_tool_call("verify_bazi_test_vectors", {})
        self.assertEqual(vec_res["passed"], 22)


@unittest.skipUnless(os.environ.get("CARDMOVE_LIVE_TEST") == "1", "Set CARDMOVE_LIVE_TEST=1 to run live remote MCP E2E tests")
class TestLiveRemoteMCP(unittest.TestCase):
    def test_live_remote_mcp_and_datasets(self) -> None:
        client = CardMoveMCPClient()
        init = client.initialize()
        self.assertEqual(init["serverInfo"]["name"], "cardmove-bazi-mcp")

        tools = client.list_tools()
        self.assertGreaterEqual(len(tools), 5)

        bazi = client.calculate_bazi_pillars("2024-03-20", time="11:15", city="Tokyo")
        self.assertEqual(bazi["readings"][0]["pillars"]["hour"], "戊午")

        qimen = client.calculate_qimen_dunjia("2027-02-04", "10:00", offset="+08:00")
        self.assertEqual(qimen["solarTerm"], "立春")

        almanac = client.get_chinese_almanac("2027-02-06")
        self.assertEqual(almanac["lunarMonth"], 1)
        self.assertEqual(almanac["lunarDay"], 1)
        self.assertEqual(almanac["lunarChinese"], "正月初一")
        self.assertEqual(almanac["dayPair"], "丙辰")

        audit = client.verify_bazi_test_vectors()
        self.assertTrue(audit["allPassed"])
        self.assertEqual(audit["passed"], 22)

        dataset = fetch_dataset("fangcun-museum-provenance")
        self.assertEqual(dataset["paintingCount"], 64)
        self.assertEqual(dataset["totalMuseumReferences"], 125)


if __name__ == "__main__":
    unittest.main()
