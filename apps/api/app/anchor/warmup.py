"""Warm the proof and verification caches when an API process starts (ADR 0011).

Both caches are per process and empty after a start, so the first integrity check paid for
building the proof tree and the first admin audit page paid for the full check of the whole log:
on v0.1.9 those first calls took 5.88 s and 14.39 s on the VM. A background task started by the
lifespan does that work instead, so it never blocks startup or /ready: for each clinic, one
after another, it builds the proof tree up to the latest checkpoint (tree_cache.tree_for) and
runs the full audit verification once (verified_tree; the full check runs in chunks, each in a
worker thread).

On v0.1.10 both API workers warmed at once, right after the deploy and alongside the anchor
job's full check, on a 2 vCPU VM in swap; both missed uvicorn's 30 s health ping and were
restarted. So since v0.1.11:
- the warm-up starts WARMUP_DELAY_SECONDS plus a random 0 to WARMUP_JITTER_SECONDS after startup;
- API processes take turns: a Postgres advisory lock (session level, on its own connection,
  released in `finally`) lets one process warm at a time. A process that finds the lock taken
  waits for it and then warms its own caches; it never skips;
- the worst event loop lag during the warm-up is measured and logged as max_loop_lag_s.

A failure is logged and ignored: the caches then fill on the first request, as before. Skipped
when APP_ENV=test unless `enabled_in_tests` is set; the delay is 0 in tests.
"""

import asyncio
import logging
import random
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import select, text

from app.anchor.receipts import verified_tree
from app.core.config import get_settings
from app.core.db import ANONYMOUS, TenantContext, get_engine, tenant_session
from app.db.models import Clinic
from app.ledger import tree_cache
from app.ledger.checkpoint import SYSTEM_ROLE, latest_checkpoint

logger = logging.getLogger(__name__)

WARMUP_DELAY_SECONDS = 90.0
WARMUP_JITTER_SECONDS = 30.0
# Advisory lock key shared by the API processes for their turns (any fixed bigint).
WARMUP_LOCK_KEY = 4_812_390_771_204_116
LOCK_POLL_SECONDS = 2.0
LAG_PROBE_SECONDS = 0.5

enabled_in_tests = False
# The running or finished warm-up of this process, if any (tests await it).
task: asyncio.Task[dict[str, Any]] | None = None


def delay_seconds() -> float:
    if get_settings().env == "test":
        return 0.0
    return WARMUP_DELAY_SECONDS + random.uniform(0, WARMUP_JITTER_SECONDS)  # noqa: S311


@asynccontextmanager
async def turn() -> AsyncIterator[float]:
    """Hold the warm-up advisory lock (session level, on a connection of its own) for the block.
    Waits by polling pg_try_advisory_lock, so no statement outlives the command timeout. Yields
    the seconds spent waiting."""
    start = time.perf_counter()
    async with get_engine().connect() as conn:
        while True:
            got = await conn.scalar(text("SELECT pg_try_advisory_lock(:k)"), {"k": WARMUP_LOCK_KEY})
            await conn.commit()  # a session lock outlives the transaction; do not sit in one
            if got:
                break
            await asyncio.sleep(LOCK_POLL_SECONDS)
        try:
            yield time.perf_counter() - start
        finally:
            try:
                await conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": WARMUP_LOCK_KEY})
                await conn.commit()
            except Exception:
                # Never hand a connection that may still hold the lock back to the pool.
                await conn.invalidate()
                raise


class LoopLag:
    """Worst overshoot of a 0.5 s sleep while running: how long the event loop was busy."""

    def __init__(self) -> None:
        self.worst = 0.0
        self._task: asyncio.Task[None] | None = None

    async def _probe(self) -> None:
        while True:
            t = time.perf_counter()
            await asyncio.sleep(LAG_PROBE_SECONDS)
            self.worst = max(self.worst, time.perf_counter() - t - LAG_PROBE_SECONDS)

    def __enter__(self) -> "LoopLag":
        self._task = asyncio.create_task(self._probe())
        return self

    def __exit__(self, *_: object) -> None:
        if self._task is not None:
            self._task.cancel()


async def warm_clinic(clinic_id: uuid.UUID) -> None:
    async with tenant_session(TenantContext(clinic_id=clinic_id, role=SYSTEM_ROLE)) as db:
        latest = await latest_checkpoint(db, clinic_id)
        if latest is not None:
            await tree_cache.tree_for(db, clinic_id, latest.tree_size)
        await verified_tree(db, clinic_id)


async def warm_caches(clinic_ids: list[uuid.UUID] | None = None) -> dict[str, Any]:
    """Wait for this process's turn, then warm every clinic (or the given ones) in turn.
    Returns {"clinic_seconds": seconds per clinic (None for a failed clinic), "waited_s",
    "max_loop_lag_s"}. Never raises."""
    start = time.perf_counter()
    seconds: dict[str, float | None] = {}
    waited = 0.0
    with LoopLag() as lag:
        try:
            async with turn() as waited:
                if clinic_ids is None:
                    async with tenant_session(ANONYMOUS) as db:
                        clinic_ids = list(
                            await db.scalars(select(Clinic.id).order_by(Clinic.created_at))
                        )
                logger.info(
                    "warmup start", extra={"clinics": len(clinic_ids), "waited_s": round(waited, 3)}
                )
                for clinic_id in clinic_ids:
                    t = time.perf_counter()
                    try:
                        await warm_clinic(clinic_id)
                        seconds[str(clinic_id)] = round(time.perf_counter() - t, 3)
                    except Exception:
                        seconds[str(clinic_id)] = None
                        logger.exception(
                            "warmup failed for a clinic", extra={"clinic_id": str(clinic_id)}
                        )
        except Exception:
            logger.exception("warmup failed")
    result = {
        "clinic_seconds": seconds,
        "waited_s": round(waited, 3),
        "max_loop_lag_s": round(lag.worst, 3),
    }
    logger.info("warmup done", extra={"seconds": round(time.perf_counter() - start, 3), **result})
    return result


async def _delayed() -> dict[str, Any]:
    await asyncio.sleep(delay_seconds())
    return await warm_caches()


def start_warmup() -> asyncio.Task[dict[str, Any]] | None:
    """Start the warm-up in the background (called by the lifespan), or None when skipped."""
    global task
    if get_settings().env == "test" and not enabled_in_tests:
        return None
    task = asyncio.create_task(_delayed())
    return task
