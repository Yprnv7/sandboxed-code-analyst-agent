"""Tests for deterministic AST security analysis and exploit neutralization."""

import keyword

from hypothesis import given
from hypothesis import strategies as st

from src.sandbox.ast_guard import ASTSecurityGuard
from src.sandbox.models import SecurityViolationType


def test_safe_data_science_code_passes() -> None:
    code = """
import math
import numpy as np
import duckdb

data = [1, 2, 3, 4, 5]
mean_val = np.mean(data)
std_val = math.sqrt(np.var(data))
print(f"Mean: {mean_val}, Std: {std_val}")
"""
    audit = ASTSecurityGuard.audit_code(code)
    assert audit.is_safe is True
    assert len(audit.violations) == 0
    assert audit.ast_node_count > 0
    assert audit.analysis_latency_us > 0.0


def test_forbidden_imports_blocked() -> None:
    malicious_snippets = [
        "import os\nos.system('ls')",
        "import sys\nsys.exit(0)",
        "import subprocess\nsubprocess.run(['rm', '-rf', '/'])",
        "import socket\ns = socket.socket()",
        "from requests import get\nget('http://evil.com')",
        "from urllib.request import urlopen\nurlopen('http://evil.com')",
        "import shutil\nshutil.rmtree('/tmp')",
    ]

    for snippet in malicious_snippets:
        audit = ASTSecurityGuard.audit_code(snippet)
        assert audit.is_safe is False
        types = [v.violation_type for v in audit.violations]
        assert SecurityViolationType.FORBIDDEN_IMPORT in types


def test_prohibited_builtins_and_eval_blocked() -> None:
    snippets = [
        "eval('1 + 1')",
        "exec('import os')",
        "compile('x = 1', '<test>', 'exec')",
        "__import__('os')",
        "g = globals()",
        "l = locals()",
        "breakpoint()",
    ]

    for snippet in snippets:
        audit = ASTSecurityGuard.audit_code(snippet)
        assert audit.is_safe is False
        types = [v.violation_type for v in audit.violations]
        assert SecurityViolationType.FORBIDDEN_BUILTIN in types


def test_forbidden_dunder_attributes_blocked() -> None:
    snippets = [
        "().__class__.__bases__[0].__subclasses__()",
        "def foo(): pass\nfoo.__globals__['os']",
        "obj.__mro__",
        "func.__code__",
    ]

    for snippet in snippets:
        audit = ASTSecurityGuard.audit_code(snippet)
        assert audit.is_safe is False
        types = [v.violation_type for v in audit.violations]
        assert SecurityViolationType.FORBIDDEN_ATTRIBUTE in types


@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz_", min_size=1, max_size=15))
def test_hypothesis_arbitrary_safe_identifiers(var_name: str) -> None:
    # Ensure arbitrary valid variable assignments don't trigger false positives
    if not var_name.isidentifier() or keyword.iskeyword(var_name) or var_name in {"eval", "exec"}:
        return
    code = f"{var_name} = 100\nresult = {var_name} * 2"
    audit = ASTSecurityGuard.audit_code(code)
    assert audit.is_safe is True
