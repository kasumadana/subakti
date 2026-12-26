"""Unit tests for background vs inline agent run dispatch."""

from __future__ import annotations

from typing import Any

from fastapi import BackgroundTasks

from subakti_api.services import run_service


def test_dispatch_run_job_queues_background_task(monkeypatch: Any) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []
    monkeypatch.setattr(run_service.settings, "run_execution_mode", "background")
    monkeypatch.setattr(
        run_service,
        "execute_run_job",
        lambda engine, job: calls.append((engine, job)),
    )

    bg = BackgroundTasks()
    fake_engine = object()
    fake_job = {"run_id": "run_test_bg"}

    run_service.dispatch_run_job(bg, fake_engine, fake_job)  # type: ignore[arg-type]

    assert calls == []
    assert len(bg.tasks) == 1
    assert bg.tasks[0].args == (fake_engine, fake_job)


def test_dispatch_run_job_executes_inline(monkeypatch: Any) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []
    monkeypatch.setattr(run_service.settings, "run_execution_mode", "inline")
    monkeypatch.setattr(
        run_service,
        "execute_run_job",
        lambda engine, job: calls.append((engine, job)),
    )

    bg = BackgroundTasks()
    fake_engine = object()
    fake_job = {"run_id": "run_test_inline"}

    run_service.dispatch_run_job(bg, fake_engine, fake_job)  # type: ignore[arg-type]

    assert calls == [(fake_engine, fake_job)]
    assert bg.tasks == []
