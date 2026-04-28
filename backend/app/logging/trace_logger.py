from __future__ import annotations

import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

import orjson

from agents.runtime.types import TraceEvent


class TraceLogger:
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def write_session(self, *, session_id: str, trace: list[TraceEvent]) -> Path:
        ts = int(time.time() * 1000)
        out = self.base_dir / f"{session_id}_{ts}.json"
        payload: dict[str, Any] = {"session_id": session_id, "ts_ms": ts, "trace": [asdict(e) for e in trace]}
        out.write_bytes(orjson.dumps(payload, option=orjson.OPT_INDENT_2))
        return out

