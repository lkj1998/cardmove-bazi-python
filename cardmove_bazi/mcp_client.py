"""Zero-dependency Streamable HTTP Remote MCP & Open Datasets client for https://nextmove.im.

Connects to CardMove's stateless public Remote MCP endpoint (https://nextmove.im/mcp) with
no API key, no authentication, and pure Python standard library urllib.request.
"""

from __future__ import annotations

import gzip
import http.client
import json
import urllib.error
import urllib.request
from typing import Any

DEFAULT_MCP_ENDPOINT = "https://nextmove.im/mcp"
DEFAULT_PROTOCOL_VERSION = "2025-03-26"

PUBLIC_DATASET_URLS: dict[str, str] = {
    "bazi-true-solar-time-vectors": "https://nextmove.im/datasets/bazi-true-solar-time-vectors.json",
    "solar-terms-2026-2027": "https://nextmove.im/datasets/solar-terms-2026-2027.json",
    "iching-64-hexagrams": "https://nextmove.im/datasets/iching-64-hexagrams.json",
    "fangcun-museum-provenance": "https://nextmove.im/datasets/fangcun-museum-provenance.json",
}


def _decode_response_bytes(payload_bytes: bytes, content_encoding: str) -> str:
    if content_encoding.lower() == "gzip":
        payload_bytes = gzip.decompress(payload_bytes)
    return payload_bytes.decode("utf-8")


def _read_http_json(resp: Any) -> dict[str, Any]:
    encoding = resp.getheader("Content-Encoding", "") or ""
    try:
        payload_bytes = resp.read()
    except http.client.IncompleteRead as exc:
        if not exc.partial:
            raise
        # Verify integrity via gzip CRC32 (if compressed) and full JSON parse before accepting.
        try:
            return json.loads(_decode_response_bytes(exc.partial, encoding))
        except Exception:
            raise exc
    return json.loads(_decode_response_bytes(payload_bytes, encoding))


class CardMoveMCPError(RuntimeError):
    """Raised when the remote CardMove MCP server returns an RPC or transport error."""


