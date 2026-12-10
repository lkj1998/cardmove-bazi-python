"""Example: Attach CardMove deterministic tools to Anthropic Claude Messages API."""

import json
import os

from cardmove_bazi import anthropic_tools, dispatch_tool_call


def demo_with_anthropic_sdk() -> None:
    """Requires `pip install anthropic` and `ANTHROPIC_API_KEY`."""
    import anthropic  # type: ignore[import-not-found]

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        tools=anthropic_tools(),
        messages=[
            {
                "role": "user",
                "content": "Look up I Ching Hexagram lines 111000 and compute the Hourly Qi Men Dun Jia chart for 2027-02-04 10:00 +08:00.",
            }
        ],
    )
    for block in response.content:
        if block.type == "tool_use":
            result = dispatch_tool_call(block.name, block.input)
            print(block.name, "->", json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    print(f"Anthropic tool schemas ready: {[t['name'] for t in anthropic_tools()]}")
