"""The full check in chunks (app.ledger.checkpoint, ADR 0011): the same tree and the same
tamper findings as checking the whole log in one piece, with a chunk boundary anywhere."""

import uuid

import pytest
from sqlalchemy import Text, cast, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.db import TenantContext, tenant_session
from app.db import models as m
from app.ledger import checkpoint
from app.ledger.checkpoint import (
    LedgerIntegrityError,
    _verify_rows,
    load_tree,
    verify_appended,
    verify_log,
)
from app.ledger.writer import append_audit_events
from tests.helpers import make_clinic

CHUNK = 7


@pytest.fixture(autouse=True)
def small_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checkpoint, "CHUNK_ROWS", CHUNK)


async def fill(clinic_id: uuid.UUID, n: int, start: int = 0) -> None:
    async with tenant_session(TenantContext(clinic_id=clinic_id, role="system")) as db:
        await append_audit_events(
            db, clinic_id, "test", [{"type": "test", "i": i} for i in range(start, start + n)]
        )


def ctx(clinic_id: uuid.UUID) -> TenantContext:
    return TenantContext(clinic_id=clinic_id, role="system")


async def one_piece(clinic_id: uuid.UUID) -> tuple[object, list[int]]:
    """The whole log checked in one piece, as before chunking."""
    async with tenant_session(ctx(clinic_id)) as db:
        rows = (
            await db.execute(
                select(
                    m.AuditEvent.seq,
                    cast(m.AuditEvent.payload, Text),
                    m.AuditEvent.payload_hash,
                    m.AuditEvent.prev_hash,
                    m.AuditEvent.chain_hash,
                )
                .where(m.AuditEvent.clinic_id == clinic_id)
                .order_by(m.AuditEvent.seq)
            )
        ).all()
    plain = [(int(r[0]), str(r[1]), bytes(r[2]), bytes(r[3]), bytes(r[4])) for r in rows]
    return _verify_rows(clinic_id, plain)


async def owner_edit(admin_engine: AsyncEngine, sql: str, clinic_id: uuid.UUID, offset: int) -> int:
    """The database owner runs `sql` on the clinic's event at position `offset`; returns its seq."""
    async with AsyncSession(admin_engine) as s, s.begin():
        seq = int(
            await s.scalar(
                text(
                    "SELECT seq FROM audit_events WHERE clinic_id = :c"
                    " ORDER BY seq OFFSET :o LIMIT 1"
                ),
                {"c": clinic_id, "o": offset},
            )
        )
        await s.execute(text("ALTER TABLE audit_events DISABLE TRIGGER audit_events_append_only"))
        await s.execute(text(sql), {"seq": seq})
        await s.execute(text("ALTER TABLE audit_events ENABLE TRIGGER audit_events_append_only"))
    return seq


@pytest.mark.parametrize("n", [CHUNK - 1, CHUNK, CHUNK + 1, 3 * CHUNK + 2])
async def test_chunked_check_gives_the_same_tree(admin_engine: AsyncEngine, n: int) -> None:
    clinic = await make_clinic(admin_engine)
    await fill(clinic, n)
    whole, whole_seqs = await one_piece(clinic)
    async with tenant_session(ctx(clinic)) as db:
        tree, seqs = await load_tree(db, clinic)
        log = await verify_log(db, clinic, None)
    assert tree.root() == whole.root() == log.entry.tree.root()  # type: ignore[attr-defined]
    assert seqs == whole_seqs == list(log.entry.seqs)


async def test_appended_chunks_give_the_same_tree(admin_engine: AsyncEngine) -> None:
    clinic = await make_clinic(admin_engine)
    await fill(clinic, 9)
    async with tenant_session(ctx(clinic)) as db:
        done = await verify_log(db, clinic, None)
    before = (done.entry.size, done.entry.tree.root(), list(done.entry.seqs))
    await fill(clinic, 17, start=9)
    async with tenant_session(ctx(clinic)) as db:
        grown = await verify_appended(db, clinic, done, 2**62)
    whole, _ = await one_piece(clinic)
    assert grown.entry.size == 26 and grown.entry.tree.root() == whole.root()  # type: ignore[attr-defined]
    # The verified log it grew from is a separate object and unchanged.
    assert (done.entry.size, done.entry.tree.root(), list(done.entry.seqs)) == before
    assert grown.entry is not done.entry and grown.entry.tree is not done.entry.tree


async def test_an_edited_row_in_the_middle_chunk_fails_with_the_same_message(
    admin_engine: AsyncEngine,
) -> None:
    clinic = await make_clinic(admin_engine)
    await fill(clinic, 3 * CHUNK)
    seq = await owner_edit(
        admin_engine,
        "UPDATE audit_events SET payload = jsonb_set(payload, '{i}', '999') WHERE seq = :seq",
        clinic,
        CHUNK + 3,
    )
    with pytest.raises(LedgerIntegrityError) as whole:
        await one_piece(clinic)
    async with tenant_session(ctx(clinic)) as db:
        with pytest.raises(LedgerIntegrityError) as chunked:
            await load_tree(db, clinic)
    assert str(chunked.value) == str(whole.value) == f"payload of audit event {seq} was changed"


async def test_a_deleted_row_at_a_chunk_boundary_fails_with_the_same_message(
    admin_engine: AsyncEngine,
) -> None:
    clinic = await make_clinic(admin_engine)
    await fill(clinic, 3 * CHUNK)
    await owner_edit(admin_engine, "DELETE FROM audit_events WHERE seq = :seq", clinic, 2 * CHUNK)
    with pytest.raises(LedgerIntegrityError) as whole:
        await one_piece(clinic)
    async with tenant_session(ctx(clinic)) as db:
        with pytest.raises(LedgerIntegrityError) as chunked:
            await load_tree(db, clinic)
    assert str(chunked.value) == str(whole.value)
    assert "prev_hash does not match" in str(chunked.value)
