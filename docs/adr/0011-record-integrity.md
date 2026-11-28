# ADR 0011: Blockchain-anchored medical record integrity

Status: accepted (27 November 2026). Part 1: backend. Part 2 (same day): records check on demand,
browser verification, web view and the record tamper demo.

## Context

Until now the ledger covered access events and a few admin and workflow events, not the clinical
record itself (`docs/record-integrity-audit.md`, findings 1 and 2). Nothing in the log or on a
witness said what a note, prescription, lab result or vital contained. Several clinical tables
could be changed in place by the app role (allergy and condition status, lab order status, lab
result release), and the database owner can change any row. So the claim that held was "the
access log is tamper-evident", not "the record is".

Constraints:

- No patient data on any chain or witness (CLAUDE.md rule 4).
- Existing leaves, roots and anchors must not change: they are on Polygon Amoy, the GitHub witness
  and OpenTimestamps, and the anchoring study (snapshot B) and the tamper study read them.
- `packages/e2d-core`, `sim/` and `experiments/` are frozen by the pre-registration. Nothing is
  added or edited there; `e2d_core.ledger.jcs.canonicalize` is imported, not changed.
- The explanation engine reads clinical tables as evidence, so their columns stay as they are.

## Decision

**Salted commitment per version.** Each committed version of a clinical record gets a random
32-byte salt and `commitment = SHA-256(salt || JCS(content))`. The salt stops anyone guessing a
small content (one blood pressure reading) from its commitment, lets the record holder check it
alone, and can be erased later to make one commitment meaningless without touching the log.

**Where it is kept.** A new append-only table `record_versions` (migration 0008) holds, per
version: clinic, patient, record type and id, version number, previous version id, content
schema, salt, commitment, the audit seq of its leaf, `backfilled`, author and time. Like
`audit_events`, the app role may only SELECT and INSERT, a trigger blocks UPDATE, DELETE and
TRUNCATE even for the owner, and RLS isolates clinics.

**New leaf type.** In the same transaction, one audit event of kind `record_version`:

```
{"type": "record_version", "v": 1, "record_type": "...", "record_id": "...", "version": n,
 "prev_version_id": "..." | null, "content_schema": "<type>/v1", "commitment": "<hex>",
 "by": "<user uuid>", "at": "<iso time>"}
```

plus `"backfilled": true` only on backfilled versions. No patient id, salt or content. It is an
ordinary audit payload: the hash chain, Merkle tree, signed tree heads, the AuditAnchor contract,
the GitHub witness, OpenTimestamps and patient receipts are unchanged, and only signed tree heads
leave the database, as before. A test proves a fixed log built with the code before this change
keeps its root and that record leaves only extend it.

**Content schemas.** `note/v1`, `prescription/v1`, `vital/v1`, `allergy/v1`, `condition/v1`,
`lab_order/v1`, `lab_result/v1`, `document/v1` (`apps/api/app/ledger/records.py`). Times are UTC
ISO 8601 with microseconds, decimals are strings with the column's scale, ids are strings. Notes
use the decrypted text, not the ciphertext (which changes when data keys rotate). Documents
include the file's SHA-256, so the attachment bytes are covered. A schema never changes once used;
a change gets a new name. The content is read back from the database before hashing, so the write
and every later check hash the same values. Lab result values that canonical JSON cannot encode
(NaN, Infinity, integers past 2^53) are refused with 422.

**When a version is committed.**

| Record | Committed |
|---|---|
| Note, prescription | On sign. Drafts are not part of the record. Each signed row is its own record with version 1, and `prev_version_id` points to the parent row's version. |
| Vital, document, lab order | On insert. A lab order's status is not in its content; its history is in `status_events`. |
| Lab result | On insert, and on release (version 2). |
| Allergy, condition | On insert, and on each status change that changes the value. |

The writer takes the clinic's audit-chain lock before choosing the version number. It is skipped
only in a load-test copy (`BENCHMARK_SKIP_RECORDING`), like the access log.

**Hardening (migration 0009).** vitals and documents become append-only (trigger for everyone,
UPDATE revoked from the app). lab_results refuses every UPDATE and DELETE except setting
`released_at` from NULL with every other column unchanged; the app may update only that column.
Notes and prescriptions get a unique index on `parent_id`, so two versions cannot be added to the
same parent at once (the service answers 409). Before building the index, a read-only guard looks
for duplicates and stops the migration with a clear message if any exist.

