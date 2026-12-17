"""F02 versioned master data and internal audit endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from subakti_api.auth.dependencies import (
    DbSession,
    ensure_coordinator,
    ensure_corridor_access,
    ensure_gate_access,
    get_current_session,
)
from subakti_api.errors import get_correlation_id
from subakti_api.schemas.master import (
    AuditEventsResponse,
    ClusterMutationResponse,
    ClusterUpdateRequest,
    CorridorMasterResponse,
    GateMutationResponse,
    GateOut,
    GateUpdateRequest,
    ParcelMutationResponse,
    ParcelUpdateRequest,
    ZoneMutationResponse,
    ZoneUpdateRequest,
)
from subakti_api.services.auth_service import AuthenticatedSession
from subakti_api.services.master_service import (
    get_corridor_master,
    get_gate_detail,
    list_audit_events,
    update_cluster,
    update_gate,
    update_parcel,
    update_zone,
)

CurrentSession = Annotated[AuthenticatedSession, Depends(get_current_session)]

router = APIRouter(prefix="/api/v1/corridors/{corridor_id}", tags=["master-data"])


@router.get(
    "/master",
    response_model=CorridorMasterResponse,
    summary="Baca snapshot master data berversi untuk koridor",
)
def read_corridor_master(
    corridor_id: str,
    session: CurrentSession,
    db: DbSession,
) -> CorridorMasterResponse:
    ensure_corridor_access(corridor_id, session)
    return get_corridor_master(db, corridor_id=corridor_id, session=session)


@router.get(
    "/gates/{gate_id}",
    response_model=GateOut,
    summary="Baca detail satu pintu (terbatas pada pintu tugas untuk penjaga)",
)
def read_gate(
    corridor_id: str,
    gate_id: str,
    session: CurrentSession,
    db: DbSession,
) -> GateOut:
    ensure_gate_access(corridor_id, gate_id, session)
    return get_gate_detail(db, corridor_id=corridor_id, gate_id=gate_id)


@router.patch(
    "/zones/{zone_id}",
    response_model=ZoneMutationResponse,
    summary="Ubah atribut zona dengan optimistic locking dan audit atomik",
)
def patch_zone(
    corridor_id: str,
    zone_id: str,
    payload: ZoneUpdateRequest,
    request: Request,
    session: CurrentSession,
    db: DbSession,
) -> ZoneMutationResponse:
    ensure_coordinator(corridor_id, session)
    return update_zone(
        db,
        corridor_id=corridor_id,
        zone_id=zone_id,
        payload=payload,
        session=session,
        correlation_id=get_correlation_id(request),
    )


@router.patch(
    "/gates/{gate_id}",
    response_model=GateMutationResponse,
    summary="Ubah kondisi/kapasitas pintu dengan optimistic locking dan audit atomik",
)
def patch_gate(
    corridor_id: str,
    gate_id: str,
    payload: GateUpdateRequest,
    request: Request,
    session: CurrentSession,
    db: DbSession,
) -> GateMutationResponse:
    ensure_coordinator(corridor_id, session)
    return update_gate(
        db,
        corridor_id=corridor_id,
        gate_id=gate_id,
        payload=payload,
        session=session,
        correlation_id=get_correlation_id(request),
    )


@router.patch(
    "/parcels/{parcel_id}",
    response_model=ParcelMutationResponse,
    summary="Ubah fase tanam/kebutuhan petak dengan optimistic locking dan audit atomik",
)
def patch_parcel(
    corridor_id: str,
    parcel_id: str,
    payload: ParcelUpdateRequest,
    request: Request,
    session: CurrentSession,
    db: DbSession,
) -> ParcelMutationResponse:
    ensure_coordinator(corridor_id, session)
    return update_parcel(
        db,
        corridor_id=corridor_id,
        parcel_id=parcel_id,
        payload=payload,
        session=session,
        correlation_id=get_correlation_id(request),
    )


@router.patch(
    "/economic-clusters/{cluster_id}",
    response_model=ClusterMutationResponse,
    summary="Ubah atribut klaster ekonomi dengan optimistic locking dan audit atomik",
)
def patch_cluster(
    corridor_id: str,
    cluster_id: str,
    payload: ClusterUpdateRequest,
    request: Request,
    session: CurrentSession,
    db: DbSession,
) -> ClusterMutationResponse:
    ensure_coordinator(corridor_id, session)
    return update_cluster(
        db,
        corridor_id=corridor_id,
        cluster_id=cluster_id,
        payload=payload,
        session=session,
        correlation_id=get_correlation_id(request),
    )


@router.get(
    "/audit-events",
    response_model=AuditEventsResponse,
    summary="Baca riwayat audit internal terfilter koridor & isolasi sesi",
)
def read_audit_events(
    corridor_id: str,
    session: CurrentSession,
    db: DbSession,
    target_type: Annotated[str | None, Query(alias="targetType")] = None,
    target_id: Annotated[str | None, Query(alias="targetId")] = None,
    action: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> AuditEventsResponse:
    ensure_coordinator(corridor_id, session)
    return list_audit_events(
        db,
        corridor_id=corridor_id,
        session=session,
        target_type=target_type,
        target_id=target_id,
        action=action,
        limit=limit,
    )
