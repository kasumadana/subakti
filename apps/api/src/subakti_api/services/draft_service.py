"""Draft revisions, validator re-check, approval, gate readiness, and atomic publish (BE-04)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from subakti_api.auth.dependencies import (
    ensure_coordinator,
    ensure_corridor_access,
    ensure_gate_access,
)
from subakti_api.errors import ApiError
from subakti_api.planning.contracts import (
    Allocation,
    FrozenSnapshot,
    GateSlotState,
)
from subakti_api.planning.contracts import candidate_hash as compute_candidate_hash
from subakti_api.planning.metrics import compare_impact
from subakti_api.planning.tools import BASELINE_REF
from subakti_api.planning.validator import validate as validate_plan
from subakti_api.schemas.auth import SessionMode, UserRole
from subakti_api.schemas.common import ViolationCode, ViolationItem
from subakti_api.schemas.runs import (
    AllocationItemOut,
    ApproveDraftRequest,
    CreateRunRequest,
    DraftDetailResponse,
    GateReadinessItemOut,
    GateReadinessRequest,
    GateReadinessResponse,
    PatchDraftRequest,
    RejectDraftRequest,
)
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.idempotency import (
    compute_request_hash,
    lookup_idempotency_record,
    store_idempotency_record,
)
from subakti_api.services.run_service import (
    _append_run_event,
    create_run_record,
    resume_graph_decision,
)


def _norm_utc_key(dt: datetime) -> datetime:
    return dt.astimezone(UTC).replace(microsecond=0)


def _write_audit(
    db: Session,
    *,
    corridor_id: str,
    session: AuthenticatedSession,
    action: str,
    target_type: str,
    target_id: str,
    before_ref: dict[str, Any] | None,
    after_ref: dict[str, Any] | None,
    outcome: str,
    correlation_id: str,
) -> None:
    db.execute(
        text(
            """
            INSERT INTO audit_events (
                id, corridor_id, mode, isolation_session_id, actor_id, actor_role,
                action, target_type, target_id, before_ref, after_ref, outcome, correlation_id
            )
            VALUES (
                :id, :corridor_id, :mode, :isolation_session_id, :actor_id, :actor_role,
                :action, :target_type, :target_id,
                CAST(:before_ref AS jsonb), CAST(:after_ref AS jsonb),
                :outcome, :correlation_id
            )
            """
        ),
        {
            "id": f"aud_{uuid4().hex[:16]}",
            "corridor_id": corridor_id,
            "mode": session.mode.value,
            "isolation_session_id": session.isolation_session_id,
            "actor_id": session.user_id,
            "actor_role": session.role.value,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "before_ref": json.dumps(before_ref) if before_ref is not None else None,
            "after_ref": json.dumps(after_ref) if after_ref is not None else None,
            "outcome": outcome,
            "correlation_id": correlation_id,
        },
    )


def _load_scoped_version(
    db: Session,
    *,
    version_id: str,
    session: AuthenticatedSession,
    for_update: bool = False,
) -> dict[str, Any]:
    lock_sql = "FOR UPDATE" if for_update else ""
    row = (
        db.execute(
            text(
                f"""
                SELECT id, corridor_id, run_id, draft_key, version_number, current_revision,
                       mode, isolation_session_id, status, approved_revision,
                       approved_candidate_hash, approved_by, approved_at, finalized_at,
                       superseded_by_version_id, created_at
                FROM schedule_versions
                WHERE id = :version_id
                {lock_sql}
                """
            ),
            {"version_id": version_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise ApiError(
            status_code=404,
            code="DRAFT_NOT_FOUND",
            message="Versi jadwal tidak ditemukan.",
        )
    ensure_corridor_access(str(row["corridor_id"]), session)
    if (
        str(row["mode"]) != session.mode.value
        or str(row["isolation_session_id"]) != session.isolation_session_id
    ):
        raise ApiError(
            status_code=404,
            code="DRAFT_NOT_FOUND",
            message="Versi jadwal tidak ditemukan.",
        )
    return dict(row)


def _build_draft_detail(db: Session, *, version_row: dict[str, Any]) -> DraftDetailResponse:
    version_id = str(version_row["id"])
    revision = int(version_row["current_revision"])
    rev_row = (
        db.execute(
            text(
                """
                SELECT input_snapshot_hash, solver_status, candidate_hash, validation_status,
                       validator_version, violations_json, impact_metrics_json, rationales_json
                FROM schedule_revisions
                WHERE version_id = :version_id AND revision = :revision
                """
            ),
            {"version_id": version_id, "revision": revision},
        )
        .mappings()
        .first()
    )
    if rev_row is None:
        raise ApiError(
            status_code=500,
            code="REVISION_MISSING",
            message="Revisi jadwal tidak ditemukan.",
        )

    alloc_rows = (
        db.execute(
            text(
                """
                SELECT kind, gate_id, slot_start, opening_pct, is_locked, locked_by
                FROM schedule_allocations
                WHERE version_id = :version_id AND revision = :revision
                ORDER BY kind ASC, slot_start ASC, gate_id ASC
                """
            ),
            {"version_id": version_id, "revision": revision},
        )
        .mappings()
        .all()
    )
    proposed = [
        AllocationItemOut(
            kind=str(r["kind"]),
            gateId=str(r["gate_id"]),
            slotStart=r["slot_start"],
            openingPct=int(r["opening_pct"]),
            isLocked=bool(r["is_locked"]),
            lockedBy=r["locked_by"],
        )
        for r in alloc_rows
        if r["kind"] == "PROPOSED"
    ]
    baseline = [
        AllocationItemOut(
            kind=str(r["kind"]),
            gateId=str(r["gate_id"]),
            slotStart=r["slot_start"],
            openingPct=int(r["opening_pct"]),
            isLocked=bool(r["is_locked"]),
            lockedBy=r["locked_by"],
        )
        for r in alloc_rows
        if r["kind"] == "BASELINE"
    ]

    readiness_rows = (
        db.execute(
            text(
                """
                SELECT id, gate_id, state, reported_by, issue_type, note, reported_at, is_effective
                FROM gate_readiness
                WHERE version_id = :version_id AND is_effective = true
                ORDER BY gate_id ASC
                """
            ),
            {"version_id": version_id},
        )
        .mappings()
        .all()
    )
    readiness = [
        GateReadinessItemOut(
            id=str(r["id"]),
            gateId=str(r["gate_id"]),
            state=r["state"],
            reportedBy=r["reported_by"],
            issueType=r["issue_type"],
            note=r["note"],
            reportedAt=r["reported_at"],
            isEffective=bool(r["is_effective"]),
        )
        for r in readiness_rows
    ]

    return DraftDetailResponse(
        versionId=version_id,
        corridorId=str(version_row["corridor_id"]),
        runId=version_row["run_id"],
        versionNumber=int(version_row["version_number"]),
        currentRevision=revision,
        mode=SessionMode(version_row["mode"]),
        planStatus=str(version_row["status"]),
        validationStatus=str(rev_row["validation_status"]),
        solverStatus=str(rev_row["solver_status"]),
        inputSnapshotHash=str(rev_row["input_snapshot_hash"]),
        candidateHash=str(rev_row["candidate_hash"]),
        validatorVersion=str(rev_row["validator_version"]),
        allocations=proposed,
        baselineAllocations=baseline,
        violations=list(rev_row["violations_json"] or []),
        impactMetrics=rev_row["impact_metrics_json"],
        rationales=list(rev_row["rationales_json"] or []),
        readiness=readiness,
        approvedRevision=version_row["approved_revision"],
        approvedCandidateHash=version_row["approved_candidate_hash"],
        approvedBy=version_row["approved_by"],
        approvedAt=version_row["approved_at"],
        finalizedAt=version_row["finalized_at"],
        supersededByVersionId=version_row["superseded_by_version_id"],
        createdAt=version_row["created_at"],
    )


def _build_draft_details_batch(
    db: Session,
    *,
    version_rows: list[dict[str, Any]],
) -> list[DraftDetailResponse]:
    if not version_rows:
        return []

    version_ids = [str(v["id"]) for v in version_rows]
    target_revs = {str(v["id"]): int(v["current_revision"]) for v in version_rows}

    rev_rows = (
        db.execute(
            text(
                """
                SELECT version_id, revision, input_snapshot_hash, solver_status, candidate_hash,
                       validation_status, validator_version, violations_json,
                       impact_metrics_json, rationales_json
                FROM schedule_revisions
                WHERE version_id = ANY(:version_ids)
                """
            ),
            {"version_ids": version_ids},
        )
        .mappings()
        .all()
    )
    rev_by_version: dict[str, dict[str, Any]] = {}
    for rr in rev_rows:
        vid = str(rr["version_id"])
        if int(rr["revision"]) == target_revs.get(vid):
            rev_by_version[vid] = dict(rr)

    alloc_rows = (
        db.execute(
            text(
                """
                SELECT version_id, revision, kind, gate_id, slot_start,
                       opening_pct, is_locked, locked_by
                FROM schedule_allocations
                WHERE version_id = ANY(:version_ids)
                ORDER BY version_id ASC, kind ASC, slot_start ASC, gate_id ASC
                """
            ),
            {"version_ids": version_ids},
        )
        .mappings()
        .all()
    )
    proposed_by_version: dict[str, list[AllocationItemOut]] = {}
    baseline_by_version: dict[str, list[AllocationItemOut]] = {}
    for ar in alloc_rows:
        vid = str(ar["version_id"])
        if int(ar["revision"]) != target_revs.get(vid):
            continue
        item = AllocationItemOut(
            kind=str(ar["kind"]),
            gateId=str(ar["gate_id"]),
            slotStart=ar["slot_start"],
            openingPct=int(ar["opening_pct"]),
            isLocked=bool(ar["is_locked"]),
            lockedBy=ar["locked_by"],
        )
        if ar["kind"] == "PROPOSED":
            proposed_by_version.setdefault(vid, []).append(item)
        elif ar["kind"] == "BASELINE":
            baseline_by_version.setdefault(vid, []).append(item)

    readiness_rows = (
        db.execute(
            text(
                """
                SELECT version_id, id, gate_id, state, reported_by,
                       issue_type, note, reported_at, is_effective
                FROM gate_readiness
                WHERE version_id = ANY(:version_ids) AND is_effective = true
                ORDER BY version_id ASC, gate_id ASC
                """
            ),
            {"version_ids": version_ids},
        )
        .mappings()
        .all()
    )
    readiness_by_version: dict[str, list[GateReadinessItemOut]] = {}
    for rd in readiness_rows:
        readiness_by_version.setdefault(str(rd["version_id"]), []).append(
            GateReadinessItemOut(
                id=str(rd["id"]),
                gateId=str(rd["gate_id"]),
                state=rd["state"],
                reportedBy=rd["reported_by"],
                issueType=rd["issue_type"],
                note=rd["note"],
                reportedAt=rd["reported_at"],
                isEffective=bool(rd["is_effective"]),
            )
        )

    out: list[DraftDetailResponse] = []
    for version_row in version_rows:
        vid = str(version_row["id"])
        rev_row = rev_by_version.get(vid)
        if rev_row is None:
            raise ApiError(
                status_code=500,
                code="REVISION_MISSING",
                message="Revisi jadwal tidak ditemukan.",
            )
        out.append(
            DraftDetailResponse(
                versionId=vid,
                corridorId=str(version_row["corridor_id"]),
                runId=version_row["run_id"],
                versionNumber=int(version_row["version_number"]),
                currentRevision=int(version_row["current_revision"]),
                mode=SessionMode(version_row["mode"]),
                planStatus=str(version_row["status"]),
                validationStatus=str(rev_row["validation_status"]),
                solverStatus=str(rev_row["solver_status"]),
                inputSnapshotHash=str(rev_row["input_snapshot_hash"]),
                candidateHash=str(rev_row["candidate_hash"]),
                validatorVersion=str(rev_row["validator_version"]),
                allocations=proposed_by_version.get(vid, []),
                baselineAllocations=baseline_by_version.get(vid, []),
                violations=list(rev_row["violations_json"] or []),
                impactMetrics=rev_row["impact_metrics_json"],
                rationales=list(rev_row["rationales_json"] or []),
                readiness=readiness_by_version.get(vid, []),
                approvedRevision=version_row["approved_revision"],
                approvedCandidateHash=version_row["approved_candidate_hash"],
                approvedBy=version_row["approved_by"],
                approvedAt=version_row["approved_at"],
                finalizedAt=version_row["finalized_at"],
                supersededByVersionId=version_row["superseded_by_version_id"],
                createdAt=version_row["created_at"],
            )
        )
    return out


def list_drafts(
    db: Session,
    *,
    session: AuthenticatedSession,
    corridor_id: str | None = None,
    limit: int = 20,
) -> list[DraftDetailResponse]:
    params: dict[str, Any] = {
        "mode": session.mode.value,
        "isolation_session_id": session.isolation_session_id,
        "allowed_ids": list(session.allowed_corridor_ids),
        "limit": limit,
    }
    clause = ""
    if corridor_id is not None:
        ensure_corridor_access(corridor_id, session)
        clause = "AND corridor_id = :corridor_id"
        params["corridor_id"] = corridor_id

    rows = (
        db.execute(
            text(
                f"""
                SELECT id, corridor_id, run_id, draft_key, version_number, current_revision,
                       mode, isolation_session_id, status, approved_revision,
                       approved_candidate_hash, approved_by, approved_at, finalized_at,
                       superseded_by_version_id, created_at
                FROM schedule_versions
                WHERE mode = :mode
                  AND isolation_session_id = :isolation_session_id
                  AND corridor_id = ANY(:allowed_ids)
                  {clause}
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            params,
        )
        .mappings()
        .all()
    )
    return _build_draft_details_batch(db, version_rows=[dict(r) for r in rows])


