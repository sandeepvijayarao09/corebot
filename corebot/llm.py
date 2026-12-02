"""Talks to Claude through the `claude` CLI.

The CLI runs on whatever it's signed in with: a Claude subscription on your
own computer, or an API key on a server. Every reply is forced into one JSON
shape, either text for the user or a list of tools to call.
"""

from __future__ import annotations

from collections.abc import Callable
from collections.abc import Sequence
import dataclasses
import json
import subprocess
import tempfile
from typing import Any

# Claude must answer in this shape: a reply, or tools it wants to call.
SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "tool_calls": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "arguments_json": {"type": "string"},
                },
                "required": ["name", "arguments_json"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["reply", "tool_calls"],
    "additionalProperties": False,
}

TOOL_RULES = (
    "To call tools, list them in tool_calls (arguments as a JSON object "
    "string) and leave reply empty. You'll see the results next. To answer, "
    "fill reply and leave tool_calls empty."
)


@dataclasses.dataclass
class ToolCall:
    """A tool Claude wants to run.

    Attributes:
        name: The tool's name.
        args: Its keyword arguments.
    """

    name: str
    args: dict[str, Any]


@dataclasses.dataclass
class Reply:
    """One answer from Claude.

    Attributes:
        text: Text for the user; empty when it wants tools instead.
        tool_calls: Tools to run before it answers.
    """

    text: str
    tool_calls: list[ToolCall] = dataclasses.field(default_factory=list)


Runner = Callable[[list[str], str], dict[str, Any]]


def run_cli(args: list[str], prompt: str) -> dict[str, Any]:
    """Runs `claude -p` once, isolated from the user's own Claude setup.

    Args:
        args: Extra CLI arguments.
        prompt: The conversation, sent on stdin.

    Returns:
        The CLI's JSON output.

    Raises:
        RuntimeError: The CLI failed or reported an error.
    """
    proc = subprocess.run(
        [
            "claude",
            "-p",
            *args,
            "--output-format",
            "json",
            # Don't save transcripts, load MCP servers, or read the user's
            # settings and hooks.
            "--no-session-persistence",
            "--strict-mcp-config",
            "--setting-sources",
            "",
        ],
        input=prompt,
        capture_output=True,
        text=True,
        timeout=300,
        cwd=tempfile.gettempdir(),
        check=False,
    )
    try:
        data: dict[str, Any] = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        output = (proc.stderr or proc.stdout)[:300]
        raise RuntimeError(f"claude CLI failed: {output}") from e
    if data.get("is_error"):
        raise RuntimeError(
            data.get("result")
            or "claude CLI error (try `claude auth login --claudeai`)"
        )
    return data


class Claude:
    """A Claude model reached through the CLI.

    Attributes:
        model: Model name or alias passed to `--model`.
        run: Function that runs the CLI; replaced in tests.
    """

    def __init__(self, model: str = "opus", run: Runner = run_cli) -> None:
        self.model = model
        self.run = run

    def reply(
        self,
        system: str,
        conversation: Sequence[dict[str, str]],
        tools: str,
        files: Sequence[str] = (),
    ) -> Reply:
        """Asks Claude for the next reply.

        Args:
            system: The system prompt.
            conversation: Turns as dicts with `role` and `text`.
            tools: Description of the tools it may call.
            files: Paths Claude may read for this message, and nothing else.

        Returns:
            Claude's reply.

        Raises:
            RuntimeError: The CLI failed.
        """
        system += f"\n\nTools you can call:\n{tools}\n{TOOL_RULES}"
        prompt = "\n\n".join(f"{m['role']}: {m['text']}" for m in conversation)
        allowed = ["WebSearch"]
        if files:
            names = ", ".join(files)
            prompt += (
                f"\n\n(Files with this message: {names}. Read them first.)"
            )
            allowed += [f"Read(/{f})" for f in files]
        out = self.run(
            [
                "--model",
                self.model,
                "--effort",
                "low",
                "--system-prompt",
                system,
                "--json-schema",
                json.dumps(SCHEMA),
                "--tools",
                "WebSearch,Read" if files else "WebSearch",
                "--allowedTools",
                *allowed,
            ],
            prompt,
        )
        data = out.get("structured_output") or json.loads(
            out.get("result") or "{}"
        )
        calls = []
        for call in data.get("tool_calls") or []:
            try:
                args = json.loads(call.get("arguments_json") or "{}")
            except json.JSONDecodeError:
                args = {}
            if not isinstance(args, dict):
                args = {}
            calls.append(ToolCall(call.get("name", ""), args))
        return Reply((data.get("reply") or "").strip(), calls)
