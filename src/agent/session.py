"""Stateful REPL session manager preserving variables and datasets across turns."""

from __future__ import annotations

import types
from datetime import UTC, datetime
from typing import Any

from src.sandbox.models import SessionState, SessionVariableMeta


class AgentSession:
    """Encapsulates a user analytical session, preserving variables and state across multi-turn interactions."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        self.created_at = datetime.now(UTC).isoformat()
        self.last_active = self.created_at
        self.namespace: dict[str, Any] = {}
        self.turn_count: int = 0
        self.code_history: list[str] = []

    def update_timestamp(self) -> None:
        self.last_active = datetime.now(UTC).isoformat()

    def get_state(self) -> SessionState:
        var_metas: list[SessionVariableMeta] = []

        for name, val in self.namespace.items():
            if name.startswith("_") or isinstance(val, (types.ModuleType, types.FunctionType)):
                continue

            type_name = type(val).__name__
            shape_or_len: str | None = None
            if hasattr(val, "shape"):
                shape_or_len = f"shape={val.shape}"
            elif hasattr(val, "__len__"):
                shape_or_len = f"len={len(val)}"

            preview = repr(val)
            if len(preview) > 80:
                preview = preview[:77] + "..."

            var_metas.append(
                SessionVariableMeta(
                    name=name,
                    type_name=type_name,
                    shape_or_len=shape_or_len,
                    preview=preview,
                )
            )

        return SessionState(
            session_id=self.session_id,
            created_at=self.created_at,
            last_active=self.last_active,
            variables=var_metas,
            turn_count=self.turn_count,
        )

    def clear(self) -> None:
        self.namespace.clear()
        self.code_history.clear()
        self.turn_count = 0
        self.update_timestamp()