def get_draft_detail(
    db: Session,
    *,
    version_id: str,
    session: AuthenticatedSession,
) -> DraftDetailResponse:
    row = _load_scoped_version(db, version_id=version_id, session=session, for_update=False)
    return _build_draft_detail(db, version_row=row)


def patch_draft(
    db: Session,
    *,
    version_id: str,
    req: PatchDraftRequest,
    session: AuthenticatedSession,
    correlation_id: str,
) -> DraftDetailResponse:
    row = _load_scoped_version(db, version_id=version_id, session=session, for_update=True)
    corridor_id = str(row["corridor_id"])
    ensure_coordinator(corridor_id, session)

    if row["status"] != "DRAFT":
        raise ApiError(
            status_code=409,
            code="DRAFT_NOT_EDITABLE",
            message=f"Versi jadwal berstatus {row['status']} tidak dapat diubah.",
            current_revision=int(row["current_revision"]),
        )
    current_rev = int(row["current_revision"])
    if current_rev != req.expected_revision:
        raise ApiError(
            status_code=409,
            code="REVISION_CONFLICT",
            message="Rencana berubah. Muat revisi terbaru sebelum melanjutkan.",
            current_revision=current_rev,
        )

    run_id = row["run_id"]
    raw_snapshot = (
        db.execute(
            text("SELECT frozen_snapshot_json FROM agent_runs WHERE id = :run_id"),
            {"run_id": run_id},
        ).scalar_one_or_none()
        if run_id
        else None
    )
    if not raw_snapshot:
        raise ApiError(
            status_code=422,
            code="VALIDATION_FAILED",
            message="Frozen snapshot tidak tersedia untuk validasi ulang.",
        )
    snapshot = FrozenSnapshot.model_validate(raw_snapshot)
    slot_index_by_utc = {_norm_utc_key(s): idx for idx, s in enumerate(snapshot.slot_starts)}
    gate_ids = {g.id for g in snapshot.gates}

    prev_rev_row = (
        db.execute(
            text(
                """
                SELECT input_snapshot_hash, solver_status, metric_definition_version,
                       baseline_ref, rationales_json
                FROM schedule_revisions
                WHERE version_id = :version_id AND revision = :revision
                """
            ),
            {"version_id": version_id, "revision": current_rev},
        )
        .mappings()
        .first()
    )
    assert prev_rev_row is not None

    alloc_rows = (
        db.execute(
            text(
                """
                SELECT kind, gate_id, slot_start, opening_pct, is_locked, locked_by
                FROM schedule_allocations
                WHERE version_id = :version_id AND revision = :revision
                """
            ),
            {"version_id": version_id, "revision": current_rev},
        )
        .mappings()
        .all()
    )

    proposed_map: dict[tuple[str, datetime], Allocation] = {}
    locked_by_map: dict[tuple[str, datetime], str | None] = {}
    baseline_allocs: list[Allocation] = []
    for r in alloc_rows:
        alloc = Allocation(
            kind=r["kind"],
            gate_id=str(r["gate_id"]),
            slot_start=r["slot_start"],
            opening_pct=int(r["opening_pct"]),
            is_locked=bool(r["is_locked"]),
        )
        if alloc.kind == "PROPOSED":
            key = (alloc.gate_id, _norm_utc_key(alloc.slot_start))
            proposed_map[key] = alloc
            locked_by_map[key] = r["locked_by"]
        elif alloc.kind == "BASELINE":
            baseline_allocs.append(alloc)

    state_map: dict[tuple[str, int], GateSlotState] = {
        (s.gate_id, s.slot_index): s for s in snapshot.gate_states
    }
    # Hydrate all locks persisted in the current revision so patching another slot
    # never triggers LOCK_FLAG_MISMATCH against previously locked allocations.
    for (gid, norm_slot), alloc in proposed_map.items():
        s_idx = slot_index_by_utc.get(norm_slot)
        if s_idx is not None and (gid, s_idx) in state_map:
            state_map[(gid, s_idx)] = state_map[(gid, s_idx)].model_copy(
                update={"lock": alloc.opening_pct if alloc.is_locked else None}
            )

    seen_change_keys: set[tuple[str, datetime]] = set()
    for change in req.changes:
        if change.gate_id not in gate_ids:
            raise ApiError(
                status_code=422,
                code="VALIDATION_ERROR",
                message=f"Pintu '{change.gate_id}' tidak dikenal pada koridor ini.",
            )
        norm_slot = _norm_utc_key(change.slot_start)
        if norm_slot not in slot_index_by_utc:
            raise ApiError(
                status_code=422,
                code="VALIDATION_ERROR",
                message=f"Slot '{change.slot_start.isoformat()}' di luar horizon rencana.",
            )
        key = (change.gate_id, norm_slot)
        if key in seen_change_keys:
            raise ApiError(
                status_code=422,
                code="VALIDATION_ERROR",
                message=(
                    f"Perubahan ganda untuk pintu '{change.gate_id}' "
                    f"pada slot '{change.slot_start.isoformat()}'."
                ),
            )
        seen_change_keys.add(key)
        existing_alloc = proposed_map.get(key)
        slot_idx = slot_index_by_utc[norm_slot]
        prev_state = state_map.get((change.gate_id, slot_idx))
        new_is_locked = (
            change.is_locked
            if change.is_locked is not None
            else (existing_alloc.is_locked if existing_alloc else False)
        )
        proposed_map[key] = Allocation(
            kind="PROPOSED",
            gate_id=change.gate_id,
            slot_start=snapshot.slot_starts[slot_idx],
            opening_pct=change.opening_pct,
            is_locked=new_is_locked,
        )
        if new_is_locked:
            locked_by_map[key] = session.user_id
        else:
            locked_by_map[key] = None
        if prev_state is not None:
            state_map[(change.gate_id, slot_idx)] = prev_state.model_copy(
                update={"lock": change.opening_pct if new_is_locked else None}
            )

    updated_snapshot = snapshot.model_copy(update={"gate_states": tuple(state_map.values())})
    new_proposed = tuple(proposed_map.values())
    validation = validate_plan(updated_snapshot, new_proposed)
    dump = {"mode": "json", "by_alias": True}
    violations_json = [v.model_dump(**dump) for v in validation.violations]
    impact_json: dict[str, Any] | None = None
    if validation.status == "VALID" and baseline_allocs:
        impact = compare_impact(
            updated_snapshot,
            tuple(baseline_allocs),
            updated_snapshot,
            new_proposed,
            baseline_ref=str(prev_rev_row["baseline_ref"] or BASELINE_REF),
        )
        impact_json = impact.model_dump(**dump)

    new_rev = current_rev + 1
    new_candidate_hash = compute_candidate_hash(new_proposed)
    db.execute(
        text(
            """
            INSERT INTO schedule_revisions (
                version_id, revision, input_snapshot_hash, solver_status, candidate_hash,
                validation_status, validator_version, violations_json, impact_metrics_json,
                metric_definition_version, baseline_ref, rationales_json, created_by
            )
            VALUES (
                :version_id, :revision, :input_snapshot_hash, :solver_status, :candidate_hash,
                :validation_status, :validator_version,
                CAST(:violations_json AS jsonb), CAST(:impact_metrics_json AS jsonb),
                :metric_definition_version, :baseline_ref,
                CAST(:rationales_json AS jsonb), :created_by
            )
            """
        ),
        {
            "version_id": version_id,
            "revision": new_rev,
            "input_snapshot_hash": prev_rev_row["input_snapshot_hash"],
            "solver_status": prev_rev_row["solver_status"],
            "candidate_hash": new_candidate_hash,
            "validation_status": validation.status,
            "validator_version": validation.validator_version,
            "violations_json": json.dumps(violations_json),
            "impact_metrics_json": json.dumps(impact_json) if impact_json is not None else None,
            "metric_definition_version": prev_rev_row["metric_definition_version"],
            "baseline_ref": prev_rev_row["baseline_ref"],
            "rationales_json": json.dumps(list(prev_rev_row["rationales_json"] or [])),
            "created_by": session.user_id,
        },
    )

    for alloc in new_proposed:
        key = (alloc.gate_id, _norm_utc_key(alloc.slot_start))
        db.execute(
            text(
                """
                INSERT INTO schedule_allocations (
                    version_id, revision, kind, gate_id, slot_start, opening_pct,
                    is_locked, locked_by
                )
                VALUES (
                    :version_id, :revision, 'PROPOSED', :gate_id, :slot_start, :opening_pct,
                    :is_locked, :locked_by
                )
                """
            ),
            {
                "version_id": version_id,
                "revision": new_rev,
                "gate_id": alloc.gate_id,
                "slot_start": alloc.slot_start,
                "opening_pct": alloc.opening_pct,
                "is_locked": alloc.is_locked,
                "locked_by": locked_by_map.get(key),
            },
        )
    for alloc in baseline_allocs:
        db.execute(
            text(
                """
                INSERT INTO schedule_allocations (
                    version_id, revision, kind, gate_id, slot_start, opening_pct,
                    is_locked, locked_by
                )
                VALUES (
                    :version_id, :revision, 'BASELINE', :gate_id, :slot_start, :opening_pct,
                    false, NULL
                )
                """
            ),
            {
                "version_id": version_id,
                "revision": new_rev,
                "gate_id": alloc.gate_id,
                "slot_start": alloc.slot_start,
                "opening_pct": alloc.opening_pct,
            },
        )

    db.execute(
        text("UPDATE schedule_versions SET current_revision = :rev WHERE id = :version_id"),
        {"rev": new_rev, "version_id": version_id},
    )
    _write_audit(
        db,
        corridor_id=corridor_id,
        session=session,
        action="DRAFT_PATCHED",
        target_type="schedule_version",
        target_id=version_id,
        before_ref={"revision": current_rev},
        after_ref={
            "revision": new_rev,
            "validationStatus": validation.status,
            "candidateHash": new_candidate_hash,
            "changeCount": len(req.changes),
        },
        outcome="ALLOWED",
        correlation_id=correlation_id,
    )
    db.commit()

    refreshed = _load_scoped_version(db, version_id=version_id, session=session)
    return _build_draft_detail(db, version_row=refreshed)


