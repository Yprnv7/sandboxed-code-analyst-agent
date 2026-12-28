"""Deterministic AST security analyzer for sandboxed Python execution."""

from __future__ import annotations

import ast
import time
from typing import ClassVar

from src.sandbox.models import (
    ASTAuditResult,
    SecurityViolation,
    SecurityViolationType,
)


class ASTSecurityGuard(ast.NodeVisitor):
    """Traverses Python AST to block dangerous imports, builtins, and attribute traversal."""

    FORBIDDEN_MODULES: ClassVar[set[str]] = {
        "os",
        "sys",
        "subprocess",
        "socket",
        "urllib",
        "requests",
        "httpx",
        "shutil",
        "importlib",
        "ctypes",
        "builtins",
        "posix",
        "pty",
        "multiprocessing",
        "threading",
        "signal",
        "pickle",
        "shelve",
        "dbm",
        "webbrowser",
    }

    FORBIDDEN_BUILTINS: ClassVar[set[str]] = {
        "eval",
        "exec",
        "compile",
        "__import__",
        "globals",
        "locals",
        "breakpoint",
        "input",
        "help",
        "exit",
        "quit",
    }

    FORBIDDEN_ATTRIBUTES: ClassVar[set[str]] = {
        "__subclasses__",
        "__bases__",
        "__mro__",
        "__globals__",
        "__code__",
        "__closure__",
        "__builtins__",
        "__class__",
    }

    def __init__(self) -> None:
        self.violations: list[SecurityViolation] = []
        self.node_count: int = 0

    def visit(self, node: ast.AST) -> None:
        self.node_count += 1
        super().visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            base_mod = alias.name.split(".")[0]
            if base_mod in self.FORBIDDEN_MODULES:
                self.violations.append(
                    SecurityViolation(
                        violation_type=SecurityViolationType.FORBIDDEN_IMPORT,
                        detail=f"Import of forbidden module '{alias.name}' is strictly blocked",
                        line_number=node.lineno,
                        node_name=alias.name,
                    )
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module:
            base_mod = node.module.split(".")[0]
            if base_mod in self.FORBIDDEN_MODULES:
                self.violations.append(
                    SecurityViolation(
                        violation_type=SecurityViolationType.FORBIDDEN_IMPORT,
                        detail=f"Import from forbidden module '{node.module}' is strictly blocked",
                        line_number=node.lineno,
                        node_name=node.module,
                    )
                )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        # Check direct calls like eval(...) or exec(...)
        if isinstance(node.func, ast.Name) and node.func.id in self.FORBIDDEN_BUILTINS:
            self.violations.append(
                SecurityViolation(
                    violation_type=SecurityViolationType.FORBIDDEN_BUILTIN,
                    detail=f"Call to prohibited builtin '{node.func.id}()' is strictly blocked",
                    line_number=node.lineno,
                    node_name=node.func.id,
                )
            )
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in self.FORBIDDEN_ATTRIBUTES:
            self.violations.append(
                SecurityViolation(
                    violation_type=SecurityViolationType.FORBIDDEN_ATTRIBUTE,
                    detail=f"Access to dangerous attribute '{node.attr}' is prohibited",
                    line_number=node.lineno,
                    node_name=node.attr,
                )
            )
        self.generic_visit(node)

    @classmethod
    def audit_code(cls, source_code: str) -> ASTAuditResult:
        start_time = time.perf_counter()

        try:
            tree = ast.parse(source_code)
        except (SyntaxError, ValueError, RecursionError) as e:
            elapsed_us = (time.perf_counter() - start_time) * 1_000_000.0
            return ASTAuditResult(
                is_safe=False,
                violations=[
                    SecurityViolation(
                        violation_type=SecurityViolationType.DYNAMIC_EVAL,
                        detail=f"Syntax parsing failure: {e}",
                        line_number=getattr(e, "lineno", None),
                    )
                ],
                ast_node_count=0,
                analysis_latency_us=round(elapsed_us, 2),
            )

        visitor = cls()
        try:
            visitor.visit(tree)
        except RecursionError as e:
            elapsed_us = (time.perf_counter() - start_time) * 1_000_000.0
            return ASTAuditResult(
                is_safe=False,
                violations=[
                    SecurityViolation(
                        violation_type=SecurityViolationType.DYNAMIC_EVAL,
                        detail=f"AST traversal depth exceeded: {e}",
                        line_number=None,
                    )
                ],
                ast_node_count=visitor.node_count,
                analysis_latency_us=round(elapsed_us, 2),
            )
        elapsed_us = (time.perf_counter() - start_time) * 1_000_000.0

        return ASTAuditResult(
            is_safe=len(visitor.violations) == 0,
            violations=visitor.violations,
            ast_node_count=visitor.node_count,
            analysis_latency_us=round(elapsed_us, 2),
        )
