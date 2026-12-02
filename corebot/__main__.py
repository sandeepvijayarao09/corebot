"""Runs Corebot.

Usage:
  python -m corebot          Chat in the terminal.
  python -m corebot serve    Serve the chat and voice pages on port 8787.
"""

from __future__ import annotations

import sys
import uuid

from corebot import bot as bot_lib
from corebot import server


def terminal(bot: bot_lib.Bot) -> None:
    """Chats in the terminal until /quit.

    Args:
        bot: The bot to talk to.
    """
    session = uuid.uuid4().hex[:8]
    print("Corebot. Type /facts, /forget or /quit.\n")
    while (text := input("you > ").strip()) != "/quit":
        if text == "/facts":
            print("\n".join(bot.memory.facts("local")) or "(nothing saved)")
        elif text == "/forget":
            bot.memory.forget("local")
            print("Forgot everything about you.")
        else:
            try:
                reply = bot.chat(session, "local", text)["reply"]
            except RuntimeError as e:
                print(f"error: {e}\n")
            else:
                print(f"bot > {reply}\n")


def main() -> None:
    """Starts the terminal chat, or the server with `serve`."""
    bot = bot_lib.Bot()
    if sys.argv[1:] == ["serve"]:
        server.serve(bot)
    else:
        terminal(bot)


if __name__ == "__main__":
    main()
