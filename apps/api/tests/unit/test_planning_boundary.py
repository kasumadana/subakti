"""Tes batas dependensi D01 untuk modul `subakti_api.planning`."""

import ast
from pathlib import Path

from subakti_api.planning.contracts import DraftWriterPort

FORBIDDEN_IMPORT_PREFIXES = (
    "fastapi",
    "sqlalchemy",
    "psycopg",
    "alembic",
    "subakti_api.db",
    "subakti_api.routers",
    "subakti_api.auth",
    "subakti_api.config",
    "subakti_api.main",
)


def test_planning_module_has_no_forbidden_imports() -> None:
    planning_dir = Path(__file__).resolve().parents[2] / "src" / "subakti_api" / "planning"
    py_files = list(planning_dir.rglob("*.py"))
    assert py_files, "Modul planning/ harus ada."

    for path in py_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(FORBIDDEN_IMPORT_PREFIXES), (
                        f"{path.name} mengimpor modul terlarang: {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(FORBIDDEN_IMPORT_PREFIXES), (
                    f"{path.name} mengimpor modul terlarang: {node.module}"
                )


def test_draft_writer_port_only_exposes_create_draft() -> None:
    public_methods = [
        name
        for name, value in vars(DraftWriterPort).items()
        if not name.startswith("_") and callable(value)
    ]
    assert public_methods == ["create_draft"]
