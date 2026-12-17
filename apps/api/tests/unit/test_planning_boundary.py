"""Tes batas dependensi D01 berbasis allowlist untuk modul `subakti_api.planning`."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

from subakti_api.planning.contracts import DraftWriterPort

PLANNING_PKG = "subakti_api.planning"
PLANNING_DIR = Path(__file__).resolve().parents[2] / "src" / "subakti_api" / "planning"
ALLOWED_THIRD_PARTY = {"pydantic", "ortools", "langgraph", "langchain_core"}
FORBIDDEN_STDLIB = {"os", "subprocess", "socket", "http", "urllib", "sqlite3", "importlib"}


def _resolve_import_targets(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    assert isinstance(node, ast.ImportFrom)
    if node.level == 0:
        return [node.module or ""]
    pkg = PLANNING_PKG.split(".")
    base = pkg[: max(0, len(pkg) - (node.level - 1))]
    if node.module:
        return [".".join([*base, node.module])]
    return [".".join([*base, alias.name]) for alias in node.names]


def _find_violations_in_source(source: str, filename: str) -> list[str]:
    bad: list[str] = []
    tree = ast.parse(source, filename=filename)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "__import__":
                bad.append(f"{filename}: __import__")
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "__import__":
                bad.append(f"{filename}: {node.func.attr}")
            continue
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        for name in _resolve_import_targets(node):
            root = name.split(".")[0]
            if name == PLANNING_PKG or name.startswith(PLANNING_PKG + "."):
                continue
            if root == "subakti_api" or root in FORBIDDEN_STDLIB:
                bad.append(f"{filename}: {name}")
            elif root not in sys.stdlib_module_names and root not in ALLOWED_THIRD_PARTY:
                bad.append(f"{filename}: {name}")
    return bad


def test_planning_imports_follow_allowlist() -> None:
    py_files = list(PLANNING_DIR.rglob("*.py"))
    assert py_files, "Modul planning/ harus ada."

    violations: list[str] = []
    for path in py_files:
        violations.extend(_find_violations_in_source(path.read_text(encoding="utf-8"), path.name))
    assert violations == [], f"Impor di luar allowlist D01: {violations}"


def test_allowlist_catches_relative_and_forbidden_imports() -> None:
    evil_source = "\n".join(
        [
            "import os",
            "from ..services import master_service",
            "from .. import db",
            "import httpx",
            "import pydantic_settings",
            "import importlib",
            '__import__("sqlalchemy")',
        ]
    )
    violations = _find_violations_in_source(evil_source, "evil.py")
    assert len(violations) == 7, f"Seharusnya menangkap 7 pelanggaran, dapat: {violations}"


def test_draft_writer_port_only_exposes_create_draft() -> None:
    public_methods = [
        name
        for name, value in vars(DraftWriterPort).items()
        if not name.startswith("_") and callable(value)
    ]
    assert public_methods == ["create_draft"]
