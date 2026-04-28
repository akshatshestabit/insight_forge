from __future__ import annotations

import ast
import operator as op
from dataclasses import dataclass
from typing import Any

from agents.tools.base import ToolSpec


_ops = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.Pow: op.pow,
    ast.Mod: op.mod,
    ast.USub: op.neg,
}


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _ops:
        return _ops[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ops:
        return _ops[type(node.op)](_eval(node.operand))
    raise ValueError("Unsupported expression")


@dataclass
class CalculatorTool:
    spec = ToolSpec(
        name="calculator",
        description="Evaluate a simple arithmetic expression.",
        input_schema={"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]},
    )

    async def run(self, tool_input: dict[str, Any]) -> Any:
        expr = str(tool_input["expression"])
        tree = ast.parse(expr, mode="eval")
        return {"expression": expr, "result": _eval(tree.body)}

