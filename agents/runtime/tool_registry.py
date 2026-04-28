from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from agents.tools.base import Tool


@dataclass
class ToolRegistry:
    tools: dict[str, Tool]

    def describe_tools(self) -> str:
        lines: list[str] = []
        for name, tool in self.tools.items():
            lines.append(f"- {name}: {tool.spec.description} input_schema={tool.spec.input_schema}")
        return "\n".join(lines)

    async def run(self, name: str, tool_input: dict[str, Any]) -> Any:
        tool = self.tools.get(name)
        if tool is None:
            raise ValueError(f"Unknown tool: {name}")
        return await tool.run(tool_input)

