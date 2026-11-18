"""FastAPI application for sandboxed data analyst agent with session isolation."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.agent.analyst import CodeAnalystAgent
from src.sandbox.models import (
    AgentTurnResponse,
    ExecutionResult,
    SessionState,
)

app = FastAPI(
    title="Sandboxed Code Analyst Agent API",
    description="Stateful autonomous data analyst agent in isolated micro-sandbox with AST security and self-healing execution.",
    version="0.1.0",
)

AGENT = CodeAnalystAgent()


class ExecuteRequest(BaseModel):
    session_id: str = "default-session"
    code: str
    timeout_sec: float = 3.0


class ChatRequest(BaseModel):
    session_id: str = "default-session"
    prompt: str
    code: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy", "service": "sandboxed-code-analyst-agent"}


@app.post("/v1/agent/execute", response_model=ExecutionResult)
def execute_code(payload: ExecuteRequest) -> ExecutionResult:
    if not payload.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty")

    session = AGENT.get_or_create_session(payload.session_id)
    res, updated_ns = AGENT.executor.execute(
        code=payload.code,
        namespace=session.namespace,
        timeout_sec=payload.timeout_sec,
    )
    session.namespace = updated_ns
    session.turn_count += 1
    session.update_timestamp()

    return res


@app.post("/v1/agent/chat", response_model=AgentTurnResponse)
def chat_turn(payload: ChatRequest) -> AgentTurnResponse:
    if not payload.prompt.strip() or not payload.code.strip():
        raise HTTPException(status_code=400, detail="Prompt and code must be non-empty")

    return AGENT.run_turn(
        session_id=payload.session_id,
        prompt=payload.prompt,
        initial_code=payload.code,
    )


@app.get("/v1/agent/sessions/{session_id}/state", response_model=SessionState)
def get_session_state(session_id: str) -> SessionState:
    if session_id not in AGENT.sessions:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    return AGENT.sessions[session_id].get_state()


@app.delete("/v1/agent/sessions/{session_id}")
def delete_session(session_id: str) -> dict[str, str]:
    if session_id in AGENT.sessions:
        AGENT.sessions[session_id].clear()
        del AGENT.sessions[session_id]
        return {"status": "deleted", "session_id": session_id}
    raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
