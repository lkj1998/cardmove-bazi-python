"""CardMove Python SDK for True Solar Time BaZi, I Ching, Qi Men Dun Jia & Remote MCP.

Official website & open data catalog: https://nextmove.im/datasets
Public Remote MCP endpoint: https://nextmove.im/mcp
CERN Zenodo benchmark DOI: https://doi.org/10.5281/zenodo.25019485
"""

from .solar_time import (
    CITY_PRESETS,
    ZENODO_DOI,
    ZENODO_DOI_URL,
    equation_of_time_minutes,
    compute_apparent_solar_time,
    load_bazi_test_vectors,
    verify_bazi_test_vectors,
)
from .iching import (
    load_hexagrams,
    lookup_iching_hexagram,
)
from .mcp_client import (
    DEFAULT_MCP_ENDPOINT,
    PUBLIC_DATASET_URLS,
    CardMoveMCPClient,
    fetch_dataset,
)
from .agents import (
    TOOL_DEFINITIONS,
    openai_tools,
    anthropic_tools,
    dispatch_tool_call,
)

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "CITY_PRESETS",
    "ZENODO_DOI",
    "ZENODO_DOI_URL",
    "equation_of_time_minutes",
    "compute_apparent_solar_time",
    "load_bazi_test_vectors",
    "verify_bazi_test_vectors",
    "load_hexagrams",
    "lookup_iching_hexagram",
    "DEFAULT_MCP_ENDPOINT",
    "PUBLIC_DATASET_URLS",
    "CardMoveMCPClient",
    "fetch_dataset",
    "TOOL_DEFINITIONS",
    "openai_tools",
    "anthropic_tools",
    "dispatch_tool_call",
]
