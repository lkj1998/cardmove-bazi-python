"""Example: Attach CardMove deterministic Eastern calendar tools to OpenAI Chat Completions."""

import json
import os

from cardmove_bazi import dispatch_tool_call, openai_tools


def demo_local_dispatch() -> None:
    """Runs locally without an API key to inspect the exact OpenAI tool schema & output."""
    tools = openai_tools()
    print(f"Loaded {len(tools)} OpenAI-compatible CardMove tools:")
    for t in tools:
        print(f"  - {t['function']['name']}")

    sample_result = dispatch_tool_call(
        "calculate_bazi_pillars",
        {"date": "2027-02-03", "time": "21:00", "city": "New York"},
    )
    print("\n2027 Ding-Wei New York cross-date Li Chun result from https://nextmove.im/mcp:")
    print(json.dumps(sample_result["readings"][0]["pillars"], ensure_ascii=False, indent=2))


def demo_with_openai_sdk() -> None:
    """Requires `pip install openai` and `OPENAI_API_KEY`."""
    from openai import OpenAI  # type: ignore[import-not-found]

    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    messages = [
        {
            "role": "user",
            "content": (
                "Compare the True Solar Time BaZi Four Pillars for two people born on 2024-03-20 at 11:15 "
                "local time in Tokyo vs. Seoul."
            ),
        }
    ]
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=messages,
        tools=openai_tools(),
    )
    msg = response.choices[0].message
    if msg.tool_calls:
        messages.append(msg)  # type: ignore[arg-type]
        for call in msg.tool_calls:
            result = dispatch_tool_call(call.function.name, call.function.arguments)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
        final = client.chat.completions.create(model="gpt-4.1", messages=messages)
        print(final.choices[0].message.content)


if __name__ == "__main__":
    demo_local_dispatch()
