"""Tests for isolated micro-sandbox execution, stdout capture, and timeouts."""

from src.sandbox.executor import SandboxExecutor
from src.sandbox.models import ExecutionStatus


def test_clean_execution_and_stdout() -> None:
    executor = SandboxExecutor()
    code = """
total = sum([10, 20, 30])
print(f"Total calculated: {total}")
"""
    res, ns = executor.execute(code)
    assert res.status == ExecutionStatus.SUCCESS
    assert "Total calculated: 60" in res.stdout
    assert ns["total"] == 60
    assert res.execution_time_ms > 0.0


def test_expression_evaluation_return_value() -> None:
    executor = SandboxExecutor()
    res, _ = executor.execute("math.sqrt(144)")
    assert res.status == ExecutionStatus.SUCCESS
    assert res.return_value == "12.0"


def test_security_violation_stops_execution() -> None:
    executor = SandboxExecutor()
    code = "import os\nos.system('echo pwned')"
    res, _ = executor.execute(code)
    assert res.status == ExecutionStatus.SECURITY_VIOLATION
    assert "AST Security Violation" in (res.error_message or "")


def test_timeout_enforcement() -> None:
    executor = SandboxExecutor(default_timeout_sec=0.5)
    # Busy loop that takes more than 0.5s
    code = """
import time
start = time.perf_counter()
while time.perf_counter() - start < 1.0:
    pass
"""
    res, _ = executor.execute(code)
    assert res.status == ExecutionStatus.TIMEOUT
    assert "exceeded maximum timeout" in (res.error_message or "")


def test_runtime_error_captured() -> None:
    executor = SandboxExecutor()
    code = "1 / 0"
    res, _ = executor.execute(code)
    assert res.status == ExecutionStatus.RUNTIME_ERROR
    assert "ZeroDivisionError" in (res.error_message or "")
