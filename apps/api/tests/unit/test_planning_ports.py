"""Port (Protocol) A1↔A2 berada di `ports.py`, terpisah dari tipe data murni `contracts.py`."""

from __future__ import annotations

from subakti_api.planning import contracts, ports


def test_ports_module_exposes_the_three_ports_and_draft_types() -> None:
    for name in (
        "SnapshotReaderPort",
        "DraftWriterPort",
        "CheckpointerPort",
        "DraftSubmission",
        "DraftReceipt",
    ):
        assert hasattr(ports, name), name


def test_contracts_module_holds_no_protocols() -> None:
    protocols = [
        name
        for name, value in vars(contracts).items()
        if getattr(value, "_is_protocol", False) and not name.startswith("_")
    ]
    assert protocols == []
