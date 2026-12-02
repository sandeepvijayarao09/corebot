"""A five-turn live demo with a throwaway database.

Usage:
  uv run python demo.py
"""

from pathlib import Path
import tempfile

from corebot import bot as bot_lib

TURNS = [
    ("one", "Hi! I'm Sandeep. I'm vegetarian and I prefer metric units."),
    ("one", "What's an 18% tip on a $64.50 bill, split 3 ways?"),
    ("one", "What time is it in Tokyo and in Boston?"),
    # A new session: Corebot still knows the saved facts.
    ("two", "Suggest a quick dinner I could make tonight."),
    # Needs a web search.
    ("two", "What's the latest stable Python release?"),
]


def main() -> None:
    """Runs the demo conversation and prints each turn."""
    bot = bot_lib.Bot(db=Path(tempfile.mkdtemp()) / "demo.db")
    for session, text in TURNS:
        result = bot.chat(session, "sandeep", text)
        tools = ", ".join(result["tools"]) or "-"
        print(f"\nyou > {text}\nbot > {result['reply']}\n     tools: {tools}")
    print("\nsaved facts:", bot.memory.facts("sandeep"))


if __name__ == "__main__":
    main()
