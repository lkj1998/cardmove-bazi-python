# `cardmove-bazi-python`

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![PyPI version](https://img.shields.io/pypi/v/cardmove-bazi.svg)](https://pypi.org/project/cardmove-bazi/)
[![Hugging Face Datasets](https://img.shields.io/badge/Hugging%20Face-Datasets%20CC--BY--4.0-ffd21e)](https://huggingface.co/datasets/cardmove/eastern-cultural-astronomical-datasets)
[![Hugging Face Space](https://img.shields.io/badge/Hugging%20Face-Live%20MCP%20Playground-ff9d00)](https://huggingface.co/spaces/cardmove/bazi-qimen-iching-mcp)
[![Zenodo DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25019485.svg)](https://doi.org/10.5281/zenodo.25019485)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Remote MCP](https://img.shields.io/badge/Remote%20MCP-nextmove.im%2Fmcp-black.svg)](https://nextmove.im/docs/en/features/open-api)

**Deterministic True Solar Time BaZi (Four Pillars), 64 I Ching Hexagrams, Hourly Qi Men Dun Jia, Chinese Lunar Almanac, and zero-dependency Remote MCP client for Python AI agents** — maintained by **[CardMove](https://nextmove.im)**.

- **Zero external runtime dependencies** on Linux/macOS (Python standard library only; `tzdata` marker on Windows).
- **22/22 exact-second astronomical parity** audited against **[CERN Zenodo DOI `10.5281/zenodo.25019485`](https://doi.org/10.5281/zenodo.25019485)** (including Tokyo vs. Seoul 51-minute longitude gap, ambiguous bare `CST` rejection, US Autumn DST repeated hour dual-chart output, Late Zi solar-midnight rollback, and the **2027 Fire Goat / Ding-Wei Feb 3 New York cross-date Li Chun boundary**).
- **Direct access to live stateless Remote MCP (`https://nextmove.im/mcp`)** — zero API key, zero login, pure JSON-RPC 2.0 Streamable HTTP ([Official MCP Registry Glama Grade A Connector](https://glama.ai/mcp/connectors/io.github.lkj1998/cardmove-bazi-mcp) · [Live Browser Playground on Hugging Face Spaces](https://huggingface.co/spaces/cardmove/bazi-qimen-iching-mcp)).
- **Ready-to-drop tool schemas** for **OpenAI Chat Completions / Agents SDK**, **Anthropic Claude Tool Use**, **LangChain**, and **CrewAI**.

---

## Install

```bash
pip install cardmove-bazi
```

Or directly from GitHub:

```bash
pip install "git+https://github.com/lkj1998/cardmove-bazi-python.git"
```

---

## Quick Start

### 1. Offline 22/22 CERN Zenodo Astronomical Verification

```python
from cardmove_bazi import verify_bazi_test_vectors

report = verify_bazi_test_vectors()
print(f"{report['passed']}/{report['total']} exact-second vectors passed (DOI {report['doi']})")
# 22/22 exact-second vectors passed (DOI 10.5281/zenodo.25019485)
```

Or via CLI:

```bash
python -m cardmove_bazi verify
```

### 2. Offline True Solar Time (NOAA Equation of Time + Longitude)

```python
from cardmove_bazi import compute_apparent_solar_time

tokyo = compute_apparent_solar_time("2024-03-20", "11:15", city="tokyo")
seoul = compute_apparent_solar_time("2024-03-20", "11:15", city="seoul")

print("Tokyo:", tokyo["readings"][0]["apparentSolarClock"])  # 11:25:57 (Wu hour)
print("Seoul:", seoul["readings"][0]["apparentSolarClock"])  # 10:35:05 (Si hour)
```

### 3. Offline 64 King Wen I Ching Hexagrams

```python
from cardmove_bazi import lookup_iching_hexagram

tai = lookup_iching_hexagram(lines="111000")
print(tai["hexagram"]["number"], tai["hexagram"]["chinese"], tai["hexagram"]["englishName"])
# 11 泰 Peace / Flowing Together
```

### 4. Live Stateless Remote MCP Client (`https://nextmove.im/mcp`)

No API key, no registration, no rate-limit token wall:

```python
from cardmove_bazi import CardMoveMCPClient, fetch_dataset

mcp = CardMoveMCPClient()

# Full BaZi Four Pillars + Day Master + Ten Gods (2027 Fire Goat Feb 3 NYC boundary)
bazi = mcp.calculate_bazi_pillars("2027-02-03", time="21:00", city="New York")
print(bazi["readings"][0]["pillars"])
# {'year': '丁未', 'month': '壬寅', 'day': '癸丑', 'hour': '壬戌'}

# Hourly Qi Men Dun Jia Nine Palaces (Chai Bu Ju)
qimen = mcp.calculate_qimen_dunjia("2027-02-04", "10:00", offset="+08:00")
print(qimen["solarTerm"], qimen["polarity"], qimen["juNumber"])
# 立春 Yang Dun 5

# Chinese Lunar Almanac (2027 Lunar New Year)
almanac = mcp.get_chinese_almanac("2027-02-06")
print(almanac["lunarChinese"], almanac["dayPair"])
# 正月初一 丙辰

# Download any of the 4 public JSON datasets directly from https://nextmove.im/datasets
provenance = fetch_dataset("fangcun-museum-provenance")
print(provenance["totalMuseumReferences"], "museum provenance references across", provenance["paintingCount"], "paintings")
```

### 5. OpenAI / Anthropic / LangChain / CrewAI Tool Drop-In

```python
from cardmove_bazi import openai_tools, anthropic_tools, dispatch_tool_call

# Pass openai_tools() to client.chat.completions.create(..., tools=openai_tools())
# Pass anthropic_tools() to client.messages.create(..., tools=anthropic_tools())
result = dispatch_tool_call("lookup_iching_hexagram", {"lines": "111000"})
```

See runnable scripts in [`examples/openai_agent.py`](./examples/openai_agent.py), [`examples/anthropic_tools.py`](./examples/anthropic_tools.py), and [`examples/langchain_tool.py`](./examples/langchain_tool.py).

---

## CardMove Open Ecosystem & Authoritative Links

| Resource | URL |
| --- | --- |
| **Open Data Catalog (4 public JSON datasets)** | https://nextmove.im/datasets |
| **Live Public Remote MCP Endpoint (Streamable HTTP)** | `https://nextmove.im/mcp` |
| **Glama Remote MCP Connector** | https://glama.ai/mcp/connectors/im.nextmove/card-move-ba-zi-qi-men-i-ching-and-almanac |
| **MCP Server Card & OpenAPI 3.1 Spec** | https://nextmove.im/.well-known/mcp/server-card.json · https://nextmove.im/openapi.json |
| **Node.js / CLI MCP Server (npm)** | https://www.npmjs.com/package/cardmove-bazi-mcp |
| **Official MCP Registry Entry** | `io.github.lkj1998/cardmove-bazi-mcp` |
| **CERN Zenodo Test Vectors (22 vectors, MIT)** | https://doi.org/10.5281/zenodo.25019485 |
| **Methodology & Interactive Benchmark** | https://nextmove.im/methodology · https://nextmove.im/methodology/benchmark |
| **Web Calculators (EN / JA / KO)** | https://nextmove.im/bazi/calculator · https://nextmove.im/qimen/calculator · https://nextmove.im/i-ching/hexagram-lookup |

---

## Citation

If you use `cardmove-bazi-python` or the 22-vector astronomical benchmark in AI agents, benchmarks, or research, please cite [`CITATION.cff`](./CITATION.cff) and CERN Zenodo DOI `10.5281/zenodo.25019485`.

## License

MIT © 2026 [CardMove](https://nextmove.im)
