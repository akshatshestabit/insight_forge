from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel

from agents.runtime.langgraph_agent import LangGraphReActAgent
from agents.runtime.models import default_model
from agents.runtime.tool_registry import ToolRegistry
from agents.tools.calculator import CalculatorTool
from agents.tools.file_reader import FileReaderTool
from agents.tools.web_search import WebSearchTool
from backend.app.logging.trace_logger import TraceLogger


router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str
    message: str


@router.post("")
async def chat(req: ChatRequest):
    tools = ToolRegistry(
        tools={
            "web_search": WebSearchTool(),
            "calculator": CalculatorTool(),
            "file_reader": FileReaderTool(root_dir=Path("/app")),
        }
    )
    agent = LangGraphReActAgent(model=default_model(), tools=tools)
    result = await agent.run(session_id=req.session_id, message=req.message)

    TraceLogger(base_dir=Path("backend/app/logging/traces")).write_session(
        session_id=req.session_id, trace=result.trace
    )

    return {
        "session_id": req.session_id,
        "answer": result.answer,
        "trace": [e.__dict__ for e in result.trace],
    }