**Check.** `GET /api/v1/records/{record_type}/{record_id}/integrity`, recorded through
`record_and_explain()` with the record type's resource and `view` (so the access policy decides:
for example reception and nurses cannot check notes, and a patient only their own records). The
audit leaves are the reference. Verdicts:

- `match`: every stored version agrees with its leaf, the newest recomputes from the row as it is
  now, and its leaf is under a tree head confirmed on a chain (Amoy or Besu, as for receipts);
- `pending`: as match, but not yet under a chain-confirmed head;
- `mismatch`: the row differs from its newest commitment, a stored version differs from its leaf,
  a stored version has no leaf, the log itself fails its hash checks, or the log's root at a
  proof's checkpoint size is no longer that checkpoint's signed root (the log was rewritten and
  its chain recomputed after the checkpoint; added in part 2, after the record tamper demo showed
  the API alone missed it while the browser check caught it);
- `missing_version`: a committable row has no version (written outside the app);
- `missing_row`: a committed record's row is gone (the patient is found from its version row).

For a note or prescription the check covers the whole version chain. Each version comes with its
leaf payload, leaf hash, inclusion proof to the signed tree head the receipts would use (the
selection is now one helper, `app/anchor/proofs.py`), the head's signature and its anchors, and
for the newest version the content and salt, so a browser can recompute everything.

**Records check for the admin (part 2).** `GET /api/v1/audit/records-status` (clinic admin)
checks every clinical record of the clinic and returns counts per verdict, the number of
backfilled versions, and when the result was computed. It reads and decrypts every committed row,
so it is not part of the 30 second `GET /api/v1/audit/status` refresh, which no longer reads
clinical tables and behaves exactly as before (also for the tamper study). The result is cached
per API process under (clinic, latest checkpoint size, largest chain-confirmed checkpoint size),
so repeat requests reuse it until a new checkpoint is signed or anchored. It needs only the
position of each leaf, not a re-hash of the log. Returns counts only, no patient data. The admin
page has a "Run records check" button and shows the time of the result.

**Browser verification (part 2).** `packages/receipt-verify`: `commitment(saltHex, content)`
recomputes SHA-256(salt || JCS(content)); `verifyRecordCheck(response)` checks, for each version,
that the leaf payload hashes to its leaf hash and names this record, version and commitment, the
inclusion proof and the tree head signature (reusing `verifyReceiptProof`), and for the newest
version of each record the commitment from the returned content and salt. It never reads the
server's verdict. `checkRecordAnchor` reuses `checkAnchor` for every distinct tree head. Shared
vectors come from `app.scripts.record_vectors` in the API (`make record-vectors`), written to
`packages/receipt-verify/test/record-vectors.json` and checked by a Python test; the e2d-core
ledger vectors are unchanged (a test pins their SHA-256 at main 61692ec).

**Web (part 2).** "Check this record" on chart and portal record views: vitals, allergies,
conditions, signed notes and prescriptions, lab orders, results and report files. The button is
shown only to roles that `policy.yaml` lets view that record without break-glass (a web test reads
policy.yaml and compares); the API still decides and records every check. The result is the
browser's verdict (verified, pending, failed, not committed) per version, says clearly when
versions were added later and from when the record is covered, explains pending in plain words,
links to the chain transaction, and downloads the response as a file the `/verify` page accepts.

**Record tamper demo (part 2).** `make record-tamper-demo` (`app/scripts/record_tamper_demo.py`,
local anvil and a local witness folder, synthetic records written through the API) runs five
cases and writes `experiments/results/record-integrity/tamper.json`: no change (control), a row
changed in place, a row changed with its commitment, leaf and later hashes recomputed, a row
deleted, and a row rewritten the careful way before the version's first anchor. Its own output is
the record of which check caught which case; case 5 is not caught, by design of the limit below.

