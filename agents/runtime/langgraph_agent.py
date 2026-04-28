from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from agents.runtime.tool_registry import ToolRegistry
from agents.runtime.types import AgentResult, ChatModel, TraceEvent

_ACTION_RE = re.compile(r"^Action:\s*(?P<name>[a-zA-Z0-9_\\-]+)\s*$", re.MULTILINE)
_INPUT_RE = re.compile(r"^Action Input:\s*(?P<input>\\{.*\\}|.*)$", re.MULTILINE | re.DOTALL)
_FINAL_RE = re.compile(r"^Final:\s*(?P<final>.*)$", re.MULTILINE | re.DOTALL)

REACT_SYSTEM = """You are an assistant using the ReAct pattern.

You may use tools to answer the user.

TOOLS:
{tool_help}

Format:
Thought: <one short thought>
Action: <tool_name> (optional)
Action Input: <json object or string> (optional)
Observation: <tool result> (written by system after tool)
...
Final: <final answer>
"""


class AgentState(TypedDict):
    session_id: str
    user_message: str
    step: int
    max_steps: int
    scratch: str
    answer: str | None
    pending_action: dict[str, Any] | None
    trace: list[TraceEvent]


@dataclass
class LangGraphReActAgent:
    model: ChatModel
    tools: ToolRegistry
    max_steps: int = 6

    def _graph(self):
        graph = StateGraph(AgentState)
        graph.add_node("llm_step", self._llm_step)
        graph.add_node("tool_step", self._tool_step)
        graph.set_entry_point("llm_step")
        graph.add_conditional_edges(
            "llm_step",
            self._route_after_llm,
            {
                "tool_step": "tool_step",
                "end": END,
            },
        )
        graph.add_edge("tool_step", "llm_step")
        return graph.compile()

    async def _llm_step(self, state: AgentState) -> AgentState:
        step = state["step"]
        if step >= state["max_steps"]:
            state["answer"] = "I hit the maximum number of reasoning steps."
            state["trace"].append(TraceEvent(type="final_answer", data={"answer": state["answer"], "note": "max_steps"}))
            state["pending_action"] = None
            return state

        system = REACT_SYSTEM.format(tool_help=self.tools.describe_tools())
        messages: list[dict[str, str]] = [{"role": "user", "content": state["user_message"]}]
        if state["scratch"]:
            messages.append({"role": "assistant", "content": state["scratch"]})

        content = await self.model.complete(system=system, messages=messages)
        state["trace"].append(TraceEvent(type="model_response", data={"step": step, "content": content}))

        final = _FINAL_RE.search(content)
        if final:
            state["answer"] = final.group("final").strip()
            state["trace"].append(TraceEvent(type="final_answer", data={"answer": state["answer"]}))
            state["pending_action"] = None
            return state

        action = _ACTION_RE.search(content)
        action_input = _INPUT_RE.search(content)
        if not action or not action_input:
            state["answer"] = content.strip()
            state["trace"].append(
                TraceEvent(type="final_answer", data={"answer": state["answer"], "note": "model_output_unstructured"})
            )
            state["pending_action"] = None
            return state

        raw_input = action_input.group("input").strip()
        try:
            parsed_input = json.loads(raw_input) if raw_input.startswith("{") else {"query": raw_input}
        except Exception:
            parsed_input = {"query": raw_input}

        state["pending_action"] = {
            "step": step,
            "tool": action.group("name").strip(),
            "input": parsed_input,
            "content": content,
        }
        return state

    async def _tool_step(self, state: AgentState) -> AgentState:
        action = state["pending_action"]
        if not action:
            return state

        state["trace"].append(
            TraceEvent(type="tool_call", data={"step": action["step"], "tool": action["tool"], "input": action["input"]})
        )
        try:
            result = await self.tools.run(action["tool"], action["input"])
            state["trace"].append(
                TraceEvent(type="tool_result", data={"step": action["step"], "tool": action["tool"], "result": result})
            )
            state["scratch"] = action["content"] + "\nObservation: " + json.dumps(result, ensure_ascii=False)
        except Exception as e:
            state["trace"].append(
                TraceEvent(type="error", data={"step": action["step"], "tool": action["tool"], "error": str(e)})
            )
            state["scratch"] = action["content"] + "\nObservation: ERROR: " + str(e)
        finally:
            state["step"] += 1
            state["pending_action"] = None
        return state

    def _route_after_llm(self, state: AgentState) -> str:
        if state["answer"] is not None:
            return "end"
        if state["pending_action"] is not None:
            return "tool_step"
        return "end"

    async def run(self, *, session_id: str, message: str) -> AgentResult:
        state: AgentState = {
            "session_id": session_id,
            "user_message": message,
            "step": 0,
            "max_steps": self.max_steps,
            "scratch": "",
            "answer": None,
            "pending_action": None,
            "trace": [TraceEvent(type="user_message", data={"session_id": session_id, "message": message})],
        }
        app = self._graph()
        result = await app.ainvoke(state)
        answer = result["answer"] or "No answer generated."
        return AgentResult(answer=answer, trace=result["trace"])

