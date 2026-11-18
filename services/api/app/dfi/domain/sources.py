"""Sources a Decision Brief may point to, and who may read them. Pure and deterministic.

A request stores only opaque source ids. Whether a person can see a source, and what it is called,
is decided from the catalog every time something is shown, so a revoked reader loses sight of it
at once and nothing about it (title, existence, count) is copied anywhere else. The catalog here
is a synthetic stand-in; a real one would come from the document system's own permissions (TCI).
"""

from app.dfi.domain.base import DfiModel, Identifier, Text


class SourceNotAvailableError(ValueError):
    """One answer for 'no such source' and 'not yours', so the answer says nothing about which."""

    def __init__(self) -> None:
        super().__init__("a source is not available to you")


class SourceEntry(DfiModel):
    source_id: Identifier
    title: Text
    readers: tuple[Identifier, ...] = ()
    revoked: bool = False


class SourceView(DfiModel):
    source_id: Identifier
    title: Text


class SourceCatalog(DfiModel):
    entries: tuple[SourceEntry, ...] = ()

    def readable_by(self, role: str) -> tuple[SourceView, ...]:
        return tuple(
            SourceView(source_id=e.source_id, title=e.title)
            for e in self.entries
            if not e.revoked and role in e.readers
        )

    def revoke(self, source_id: str) -> "SourceCatalog":
        return SourceCatalog(
            entries=tuple(
                e.model_copy(update={"revoked": True}) if e.source_id == source_id else e
                for e in self.entries
            )
        )

    def without_reader(self, source_id: str, role: str) -> "SourceCatalog":
        return SourceCatalog(
            entries=tuple(
                e.model_copy(update={"readers": tuple(r for r in e.readers if r != role)})
                if e.source_id == source_id
                else e
                for e in self.entries
            )
        )


def visible_sources(
    catalog: SourceCatalog, role: str, source_ids: tuple[str, ...]
) -> tuple[SourceView, ...]:
    """What this role may see of the ids, in the order they were attached."""
    readable = {s.source_id: s for s in catalog.readable_by(role)}
    return tuple(readable[i] for i in source_ids if i in readable)


def require_readable(catalog: SourceCatalog, role: str, source_ids: tuple[str, ...]) -> None:
    if len(visible_sources(catalog, role, source_ids)) != len(source_ids):
        raise SourceNotAvailableError
