"""Shared lightweight parsing helpers for service layers."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)
