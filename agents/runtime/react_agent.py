from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from agents.runtime.tool_registry import ToolRegistry
from agents.runtime.types import AgentResult, ChatModel, TraceEvent


_ACTION_RE = re.compile(r"^Action:\s*(?P<name>[a-zA-Z0-9_\\-]+)\s*$", re.MULTILINE)
_INPUT_RE = re.compile(r"^Action Input:\s*(?P<input>\\{.*\\}|.*)$", re.MULTILINE | re.DOTALL)
_FINAL_RE = re.compile(r"^Final:\s*(?P<final>.*)$", re.MULTILINE | re.DOTALL)


REACT_SYSTEM = """You are an assistant using the ReAct pattern.\n\nYou may use tools to answer the user.\n\nTOOLS:\n{tool_help}\n\nFormat:\nThought: <one short thought>\nAction: <tool_name> (optional)\nAction Input: <json object or string> (optional)\nObservation: <tool result> (written by system after tool)\n...\nFinal: <final answer>\n\nRules:\n- If you use a tool, you MUST provide both Action and Action Input.\n- Action Input should be a JSON object when possible.\n- Do NOT fabricate tool results.\n- Prefer tools only when needed.\n"""


@dataclass
class ReActAgent:
    model: ChatModel
    tools: ToolRegistry
    max_steps: int = 6

    async def run(self, *, session_id: str, message: str) -> AgentResult:
        trace: list[TraceEvent] = [TraceEvent(type="user_message", data={"session_id": session_id, "message": message})]

        system = REACT_SYSTEM.format(tool_help=self.tools.describe_tools())
        messages: list[dict[str, str]] = [{"role": "user", "content": message}]

        scratch = ""
        for step in range(self.max_steps):
            content = await self.model.complete(system=system, messages=messages + ([{"role": "assistant", "content": scratch}] if scratch else []))
            trace.append(TraceEvent(type="model_response", data={"step": step, "content": content}))

            final = _FINAL_RE.search(content)
            if final:
                answer = final.group("final").strip()
                trace.append(TraceEvent(type="final_answer", data={"answer": answer}))
                return AgentResult(answer=answer, trace=trace)

            action = _ACTION_RE.search(content)
            action_input = _INPUT_RE.search(content)
            if not action or not action_input:
                # treat as final if model didn't follow format
                answer = content.strip()
                trace.append(TraceEvent(type="final_answer", data={"answer": answer, "note": "model_output_unstructured"}))
                return AgentResult(answer=answer, trace=trace)

            tool_name = action.group("name").strip()
            raw_input = action_input.group("input").strip()
            try:
                tool_input: dict[str, Any]
                if raw_input.startswith("{"):
                    tool_input = json.loads(raw_input)
                else:
                    tool_input = {"query": raw_input}
            except Exception:
                tool_input = {"query": raw_input}

            trace.append(TraceEvent(type="tool_call", data={"step": step, "tool": tool_name, "input": tool_input}))
            try:
                result = await self.tools.run(tool_name, tool_input)
                trace.append(TraceEvent(type="tool_result", data={"step": step, "tool": tool_name, "result": result}))
                scratch = content + "\nObservation: " + json.dumps(result, ensure_ascii=False)
            except Exception as e:
                trace.append(TraceEvent(type="error", data={"step": step, "tool": tool_name, "error": str(e)}))
                scratch = content + "\nObservation: ERROR: " + str(e)

        answer = "I hit the maximum number of reasoning steps."
        trace.append(TraceEvent(type="final_answer", data={"answer": answer, "note": "max_steps"}))
        return AgentResult(answer=answer, trace=trace)

