"""Data models for sandboxed execution, AST security analysis, and agent sessions."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    TIMEOUT = "TIMEOUT"
    SECURITY_VIOLATION = "SECURITY_VIOLATION"
    SYNTAX_ERROR = "SYNTAX_ERROR"
    RUNTIME_ERROR = "RUNTIME_ERROR"


class SecurityViolationType(str, Enum):
    FORBIDDEN_IMPORT = "FORBIDDEN_IMPORT"
    FORBIDDEN_BUILTIN = "FORBIDDEN_BUILTIN"
    FORBIDDEN_ATTRIBUTE = "FORBIDDEN_ATTRIBUTE"
    DYNAMIC_EVAL = "DYNAMIC_EVAL"
    INFINITE_LOOP_SUSPECT = "INFINITE_LOOP_SUSPECT"


class SecurityViolation(BaseModel):
    violation_type: SecurityViolationType
    detail: str
    line_number: int | None = None
    node_name: str | None = None


class ASTAuditResult(BaseModel):
    is_safe: bool
    violations: list[SecurityViolation] = Field(default_factory=list)
    ast_node_count: int = 0
    analysis_latency_us: float = 0.0


class ExecutionResult(BaseModel):
    code: str
    status: ExecutionStatus
    stdout: str = ""
    stderr: str = ""
    execution_time_ms: float = 0.0
    memory_mb: float = 0.0
    return_value: str | None = None
    figures: list[str] = Field(default_factory=list)  # Base64 PNGs or SVG plots
    error_message: str | None = None
    attempt_count: int = 1


class SessionVariableMeta(BaseModel):
    name: str
    type_name: str
    shape_or_len: str | None = None
    preview: str = ""


class SessionState(BaseModel):
    session_id: str
    created_at: str
    last_active: str
    variables: list[SessionVariableMeta] = Field(default_factory=list)
    turn_count: int = 0


class AgentTurnResponse(BaseModel):
    session_id: str
    prompt: str
    generated_code: str
    execution_result: ExecutionResult
    explanation: str
    was_repaired: bool = False
    repair_attempts: int = 0
