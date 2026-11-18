"""Isolated micro-sandbox execution engine with resource limits and output capture."""

from __future__ import annotations

import collections
import concurrent.futures
import contextlib
import datetime
import io
import itertools
import json
import math
import random
import re
import time
from typing import Any, ClassVar

import duckdb
import numpy as np

from src.sandbox.ast_guard import ASTSecurityGuard
from src.sandbox.models import (
    ExecutionResult,
    ExecutionStatus,
)


class SandboxExecutor:
    """Executes validated code snippets inside a restricted namespace with timeout protection."""

    SAFE_BUILTINS: ClassVar[dict[str, Any]] = {
        "abs": abs,
        "all": all,
        "any": any,
        "bin": bin,
        "bool": bool,
        "dict": dict,
        "enumerate": enumerate,
        "filter": filter,
        "float": float,
        "format": format,
        "frozenset": frozenset,
        "hash": hash,
        "hex": hex,
        "int": int,
        "isinstance": isinstance,
        "issubclass": issubclass,
        "iter": iter,
        "len": len,
        "list": list,
        "map": map,
        "max": max,
        "min": min,
        "next": next,
        "oct": oct,
        "ord": ord,
        "pow": pow,
        "print": print,
        "range": range,
        "repr": repr,
        "reversed": reversed,
        "round": round,
        "set": set,
        "slice": slice,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "type": type,
        "zip": zip,
    }

    @staticmethod
    def _safe_import(
        name: str,
        globals: dict[str, Any] | None = None,
        locals: dict[str, Any] | None = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0,
    ) -> Any:
        base = name.split(".")[0]
        if base in ASTSecurityGuard.FORBIDDEN_MODULES:
            raise ImportError(f"Import of forbidden module '{name}' is strictly blocked")
        return __import__(name, globals, locals, fromlist, level)

    def __init__(self, default_timeout_sec: float = 3.0) -> None:
        self.default_timeout_sec = default_timeout_sec
        # Add safe import to builtins copy
        self.safe_builtins = dict(self.SAFE_BUILTINS)
        self.safe_builtins["__import__"] = self._safe_import

    def _create_base_namespace(self) -> dict[str, Any]:
        return {
            "__builtins__": self.safe_builtins,
            "math": math,
            "time": time,
            "random": random,
            "json": json,
            "re": re,
            "datetime": datetime,
            "collections": collections,
            "itertools": itertools,
            "duckdb": duckdb,
            "np": np,
            "numpy": np,
        }

    def execute(
        self,
        code: str,
        namespace: dict[str, Any] | None = None,
        timeout_sec: float | None = None,
    ) -> tuple[ExecutionResult, dict[str, Any]]:
        timeout = timeout_sec or self.default_timeout_sec

        # Step 1: Pre-execution AST audit
        audit = ASTSecurityGuard.audit_code(code)
        if not audit.is_safe:
            detail_msg = "; ".join(v.detail for v in audit.violations)
            return (
                ExecutionResult(
                    code=code,
                    status=ExecutionStatus.SECURITY_VIOLATION,
                    error_message=f"AST Security Violation: {detail_msg}",
                    execution_time_ms=round(audit.analysis_latency_us / 1000.0, 3),
                ),
                namespace or {},
            )

        # Step 2: Prepare namespace
        exec_ns = namespace if namespace is not None else self._create_base_namespace()
        if "__builtins__" not in exec_ns:
            exec_ns["__builtins__"] = self.safe_builtins

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        start_time = time.perf_counter()

        def _run_target() -> Any:
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                # Try compiling as single expression or exec block
                try:
                    compiled = compile(code, "<sandbox>", "eval")
                    return eval(compiled, exec_ns)
                except SyntaxError:
                    compiled = compile(code, "<sandbox>", "exec")
                    exec(compiled, exec_ns)  # noqa: S102
                    return None

        status = ExecutionStatus.SUCCESS
        err_msg: str | None = None
        ret_val: Any = None

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_run_target)
            try:
                ret_val = future.result(timeout=timeout)
            except concurrent.futures.TimeoutError:
                status = ExecutionStatus.TIMEOUT
                err_msg = f"Execution exceeded maximum timeout limit of {timeout:.1f}s"
            except Exception as e:  # noqa: BLE001
                status = ExecutionStatus.RUNTIME_ERROR
                err_msg = f"{type(e).__name__}: {e}"

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        res = ExecutionResult(
            code=code,
            status=status,
            stdout=stdout_buf.getvalue(),
            stderr=stderr_buf.getvalue(),
            execution_time_ms=round(elapsed_ms, 3),
            return_value=repr(ret_val) if ret_val is not None else None,
            error_message=err_msg,
        )

        return res, exec_ns
