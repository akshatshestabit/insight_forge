from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from typing import Any

import httpx

from agents.tools.base import ToolSpec


@dataclass
class WebSearchTool:
    spec = ToolSpec(
        name="web_search",
        description="Lightweight web search via DuckDuckGo HTML results (best-effort).",
        input_schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    )

    async def run(self, tool_input: dict[str, Any]) -> Any:
        q = str(tool_input["query"])
        url = "https://duckduckgo.com/html/?" + urllib.parse.urlencode({"q": q})
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            r = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            html = r.text

        # very small, brittle extraction; good enough for Day 1 tool plumbing
        results: list[dict[str, str]] = []
        for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.IGNORECASE):
            href, title = m.group(1), re.sub("<.*?>", "", m.group(2))
            results.append({"title": title.strip(), "url": href})
            if len(results) >= 5:
                break
        return {"query": q, "results": results}