def _compute_approval_payload_hash(
    *,
    version_id: str,
    expected_revision: int,
    candidate_hash: str,
) -> str:
    payload = {
        "versionId": version_id,
        "expectedRevision": expected_revision,
        "candidateHash": candidate_hash,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _to_violation_items(
    raw_violations: list[dict[str, Any]] | None,
    *,
    corridor_id: str,
    checked_revision: int,
    input_snapshot_hash: str,
) -> list[ViolationItem]:
    items: list[ViolationItem] = []
    valid_codes = {c.value for c in ViolationCode}
    for raw in raw_violations or []:
        if not isinstance(raw, dict):
            continue
        raw_code = str(raw.get("code") or "")
        if raw_code not in valid_codes:
            continue
        parcel_id = raw.get("parcelId")
        gate_id = raw.get("gateId")
        zone_id = raw.get("zoneId")
        if parcel_id:
            obj_type, obj_id = "PARCEL", str(parcel_id)
        elif gate_id:
            obj_type, obj_id = "GATE", str(gate_id)
        elif zone_id:
            obj_type, obj_id = "ZONE", str(zone_id)
        else:
            obj_type, obj_id = "CORRIDOR", corridor_id

        raw_val = raw.get("value")
        raw_thr = raw.get("threshold")
        try:
            val_num = float(raw_val) if raw_val is not None else None
        except (TypeError, ValueError):
            val_num = None
        try:
            thr_num = float(raw_thr) if raw_thr is not None else None
        except (TypeError, ValueError):
            thr_num = None

        items.append(
            ViolationItem(
                code=ViolationCode(raw_code),
                objectType=obj_type,
                objectId=obj_id,
                slotStart=str(raw["slotStart"]) if raw.get("slotStart") is not None else None,
                value=val_num,
                threshold=thr_num,
                unit=str(raw["unit"]) if raw.get("unit") is not None else None,
                checkedRevision=checked_revision,
                inputSnapshotHash=input_snapshot_hash,
            )
        )
    return items


def _snapshot_blocked_gate_ids(db: Session, *, run_id: str | None) -> set[str]:
    if not run_id:
        return set()
    raw_snapshot = db.execute(
        text("SELECT frozen_snapshot_json FROM agent_runs WHERE id = :run_id"),
        {"run_id": run_id},
    ).scalar_one_or_none()
    if not isinstance(raw_snapshot, dict):
        return set()
    states = raw_snapshot.get("gateStates") or raw_snapshot.get("gate_states") or []
    blocked: set[str] = set()
    for s in states:
        if not isinstance(s, dict):
            continue
        if s.get("blocked"):
            gid = s.get("gateId") or s.get("gate_id")
            if gid:
                blocked.add(str(gid))
    return blocked


def approve_draft(
    db: Session,
    *,
    version_id: str,
    req: ApproveDraftRequest,
    session: AuthenticatedSession,
    correlation_id: str,
) -> DraftDetailResponse:
    row = _load_scoped_version(db, version_id=version_id, session=session, for_update=True)
    corridor_id = str(row["corridor_id"])
    ensure_coordinator(corridor_id, session)

    approval_payload_hash = (
        _compute_approval_payload_hash(
            version_id=version_id,
            expected_revision=req.expected_revision,
            candidate_hash=req.candidate_hash,
        )
        if req.idempotency_key
        else None
    )
    if req.idempotency_key and approval_payload_hash is not None:
        existing_idem = (
            db.execute(
                text(
                    """
                    SELECT id, approval_payload_hash
                    FROM schedule_versions
                    WHERE corridor_id = :corridor_id
                      AND mode = :mode
                      AND isolation_session_id = :isolation_session_id
                      AND approval_idempotency_key = :idem_key
                    LIMIT 1
                    """
                ),
                {
                    "corridor_id": corridor_id,
                    "mode": session.mode.value,
                    "isolation_session_id": session.isolation_session_id,
                    "idem_key": req.idempotency_key,
                },
            )
            .mappings()
            .first()
        )
        if existing_idem is not None:
            if (
                str(existing_idem["id"]) == version_id
                and existing_idem["approval_payload_hash"] == approval_payload_hash
            ):
                return _build_draft_detail(db, version_row=row)
            raise ApiError(
                status_code=409,
                code="IDEMPOTENCY_PAYLOAD_MISMATCH",
                message="idempotencyKey sudah dipakai untuk persetujuan dengan isi berbeda.",
                current_revision=int(row["current_revision"]),
            )

    # Idempotent replay if already approved/final with matching revision and hash.
    if row["status"] in ("APPROVED_PENDING_READINESS", "FINAL"):
        if (
            row["approved_revision"] == req.expected_revision
            and row["approved_candidate_hash"] == req.candidate_hash
        ):
            return _build_draft_detail(db, version_row=row)
        raise ApiError(
            status_code=409,
            code="REVISION_CONFLICT",
            message="Versi jadwal sudah disetujui dengan revisi berbeda.",
            current_revision=int(row["current_revision"]),
        )

    current_rev = int(row["current_revision"])
    if row["status"] != "DRAFT" or current_rev != req.expected_revision:
        raise ApiError(
            status_code=409,
            code="REVISION_CONFLICT",
            message="Rencana berubah. Muat revisi terbaru sebelum menyetujui.",
            current_revision=current_rev,
        )

    rev_row = (
        db.execute(
            text(
                """
                SELECT input_snapshot_hash, validation_status, candidate_hash, violations_json
                FROM schedule_revisions
                WHERE version_id = :version_id AND revision = :revision
                """
            ),
            {"version_id": version_id, "revision": req.expected_revision},
        )
        .mappings()
        .first()
    )
    if rev_row is None or str(rev_row["candidate_hash"]) != req.candidate_hash:
        raise ApiError(
            status_code=409,
            code="REVISION_CONFLICT",
            message="Hash kandidat tidak cocok dengan revisi aktif.",
            current_revision=current_rev,
        )
    if rev_row["validation_status"] != "VALID":
        violation_items = _to_violation_items(
            rev_row["violations_json"],
            corridor_id=corridor_id,
            checked_revision=req.expected_revision,
            input_snapshot_hash=str(rev_row["input_snapshot_hash"]),
        )
        raise ApiError(
            status_code=422,
            code="VALIDATION_FAILED",
            message="Hanya revisi berstatus VALID yang boleh disetujui.",
            current_revision=current_rev,
            violations=violation_items,
        )

    gate_rows = (
        db.execute(
            text(
                """
                SELECT id
                FROM gates
                WHERE corridor_id = :corridor_id AND condition <> 'BLOCKED'
                ORDER BY id ASC
                """
            ),
            {"corridor_id": corridor_id},
        )
        .scalars()
        .all()
    )
    blocked_in_snapshot = _snapshot_blocked_gate_ids(db, run_id=row["run_id"])
    gate_rows = [g for g in gate_rows if str(g) not in blocked_in_snapshot]
    if not gate_rows:
        raise ApiError(
            status_code=422,
            code="VALIDATION_FAILED",
            message="Tidak ada pintu air aktif untuk konfirmasi kesiapan.",
            current_revision=current_rev,
        )

    now_utc = datetime.now(UTC)

    def _update_approved_version() -> None:
        db.execute(
            text(
                """
                UPDATE schedule_versions
                   SET status = 'APPROVED_PENDING_READINESS',
                       approved_revision = :rev,
                       approved_candidate_hash = :hash,
                       approved_by = :actor,
                       approved_at = :now,
                       approval_idempotency_key = :idem_key,
                       approval_payload_hash = :idem_hash
                 WHERE id = :version_id
                """
            ),
            {
                "version_id": version_id,
                "rev": req.expected_revision,
                "hash": req.candidate_hash,
                "actor": session.user_id,
                "now": now_utc,
                "idem_key": req.idempotency_key,
                "idem_hash": approval_payload_hash,
            },
        )

    if req.idempotency_key and approval_payload_hash is not None:
        try:
            with db.begin_nested():
                _update_approved_version()
        except IntegrityError:
            existing_idem = (
                db.execute(
                    text(
                        """
                        SELECT id, approval_payload_hash
                        FROM schedule_versions
                        WHERE corridor_id = :corridor_id
                          AND mode = :mode
                          AND isolation_session_id = :isolation_session_id
                          AND approval_idempotency_key = :idem_key
                        LIMIT 1
                        """
                    ),
                    {
                        "corridor_id": corridor_id,
                        "mode": session.mode.value,
                        "isolation_session_id": session.isolation_session_id,
                        "idem_key": req.idempotency_key,
                    },
                )
                .mappings()
                .first()
            )
            if (
                existing_idem is not None
                and str(existing_idem["id"]) == version_id
                and existing_idem["approval_payload_hash"] == approval_payload_hash
            ):
                return _build_draft_detail(db, version_row=row)
            raise ApiError(
                status_code=409,
                code="IDEMPOTENCY_PAYLOAD_MISMATCH",
                message="idempotencyKey sudah dipakai untuk persetujuan dengan isi berbeda.",
                current_revision=int(row["current_revision"]),
            ) from None
    else:
        _update_approved_version()

    db.execute(
        text(
            """
            INSERT INTO schedule_allocations (
                version_id, revision, kind, gate_id, slot_start, opening_pct,
                is_locked, locked_by
            )
            SELECT version_id, revision, 'APPROVED', gate_id, slot_start, opening_pct,
                   is_locked, locked_by
            FROM schedule_allocations
            WHERE version_id = :version_id
              AND revision = :rev
              AND kind = 'PROPOSED'
            ON CONFLICT DO NOTHING
            """
        ),
        {"version_id": version_id, "rev": req.expected_revision},
    )

    for gate_id in gate_rows:
        db.execute(
            text(
                """
                INSERT INTO gate_readiness (
                    id, version_id, approved_revision, gate_id, state, is_effective
                )
                VALUES (:id, :version_id, :rev, :gate_id, 'PENDING', true)
                """
            ),
            {
                "id": f"rd_{uuid4().hex[:16]}",
                "version_id": version_id,
                "rev": req.expected_revision,
                "gate_id": str(gate_id),
            },
        )

    _write_audit(
        db,
        corridor_id=corridor_id,
        session=session,
        action="DRAFT_APPROVED",
        target_type="schedule_version",
        target_id=version_id,
        before_ref={"status": "DRAFT", "revision": current_rev},
        after_ref={
            "status": "APPROVED_PENDING_READINESS",
            "approvedRevision": req.expected_revision,
            "approvedCandidateHash": req.candidate_hash,
            "requiredGates": [str(g) for g in gate_rows],
        },
        outcome="ALLOWED",
        correlation_id=correlation_id,
    )
    db.commit()

    resume_graph_decision(db, run_id=row["run_id"], version_id=version_id, kind="APPROVE")
    refreshed = _load_scoped_version(db, version_id=version_id, session=session)
    return _build_draft_detail(db, version_row=refreshed)


def reject_draft(
    db: Session,
    *,
    version_id: str,
    req: RejectDraftRequest,
    session: AuthenticatedSession,
    correlation_id: str,
) -> DraftDetailResponse:
    row = _load_scoped_version(db, version_id=version_id, session=session, for_update=True)
    corridor_id = str(row["corridor_id"])
    ensure_coordinator(corridor_id, session)

    current_rev = int(row["current_revision"])
    if row["status"] != "DRAFT" or current_rev != req.expected_revision:
        raise ApiError(
            status_code=409,
            code="REVISION_CONFLICT",
            message="Rencana berubah atau tidak lagi berstatus DRAFT.",
            current_revision=current_rev,
        )

    db.execute(
        text(
            """
            UPDATE schedule_versions
               SET status = 'REJECTED',
                   approved_revision = NULL,
                   approved_candidate_hash = NULL
             WHERE id = :version_id
            """
        ),
        {"version_id": version_id},
    )
    _write_audit(
        db,
        corridor_id=corridor_id,
        session=session,
        action="DRAFT_REJECTED",
        target_type="schedule_version",
        target_id=version_id,
        before_ref={"status": "DRAFT", "revision": current_rev},
        after_ref={"status": "REJECTED", "reason": req.reason},
        outcome="ALLOWED",
        correlation_id=correlation_id,
    )
    db.commit()

    resume_graph_decision(db, run_id=row["run_id"], version_id=version_id, kind="REJECT")
    refreshed = _load_scoped_version(db, version_id=version_id, session=session)
    return _build_draft_detail(db, version_row=refreshed)


def _build_public_projection(
    db: Session,
    *,
    corridor_id: str,
    version_row: dict[str, Any],
    published_at: datetime,
) -> dict[str, Any]:
    corridor = (
        db.execute(
            text("SELECT name, public_slug, timezone FROM corridors WHERE id = :id"),
            {"id": corridor_id},
        )
        .mappings()
        .one()
    )
    alloc_rows = (
        db.execute(
            text(
                """
                SELECT gate_id, slot_start, opening_pct
                FROM schedule_allocations
                WHERE version_id = :version_id
                  AND revision = :revision
                  AND kind = 'APPROVED'
                ORDER BY slot_start ASC, gate_id ASC
                """
            ),
            {
                "version_id": version_row["id"],
                "revision": version_row["approved_revision"],
            },
        )
        .mappings()
        .all()
    )
    corridor_tz = ZoneInfo(str(corridor["timezone"]))
    by_slot: dict[datetime, dict[str, int]] = {}
    for r in alloc_rows:
        slot_local = r["slot_start"].astimezone(corridor_tz)
        by_slot.setdefault(slot_local, {})[str(r["gate_id"])] = int(r["opening_pct"])

    sorted_slots = sorted(by_slot.items(), key=lambda item: item[0])
    schedule = [
        {
            "slotStart": start.isoformat(),
            "slotEnd": (
                sorted_slots[idx + 1][0].isoformat()
                if idx + 1 < len(sorted_slots)
                else (start + timedelta(hours=1)).isoformat()
            ),
            "openings": openings,
        }
        for idx, (start, openings) in enumerate(sorted_slots)
    ]
    effective_from = sorted_slots[0][0].isoformat() if sorted_slots else None
    is_ops = version_row["mode"] == SessionMode.OPERATIONAL.value
    return {
        "schemaVersion": "0.3.0",
        "corridor": {
            "name": str(corridor["name"]),
            "publicSlug": str(corridor["public_slug"]),
            "timezone": str(corridor["timezone"]),
        },
        "publicationState": "PUBLISHED",
        "versionNumber": int(version_row["version_number"]),
        "effectiveFrom": effective_from,
        "publishedAt": published_at.isoformat(),
        "source": "OPERATIONAL" if is_ops else "DEMO_SOLVER",
        "executionKind": "FINAL_SCHEDULE" if is_ops else "DEMO_FINAL_SCHEDULE",
        "freshness": "FRESH",
        "modelStatus": {
            "code": "ADVISORY_ONLY",
            "note": "Jadwal final yang telah disetujui koordinator dan dikonfirmasi penjaga pintu.",
        },
        "geometryMode": "SCHEMATIC_ONLY",
        "schedule": schedule,
        "curatedSummary": f"Jadwal final versi {version_row['version_number']} telah aktif.",
        "usageNotice": "Hanya untuk informasi operasional koridor.",
    }


def record_gate_readiness(
    db: Session,
    *,
    version_id: str,
    req: GateReadinessRequest,
    session: AuthenticatedSession,
    correlation_id: str,
) -> tuple[GateReadinessResponse, dict[str, Any] | None]:
    row = _load_scoped_version(db, version_id=version_id, session=session, for_update=True)
    corridor_id = str(row["corridor_id"])
    mode = SessionMode(row["mode"])

    # Strict separation of duties in OPERATIONAL mode: only assigned GATEKEEPER confirms.
    if session.role == UserRole.GATEKEEPER:
        ensure_gate_access(corridor_id, req.gate_id, session)
    elif mode == SessionMode.OPERATIONAL:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN_ROLE",
            message="Pada mode OPERATIONAL, konfirmasi kesiapan hanya boleh oleh GATEKEEPER.",
        )

    readiness_req_hash = (
        compute_request_hash(
            {
                "versionId": version_id,
                "gateId": req.gate_id,
                "state": req.state,
                "issueType": req.issue_type,
                "note": req.note,
            }
        )
        if req.idempotency_key
        else None
    )
    if req.idempotency_key and readiness_req_hash is not None:
        cached = lookup_idempotency_record(
            db,
            corridor_id=corridor_id,
            mode=mode,
            isolation_session_id=session.isolation_session_id,
            action="GATE_READINESS",
            idempotency_key=req.idempotency_key,
            request_hash=readiness_req_hash,
        )
        if cached is not None:
            return GateReadinessResponse.model_validate(cached), None

    if row["status"] != "APPROVED_PENDING_READINESS":
        raise ApiError(
            status_code=409,
            code="VERSION_NOT_PENDING_READINESS",
            message=f"Versi jadwal berstatus {row['status']} tidak sedang menunggu kesiapan.",
            current_revision=int(row["current_revision"]),
        )

    approved_rev = int(row["approved_revision"])
    rd_row = (
        db.execute(
            text(
                """
                SELECT id, state
                FROM gate_readiness
                WHERE version_id = :version_id
                  AND approved_revision = :rev
                  AND gate_id = :gate_id
                  AND is_effective = true
                FOR UPDATE
                """
            ),
            {"version_id": version_id, "rev": approved_rev, "gate_id": req.gate_id},
        )
        .mappings()
        .first()
    )
    if rd_row is None:
        raise ApiError(
            status_code=404,
            code="READINESS_GATE_NOT_FOUND",
            message=f"Pintu '{req.gate_id}' tidak termasuk daftar kesiapan wajib versi ini.",
        )

    now_utc = datetime.now(UTC)
    if req.state == "BLOCKED":
        issue_type = (req.issue_type or "PHYSICAL_BLOCKAGE").strip() or "PHYSICAL_BLOCKAGE"
        db.execute(
            text(
                """
                UPDATE gate_readiness
                   SET state = 'BLOCKED',
                       reported_by = :actor,
                       issue_type = :issue_type,
                       note = :note,
                       reported_at = :now
                 WHERE id = :id
                """
            ),
            {
                "id": rd_row["id"],
                "actor": session.user_id,
                "issue_type": issue_type,
                "note": req.note,
                "now": now_utc,
            },
        )
        db.execute(
            text(
                """
                UPDATE gate_readiness
                   SET is_effective = false
                 WHERE version_id = :version_id
                   AND approved_revision = :rev
                   AND id <> :id
                   AND is_effective = true
                """
            ),
            {"version_id": version_id, "rev": approved_rev, "id": rd_row["id"]},
        )
        # Build replanning run BEFORE marking the current version SUPERSEDED so
        # _load_active_locks preserves coordinator locks from this version.
        replan_req = CreateRunRequest(
            corridorId=corridor_id,
            instruction=(
                f"Susun ulang jadwal koridor {corridor_id} "
                f"setelah pintu {req.gate_id} dilaporkan terhambat."
            ),
            triggerType="GATE_BLOCKED",
            parentRunId=row["run_id"],
        )
        replan_accepted, replan_job = create_run_record(
            db,
            session=session,
            req=replan_req,
            blocked_gate_ids=(req.gate_id,),
            commit=False,
        )

        db.execute(
            text("UPDATE schedule_versions SET status = 'SUPERSEDED' WHERE id = :version_id"),
            {"version_id": version_id},
        )
        _write_audit(
            db,
            corridor_id=corridor_id,
            session=session,
            action="GATE_READINESS_BLOCKED",
            target_type="gate_readiness",
            target_id=str(rd_row["id"]),
            before_ref={"state": rd_row["state"], "versionId": version_id},
            after_ref={
                "state": "BLOCKED",
                "gateId": req.gate_id,
                "issueType": issue_type,
                "versionStatus": "SUPERSEDED",
            },
            outcome="ALLOWED",
            correlation_id=correlation_id,
        )
        if row["run_id"]:
            _append_run_event(
                db,
                run_id=str(row["run_id"]),
                event_type="replan_triggered",
                payload={
                    "kind": "DECISION",
                    "name": "replan_triggered",
                    "status": "STOPPED",
                    "summary": (
                        f"Pintu {req.gate_id} terhambat; "
                        f"proses ulang {replan_accepted.run_id} dipicu."
                    ),
                    "durationMs": 0,
                    "data": {
                        "blockedGateId": req.gate_id,
                        "replanRunId": replan_accepted.run_id,
                        "supersededVersionId": version_id,
                    },
                },
            )
        db.flush()
        refreshed = _load_scoped_version(db, version_id=version_id, session=session)
        response_obj = GateReadinessResponse(
            draft=_build_draft_detail(db, version_row=refreshed),
            finalized=False,
            published=False,
            replanRunId=replan_accepted.run_id,
        )
        if req.idempotency_key and readiness_req_hash is not None:
            existing = store_idempotency_record(
                db,
                corridor_id=corridor_id,
                mode=mode,
                isolation_session_id=session.isolation_session_id,
                actor_id=session.user_id,
                action="GATE_READINESS",
                idempotency_key=req.idempotency_key,
                request_hash=readiness_req_hash,
                response_status=200,
                response_body=response_obj.model_dump(mode="json", by_alias=True),
            )
            if existing is not None:
                db.rollback()
                return GateReadinessResponse.model_validate(existing), None
        db.commit()
        return response_obj, replan_job

    # READY path
    db.execute(
        text(
            """
            UPDATE gate_readiness
               SET state = 'READY',
                   reported_by = :actor,
                   note = :note,
                   reported_at = :now
             WHERE id = :id
            """
        ),
        {
            "id": rd_row["id"],
            "actor": session.user_id,
            "note": req.note,
            "now": now_utc,
        },
    )
    _write_audit(
        db,
        corridor_id=corridor_id,
        session=session,
        action="GATE_READINESS_READY",
        target_type="gate_readiness",
        target_id=str(rd_row["id"]),
        before_ref={"state": rd_row["state"], "versionId": version_id},
        after_ref={"state": "READY", "gateId": req.gate_id},
        outcome="ALLOWED",
        correlation_id=correlation_id,
    )

    states = (
        db.execute(
            text(
                """
                SELECT state
                FROM gate_readiness
                WHERE version_id = :version_id
                  AND approved_revision = :rev
                  AND is_effective = true
                """
            ),
            {"version_id": version_id, "rev": approved_rev},
        )
        .scalars()
        .all()
    )

    finalized = False
    published = False
    if states and all(s == "READY" for s in states):
        db.execute(
            text(
                """
                UPDATE schedule_versions
                   SET status = 'SUPERSEDED',
                       superseded_by_version_id = :new_id
                 WHERE corridor_id = :corridor_id
                   AND mode = :mode
                   AND isolation_session_id = :isolation_session_id
                   AND status = 'FINAL'
                   AND id <> :new_id
                """
            ),
            {
                "new_id": version_id,
                "corridor_id": corridor_id,
                "mode": mode.value,
                "isolation_session_id": session.isolation_session_id,
            },
        )
        db.execute(
            text(
                """
                UPDATE schedule_versions
                   SET status = 'FINAL',
                       finalized_at = :now
                 WHERE id = :version_id
                """
            ),
            {"version_id": version_id, "now": now_utc},
        )
        finalized = True

        # SANDBOX NEVER writes to corridor_publications.
        if mode != SessionMode.SANDBOX:
            projection = _build_public_projection(
                db,
                corridor_id=corridor_id,
                version_row=row,
                published_at=now_utc,
            )
            db.execute(
                text(
                    """
                    INSERT INTO corridor_publications (
                        id, corridor_id, mode, isolation_session_id,
                        publication_state, active_version_id, published_at,
                        public_payload_projection_json
                    )
                    VALUES (
                        :id, :corridor_id, :mode, :isolation_session_id,
                        'PUBLISHED', :version_id, :now, CAST(:payload AS jsonb)
                    )
                    ON CONFLICT (corridor_id, mode, isolation_session_id)
                    DO UPDATE SET
                        publication_state = 'PUBLISHED',
                        active_version_id = EXCLUDED.active_version_id,
                        published_at = EXCLUDED.published_at,
                        public_payload_projection_json = EXCLUDED.public_payload_projection_json
                    """
                ),
                {
                    "id": f"pub_{uuid4().hex[:16]}",
                    "corridor_id": corridor_id,
                    "mode": mode.value,
                    "isolation_session_id": session.isolation_session_id,
                    "version_id": version_id,
                    "now": now_utc,
                    "payload": json.dumps(projection),
                },
            )
            published = True

        _write_audit(
            db,
            corridor_id=corridor_id,
            session=session,
            action="SCHEDULE_FINALIZED",
            target_type="schedule_version",
            target_id=version_id,
            before_ref={"status": "APPROVED_PENDING_READINESS"},
            after_ref={"status": "FINAL", "published": published, "mode": mode.value},
            outcome="ALLOWED",
            correlation_id=correlation_id,
        )

    db.flush()
    refreshed = _load_scoped_version(db, version_id=version_id, session=session)
    response_obj = GateReadinessResponse(
        draft=_build_draft_detail(db, version_row=refreshed),
        finalized=finalized,
        published=published,
        replanRunId=None,
    )
    if req.idempotency_key and readiness_req_hash is not None:
        existing = store_idempotency_record(
            db,
            corridor_id=corridor_id,
            mode=mode,
            isolation_session_id=session.isolation_session_id,
            actor_id=session.user_id,
            action="GATE_READINESS",
            idempotency_key=req.idempotency_key,
            request_hash=readiness_req_hash,
            response_status=200,
            response_body=response_obj.model_dump(mode="json", by_alias=True),
        )
        if existing is not None:
            db.rollback()
            return GateReadinessResponse.model_validate(existing), None
    db.commit()
    return response_obj, None