**Backfill.** Rows written before this change have no version. `make backfill-record-versions`
(`app/scripts/backfill_record_versions.py`, dry run unless `--apply`) writes version 1 and its
leaf for every committable row without one, both marked backfilled, notes and prescriptions
oldest version first. It is idempotent and runs in batches under the clinic's audit-chain lock.
A backfilled version shows only that the record has not changed since the backfill; the endpoint
reports `backfilled` per version and `covered_since` (the first version's time) so no one can
claim earlier coverage.

## Consequences

- The record claim becomes: each committed version of a clinical record is in the clinic's audit
  log as a salted commitment, under signed roots published on Polygon Amoy (testnet), a public
  GitHub repository and OpenTimestamps, so a later change to it, or its deletion, is evident to
  anyone holding the record. Wording follows SPEC 10: "tamper-evident", never "tamper-proof",
  "immutable" or "blockchain-secured".
- Limits that must be stated with the claim: a change made before the version's leaf is under an
  anchored root (the rewrite window measured by the anchoring study) is not evident; the check
  shows a record is unchanged since it was committed, not that it was true; someone with database
  access and the app can still add a new version, which is then visible in the history; drafts
  are not covered; a lab order's status is not covered (status_events is append-only but not in
  the log); backfilled records are covered only from the backfill time.
- Each clinical write adds one more audit event, so each clinic's log grows faster.
- **Proofs and full verification are separate (27 November 2026, after the v0.1.8 deploy).**
  The integrity check and patient receipts build inclusion proofs from the stored `payload_hash`
  column (`app/ledger/tree_cache.py`), not by re-hashing every payload: the browser recomputes the
  leaf from the returned payload and checks the proof against the signed, anchored root, and the
  integrity check also verifies each record proof against its checkpoint's root and re-hashes the
  record's own leaves. The full check (every payload re-hashed, every chain link recomputed) stays
  in the anchor job, checkpoint signing and the admin audit page; `load_tree` fetches payloads as
  text and runs the hashing in a worker thread, and the admin page reuses its result while the
  log's fingerprint (rows, highest seq, highest xmin) is unchanged, so an edit by the database
  owner is checked again on the next refresh. The records check scan also runs in a thread.
  Why: on v0.1.8 one integrity request re-hashed about 84,700 events inside the event loop, and
  uvicorn killed the worker when it missed its 5 s health ping (a 502). The prod API also runs
  with `--timeout-worker-healthcheck 30` as a safety margin, not as the fix.
- **Memory of the proof cache.** One tree per clinic per API process (only the newest), extended
  incrementally for a newer checkpoint. Measured: 14.8 MiB for 100,000 leaves
  (`apps/api/tests/ledger/test_tree_cache.py::test_memory_of_a_cached_tree_of_100000_leaves`).
  With two clinics and two API workers that is about four such trees.
- **Timings on a 100,004 event log** (`apps/api/tests/anchor/test_large_log.py`, run with `-s`
  on the development laptop, local Postgres; one run, not a benchmark): the old request path's
  full re-hash took 3.41 s inside the event loop; now the integrity check took 0.56 s with a cold
  cache, a receipt 0.14 s, the admin audit page's full check 4.22 s in a worker thread and 0.04 s
  when the log was unchanged; the slowest health answer while these ran was 0.233 s.
- **Startup warm-up and appended rows (28 November 2026, after the v0.1.9 deploy).** Both caches
  are per process and empty after a start. On v0.1.9 the first integrity check after the deploy
  took 5.88 s and the first admin audit page 14.39 s on the VM (about 86,000 events per clinic;
  timed from the laptop by a one-off client during the deploy check, not by a script in this
  repo); later calls took about 0.3 s. Two changes:
  - `app/anchor/warmup.py`: when an API process starts, a background task (startup and `/ready`
    do not wait for it) builds each clinic's proof tree up to its latest checkpoint and runs the
    full audit check once, one clinic after another, logging "warmup start" and "warmup done"
    with seconds per clinic. A failure is logged and ignored. Each of the two API worker
    processes warms its own caches (they took turns from v0.1.11, below).
  - Every patient-data read appends an access event, which changes the log's fingerprint, so
    the audit page would have re-run the full check after any use of the app. Now, when the
    rows verified last time still number the same and have the same highest xmin (one SQL
    query over seq up to the last verified seq), only the appended rows are checked: each new
    payload re-hashed and each new chain link recomputed from the last verified chain hash, and
    the tree extended. Any UPDATE, DELETE or re-insert among the verified rows changes that
    count or xmin, so it still runs the full check. The verification cache and the proof cache
    share one tree object after each check, so this adds no second tree in the usual case.
  - Timings on the same 100,004 event log, a later run on the laptop (slower than the run above:
    the full re-hash took 6.26 s, the full audit check 8.06 s): the audit page with rows appended
    since the last check took 0.35 s, the startup warm-up of the clinic from empty caches 9.28 s,
    and health answered within 0.311 s while it ran (`test_large_log.py`).
