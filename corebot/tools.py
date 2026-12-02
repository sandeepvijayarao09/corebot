"""Tools Corebot can call: plain functions whose docstring describes them."""

from __future__ import annotations

import ast
from collections.abc import Callable
from collections.abc import Mapping
import datetime
import inspect
import math
import operator
from typing import Any
import zoneinfo

_OPERATORS: dict[type, Callable[..., Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
}
_FUNCTIONS: dict[str, Callable[..., Any]] = {
    "sqrt": math.sqrt,
    "round": round,
    "abs": abs,
}
_MAX_EXPONENT = 100


def _evaluate(node: ast.AST) -> Any:
    """Evaluates a parsed arithmetic expression without running any code."""
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise ValueError("exponent too large")
        return _OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
        return _OPERATORS[type(node.op)](_evaluate(node.operand))
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCTIONS
    ):
        args = [_evaluate(a) for a in node.args]
        return _FUNCTIONS[node.func.id](*args)
    raise ValueError(
        "only numbers, + - * / % ** and sqrt/round/abs are allowed"
    )


def calculate(expression: str) -> str:
    """Do exact arithmetic, e.g. '64.5 * 0.18 / 3'."""
    return str(_evaluate(ast.parse(expression, mode="eval").body))


def current_time(timezone: str) -> str:
    """Current date and time in a timezone, e.g. 'Asia/Tokyo'."""
    now = datetime.datetime.now(zoneinfo.ZoneInfo(timezone))
    return now.strftime("%A %d %B %Y, %H:%M %Z")


def describe(tools: Mapping[str, Callable[..., Any]]) -> str:
    """Describes tools for the system prompt.

    Args:
        tools: Tool functions by name.

    Returns:
        One line per tool: its name, signature and docstring.
    """
    return "\n".join(
        f"- {name}{inspect.signature(f, eval_str=True)}: {inspect.getdoc(f)}"
        for name, f in tools.items()
    )


def run(
    tools: Mapping[str, Callable[..., Any]], name: str, args: dict[str, Any]
) -> str:
    """Runs one tool call.

    Args:
        tools: Tool functions by name.
        name: The tool to run.
        args: Its keyword arguments.

    Returns:
        The result as text, or `error: ...`. Errors go back to Claude so it
        can fix its input and try again.
    """
    if name not in tools:
        return f"error: no tool named {name}"
    try:
        return str(tools[name](**args))
    except Exception as e:  # noqa: BLE001 (any failure goes back to Claude)
        return f"error: {e}"
