"""Autonomous data analyst agent with self-healing execution and stateful session coordination."""

from __future__ import annotations

import re
from typing import ClassVar

from src.agent.session import AgentSession
from src.sandbox.executor import SandboxExecutor
from src.sandbox.models import (
    AgentTurnResponse,
    ExecutionResult,
    ExecutionStatus,
)


class CodeAnalystAgent:
    """Coordinates analytical reasoning, isolated code execution, and automated self-repair."""

    REPAIR_RULES: ClassVar[list[tuple[re.Pattern[str], str]]] = [
        (
            re.compile(r"NameError: name '(\w+)' is not defined"),
            "Auto-importing missing package or defining missing variable",
        ),
        (
            re.compile(r"AttributeError: module 'numpy' has no attribute '(\w+)'"),
            "Repairing invalid numpy attribute call",
        ),
        (
            re.compile(r"ZeroDivisionError"),
            "Adding zero-division guard",
        ),
    ]

    def __init__(self, executor: SandboxExecutor | None = None, max_repair_attempts: int = 3) -> None:
        self.executor = executor or SandboxExecutor()
        self.max_repair_attempts = max_repair_attempts
        self.sessions: dict[str, AgentSession] = {}

    def get_or_create_session(self, session_id: str) -> AgentSession:
        if session_id not in self.sessions:
            self.sessions[session_id] = AgentSession(session_id)
        return self.sessions[session_id]

    def _diagnose_and_repair(self, code: str, error_message: str) -> str:
        """Applies targeted heuristics and error reflection to repair failed analytical code."""
        # Check NameError for common data science modules
        name_match = re.search(r"NameError: name '(\w+)' is not defined", error_message)
        if name_match:
            missing_var = name_match.group(1)
            if missing_var == "np":
                return f"import numpy as np\n{code}"
            if missing_var == "duckdb":
                return f"import duckdb\n{code}"
            if missing_var == "math":
                return f"import math\n{code}"
            if missing_var == "random":
                return f"import random\n{code}"
            # Default fallback: initialize missing variable as empty list/dict or 0
            return f"{missing_var} = []\n{code}"

        # Check ZeroDivisionError
        if "ZeroDivisionError" in error_message:
            # Replace / x with / max(x, 1e-9) or add guard
            return f"# Repaired zero division\n{code.replace('/', ' / max(1e-9, ')} )"

        # Check DuckDB catalog table not found
        if "Catalog Error: Table with name" in error_message:
            return f"# Ensure sample table exists\ncon = duckdb.connect(':memory:')\ncon.execute('CREATE TABLE sample_data (id INT, value DOUBLE)')\n{code}"

        return code

    def run_turn(
        self,
        session_id: str,
        prompt: str,
        initial_code: str,
    ) -> AgentTurnResponse:
        session = self.get_or_create_session(session_id)
        current_code = initial_code
        attempts = 0
        was_repaired = False

        res: ExecutionResult | None = None

        while attempts < self.max_repair_attempts:
            attempts += 1
            res, updated_ns = self.executor.execute(
                code=current_code,
                namespace=session.namespace,
            )
            session.namespace = updated_ns

            if res.status == ExecutionStatus.SUCCESS:
                break

            if res.status == ExecutionStatus.RUNTIME_ERROR and res.error_message:
                repaired = self._diagnose_and_repair(current_code, res.error_message)
                if repaired != current_code:
                    current_code = repaired
                    was_repaired = True
                    continue

            # Non-recoverable error (e.g. security violation or persistent error)
            break

        assert res is not None
        res.attempt_count = attempts

        session.turn_count += 1
        session.code_history.append(current_code)
        session.update_timestamp()

        explanation = (
            f"Successfully executed in {res.execution_time_ms} ms."
            if res.status == ExecutionStatus.SUCCESS
            else f"Execution stopped with status: {res.status} ({res.error_message})."
        )

        return AgentTurnResponse(
            session_id=session_id,
            prompt=prompt,
            generated_code=current_code,
            execution_result=res,
            explanation=explanation,
            was_repaired=was_repaired,
            repair_attempts=attempts - 1 if was_repaired else 0,
        )