- **Warm-up incident on v0.1.10 and the fix in v0.1.11 (28 November 2026).** The v0.1.10 deploy
  finished at 16:46:51 UTC. Both API workers started their warm-up at 16:45:51 UTC and both were
  ended by uvicorn about 82 s later ("Child process [7] died" and "[8] died", around 16:47 UTC),
  most likely for missing the 30 s health ping: dmesg ruled out an out-of-memory kill, but the cause
  was not proven. The VM (2 vCPUs, 887 MB) had a load average of 4.14 and about 930 MB of swap in
  use, and the anchor job's own full check in the worker container (started 16:45:34 UTC) ran at the
  same time. uvicorn started replacement workers (processes 155 and 215), whose warm-ups finished in
  46.7 s and 56.9 s. Caddy logged no 502 outside the container switch (12 on `/ready`, 16:45:26 to
  16:45:50 UTC). Read from the VM's container logs during the deploy check. The likely cause: the
  event loop converted every fetched row (about 86,000 payloads) to Python values before handing
  them to the worker thread, and with three full checks at once on two CPUs in swap that took longer
  than 30 s. Changes in v0.1.11:
  - The full check runs in chunks of 10,000 rows (keyset on seq): each chunk is fetched,
    converted and checked in a worker thread, chained from the previous chunk's last chain hash,
    and dropped, so the payloads are never all in memory and the event loop is free between
    chunks. The tree is built once at the end. `load_tree` uses the same path. The findings are
    the same as checking the log in one piece: an edited payload in any chunk gives the same
    "payload ... was changed" message and a deleted row at a chunk boundary the same "prev_hash
    does not match" (`tests/ledger/test_chunked_check.py`). With several edits in different
    chunks the first chunk's finding is reported, where the one-piece check reported a payload
    edit anywhere before a chain break; the log fails either way. The proof tree fetch is
    chunked the same way, with its conversion in the worker thread.
  - The warm-up starts 90 s after startup plus a random 0 to 30 s per process, so it does not
    overlap the container switch or the anchor job's run at worker start.
  - API processes take turns: a session-level Postgres advisory lock on a connection of its own,
    taken by polling `pg_try_advisory_lock` (no statement waits past the command timeout) and
    released in `finally` (the connection is discarded if the release fails). A process that
    finds the lock taken waits and then warms its own caches; it never skips.
  - "warmup done" logs `max_loop_lag_s`, the worst overshoot of a 0.5 s sleep during the
    warm-up, and `waited_s`, the time spent waiting for the turn.
  - `tree_cache._build` and `verify_appended` only read the entry they grow from and return a
    new entry and tree, so a proof request reading the shared entry during an extension in a
    worker thread is safe (checked for PR #25; pinned by tests).
  - Timings, the same 100,004 event log on the laptop (`test_large_log.py`, one run): the
    warm-up of the clinic took 10.25 s with a worst event loop lag of 0.293 s, health answered
    within 0.295 s; the full audit check took 8.82 s, with rows appended since 0.25 s.
- The records check reads and decrypts every committed row of the clinic when it is not cached.
  Not measured.
- The records check cache can be stale between checkpoints: a row changed after the cached result
  shows up only after the next checkpoint (normally within 15 minutes). The single-record check
  is never cached.
- The web button's role rules mirror `policy.yaml` by hand; if the policy changes, the web test
  that compares them fails until the mirror is updated.
- A load-test copy skips version writes, as it skips access logging. A load run against this code
  "with recording" also writes version leaves, so it is not comparable with the committed
  `experiments/results/load` run, which predates this change.
- Old app versions run against the migrated schema (both migrations are additive for them), but
  rows they write get no version until the backfill runs again.
- No change to `packages/e2d-core`, `sim/`, `experiments/`, the contracts or any committed result.
  Anchoring snapshot B and the tamper study results are unaffected (see the CHANGELOG Deviations
  entry of 27 November 2026).