class CardMoveMCPClient:
    """Stateless Streamable HTTP JSON-RPC 2.0 client for https://nextmove.im/mcp."""

    def __init__(
        self,
        endpoint: str = DEFAULT_MCP_ENDPOINT,
        *,
        timeout: float = 15.0,
        user_agent: str = "cardmove-bazi-python/1.0.0 (+https://github.com/lkj1998/cardmove-bazi-python)",
    ) -> None:
        self.endpoint = endpoint
        self.timeout = timeout
        self.user_agent = user_agent
        self._req_id = 0

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def rpc(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Send a single JSON-RPC 2.0 request to the Remote MCP endpoint."""
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "User-Agent": self.user_agent,
        }
        last_err: Exception | None = None
        parsed: dict[str, Any] = {}
        for _attempt in range(3):
            req = urllib.request.Request(
                self.endpoint,
                data=body,
                method="POST",
                headers=headers,
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    parsed = _read_http_json(resp)
                last_err = None
                break
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")
                raise CardMoveMCPError(f"HTTP {exc.code} from {self.endpoint}: {detail}") from exc
            except (http.client.IncompleteRead, http.client.RemoteDisconnected, urllib.error.URLError) as exc:
                last_err = exc
        if last_err is not None:
            raise CardMoveMCPError(f"Network error contacting {self.endpoint}: {last_err}") from last_err

        if "error" in parsed:
            err = parsed["error"]
            raise CardMoveMCPError(f"MCP error {err.get('code')}: {err.get('message')}")
        return parsed.get("result", {})

    def initialize(
        self,
        *,
        client_name: str = "cardmove-bazi-python",
        client_version: str = "1.0.0",
    ) -> dict[str, Any]:
        """Execute MCP initialize handshake against https://nextmove.im/mcp."""
        return self.rpc(
            "initialize",
            {
                "protocolVersion": DEFAULT_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": client_name, "version": client_version},
            },
        )

    def list_tools(self) -> list[dict[str, Any]]:
        """List all deterministic tools exposed by the remote MCP server."""
        result = self.rpc("tools/list")
        return list(result.get("tools", []))

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Invoke a remote MCP tool and parse its structured JSON payload."""
        result = self.rpc("tools/call", {"name": name, "arguments": arguments or {}})
        if result.get("isError"):
            text = ""
            content = result.get("content") or []
            if content and isinstance(content[0], dict):
                text = str(content[0].get("text", ""))
            raise CardMoveMCPError(text or f"Remote tool '{name}' returned an error.")
        if "structuredContent" in result and isinstance(result["structuredContent"], dict):
            return result["structuredContent"]
        content = result.get("content") or []
        if content and isinstance(content[0], dict) and isinstance(content[0].get("text"), str):
            return json.loads(content[0]["text"])
        return result

    def calculate_bazi_pillars(
        self,
        date: str,
        *,
        time: str | None = None,
        city: str | None = None,
        time_zone: str | None = None,
        longitude: float | None = None,
    ) -> dict[str, Any]:
        """Compute full Four Pillars + Day Master + Ten Gods via https://nextmove.im/mcp."""
        args: dict[str, Any] = {"date": date}
        if time is not None:
            args["time"] = time
        if city is not None:
            args["city"] = city
        if time_zone is not None:
            args["timeZone"] = time_zone
        if longitude is not None:
            args["longitude"] = longitude
        return self.call_tool("calculate_bazi_pillars", args)

    def calculate_qimen_dunjia(
        self,
        date: str,
        time: str,
        *,
        offset: str = "+08:00",
    ) -> dict[str, Any]:
        """Compute Hourly Qi Men Dun Jia Nine Palaces chart via https://nextmove.im/mcp."""
        return self.call_tool("calculate_qimen_dunjia", {"date": date, "time": time, "offset": offset})

    def lookup_iching_hexagram(
        self,
        *,
        number: int | None = None,
        lines: str | None = None,
        upper_trigram: str | None = None,
        lower_trigram: str | None = None,
        query: str | None = None,
    ) -> dict[str, Any]:
        """Look up any of the 64 I Ching hexagrams via https://nextmove.im/mcp."""
        args: dict[str, Any] = {}
        if number is not None:
            args["number"] = number
        if lines is not None:
            args["lines"] = lines
        if upper_trigram is not None:
            args["upperTrigram"] = upper_trigram
        if lower_trigram is not None:
            args["lowerTrigram"] = lower_trigram
        if query is not None:
            args["query"] = query
        return self.call_tool("lookup_iching_hexagram", args)

    def get_chinese_almanac(self, date: str | None = None) -> dict[str, Any]:
        """Look up the Chinese Lunar Almanac (Huangli) via https://nextmove.im/mcp."""
        args: dict[str, Any] = {}
        if date is not None:
            args["date"] = date
        return self.call_tool("get_chinese_almanac", args)

    def verify_bazi_test_vectors(self) -> dict[str, Any]:
        """Run all 22 CERN Zenodo vectors live on https://nextmove.im/mcp."""
        return self.call_tool("verify_bazi_test_vectors", {})


def fetch_dataset(dataset_id: str, *, timeout: float = 15.0) -> dict[str, Any]:
    """Download one of CardMove's 4 public JSON datasets from https://nextmove.im/datasets."""
    url = PUBLIC_DATASET_URLS.get(dataset_id)
    if url is None:
        raise ValueError(
            f"Unknown dataset_id '{dataset_id}'. Choose one of: {', '.join(sorted(PUBLIC_DATASET_URLS))}."
        )
    headers = {
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "User-Agent": "cardmove-bazi-python/1.0.0 (+https://github.com/lkj1998/cardmove-bazi-python)",
    }
    last_err: Exception | None = None
    for _attempt in range(3):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return _read_http_json(resp)
        except (http.client.IncompleteRead, http.client.RemoteDisconnected, urllib.error.URLError) as exc:
            last_err = exc
    raise CardMoveMCPError(f"Failed to fetch dataset '{dataset_id}': {last_err}") from last_err
