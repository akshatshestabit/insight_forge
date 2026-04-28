from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agents.tools.base import ToolSpec


@dataclass
class FileReaderTool:
    root_dir: Path

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="file_reader",
            description="Read a UTF-8 text file under the project root (safe path only).",
            input_schema={"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
        )

    async def run(self, tool_input: dict[str, Any]) -> Any:
        rel = str(tool_input["path"])
        p = (self.root_dir / rel).resolve()
        if not str(p).startswith(str(self.root_dir.resolve())):
            raise ValueError("Path escapes project root")
        if not p.exists() or not p.is_file():
            raise FileNotFoundError(rel)
        text = p.read_text(encoding="utf-8", errors="replace")
        # keep payload bounded
        if len(text) > 20_000:
            text = text[:20_000] + "\n... (truncated) ..."
        return {"path": rel, "content": text}

