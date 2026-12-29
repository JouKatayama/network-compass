"""Learning Journal routes (ADR-021 S-4b). Registered only when the flag is on.

Everything answers for the caller alone: there is no route that names another member, and none
that lists everyone. The caller's own entries can be read, written, exported and deleted, and
nothing else is possible. Identity is a demo-grade claim in two headers outside production, and
production stays closed until a verified identity exists (ADR-016). Nothing is sent anywhere.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response, status
from pydantic import BaseModel, ValidationError

from app.api.auth_gate import authenticate, pick_role
from app.api.dependencies import DatabaseSession
from app.api.errors import ApiError
from app.auth.modes import effective_auth_mode
from app.infrastructure.persistence.journal import (
    SqlAlchemyJournalAuditStore,
    SqlAlchemyJournalEntryStore,
)
from app.journal.application.access import AccessDeniedError, AccessGate
from app.journal.application.service import EntryLimitError, EntryNotFoundError, JournalService
from app.journal.domain.entry import (
    MAX_ENTRIES,
    EntryBody,
    JournalEntry,
    JournalExport,
    JournalList,
)
from app.journal.domain.governance import Actor, JournalAction, JournalAuditEvent, JournalRole
from app.settings import ApiSettings

router = APIRouter(prefix="/journal", tags=["journal"])


def get_gate(
    request: Request,
    session: DatabaseSession,
    role: Annotated[
        str | None,
        Header(alias="X-Journal-Role", description="Demo role: member or admin.", max_length=16),
    ] = None,
    actor_id: Annotated[
        str | None,
        Header(alias="X-Journal-Actor", description="Pseudonymous actor id.", max_length=64),
    ] = None,
) -> AccessGate:
    """The verified identity (oidc), or a demo claim outside production. No role is assumed."""
    settings: ApiSettings = request.app.state.settings
    mode = effective_auth_mode(settings, settings.journal_auth)
    if mode is None:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "JOURNAL_AUTH_NOT_CONFIGURED",
            "Journal authentication is not configured for this environment.",
        )
    if mode == "oidc":
        identity = authenticate(request, prefix="JOURNAL")
        granted = pick_role(identity, dict(settings.journal_role_map), role, prefix="JOURNAL")
        try:
            verified = Actor(role=JournalRole(granted), actor_id=identity.subject)
        except (ValueError, ValidationError):
            raise ApiError(
                status.HTTP_403_FORBIDDEN,
                "JOURNAL_ROLE_NOT_GRANTED",
                "That role is not available.",
            ) from None
        return AccessGate(SqlAlchemyJournalAuditStore(session), verified)
    if not role or not actor_id:
        raise ApiError(
            status.HTTP_401_UNAUTHORIZED,
            "JOURNAL_IDENTITY_REQUIRED",
            "A role and an actor id are required.",
        )
    try:
        actor = Actor(role=JournalRole(role), actor_id=actor_id)
    except (ValueError, ValidationError):
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "JOURNAL_ROLE_INVALID",
            "The journal role or actor is invalid.",
        ) from None
    return AccessGate(SqlAlchemyJournalAuditStore(session), actor)


Gate = Annotated[AccessGate, Depends(get_gate)]


def get_service(gate: Gate, session: DatabaseSession) -> JournalService:
    return JournalService(gate, SqlAlchemyJournalEntryStore(session))


Service = Annotated[JournalService, Depends(get_service)]
EntryId = Annotated[str, Path(pattern=r"^jr-[0-9a-f]{16}$")]


class AuditResponse(BaseModel):
    events: list[JournalAuditEvent]


def _forbidden() -> ApiError:
    return ApiError(
        status.HTTP_403_FORBIDDEN,
        "JOURNAL_FORBIDDEN",
        "This role is not allowed to perform this action.",
    )


def _not_found() -> ApiError:
    return ApiError(status.HTTP_404_NOT_FOUND, "JOURNAL_NOT_FOUND", "Nothing was found.")


@router.get("/me/entries", response_model=JournalList)
def list_entries(service: Service) -> JournalList:
    try:
        return service.entries()
    except AccessDeniedError:
        raise _forbidden() from None


@router.post("/me/entries", response_model=JournalEntry, status_code=status.HTTP_201_CREATED)
def create_entry(body: EntryBody, service: Service) -> JournalEntry:
    try:
        return service.create(body)
    except AccessDeniedError:
        raise _forbidden() from None
    except EntryLimitError:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "JOURNAL_LIMIT_REACHED",
            f"At most {MAX_ENTRIES} entries are kept. Delete some to write more.",
        ) from None


@router.put("/me/entries/{entry_id}", response_model=JournalEntry)
def update_entry(entry_id: EntryId, body: EntryBody, service: Service) -> JournalEntry:
    try:
        return service.update(entry_id, body)
    except AccessDeniedError:
        raise _forbidden() from None
    except EntryNotFoundError:
        raise _not_found() from None


@router.delete("/me/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: EntryId, service: Service) -> None:
    try:
        service.delete(entry_id)
    except AccessDeniedError:
        raise _forbidden() from None
    except EntryNotFoundError:
        raise _not_found() from None


@router.delete("/me/entries", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_entries(service: Service) -> None:
    try:
        service.delete_all()
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/me/export", response_model=JournalExport)
def export_entries(service: Service, response: Response) -> JournalExport:
    try:
        exported = service.export()
        response.headers["Content-Disposition"] = 'attachment; filename="journal-export.json"'
        return exported
    except AccessDeniedError:
        raise _forbidden() from None


@router.get("/audit", response_model=AuditResponse)
def list_audit(gate: Gate, limit: Annotated[int, Query(ge=1, le=200)] = 100) -> AuditResponse:
    try:
        gate.require(JournalAction.VIEW_AUDIT, detail="audit")
    except AccessDeniedError:
        raise _forbidden() from None
    return AuditResponse(events=list(gate.recent(limit)))
