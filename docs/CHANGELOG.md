# Changelog

## Unreleased

### Deviations

Changes that depart from docs/SPEC.md, from what the experiments did, or from an earlier ADR,
each with its date, reason and effect. Deviations from the registered experiment plan made before
this heading existed are in section 9 of experiments/PREREGISTRATION.md.

- **27 and 28 November 2026: record versions deployed to the live demo (v0.1.8 to v0.1.11),
  backfill of older records.** Reason: a record of what ran on the live database and
  when, as the RUNBOOK "Record integrity" steps ask. Times are UTC (IST is UTC+05:30). The
  response times below were taken from the laptop by one-off clients during the deploy checks,
  not by a script in this repo, and are single readings.
  - v0.1.8 (PR #23, migrations 0008 and 0009): deploy run 15:33:52 to 15:39:20 UTC on 27
    November; the new API served from about 15:38 UTC. Migration 0009's duplicate `parent_id`
    guard passed (the deploy would have stopped otherwise). Records check before the backfill
    (15:40:31 UTC): Clinic A 1,892 records, all `missing_version`; Clinic B 1,795, all
    `missing_version`.
  - Backfill (`app.scripts.backfill_record_versions --apply`) ran 15:41:06 to 15:41:12 UTC.
    Versions added, Clinic A: vital 1,684, note 79, prescription 71, lab order 28, lab result 26,
    condition 3, allergy 1 (1,892). Clinic B: vital 1,608, note 77, prescription 66, lab order
    20, lab result 19, condition 4, allergy 1 (1,795). The dry run afterwards printed only zeros.
    Records check after the next checkpoint and anchor (15:57:27 UTC): Clinic A 1,892 `match`
    (1,892 backfilled, tree size 84,738), Clinic B 1,795 `match` (1,795 backfilled, tree size
    80,788), no `pending`, `mismatch`, `missing_version` or `missing_row`.
  - Backfilled records are covered only from 15:41 UTC on 27 November 2026 (`covered_since`
    15:41:11 UTC): a change made to them before that time cannot be detected.
  - The integrity check failed on v0.1.8: `GET /records/{type}/{id}/integrity` answered 502,
    because it re-hashed the clinic's whole log (about 84,700 events) inside the event loop and
    uvicorn ended the worker after it missed its 5 second health ping. The live demo ran v0.1.8
    with this broken check from about 15:38 UTC on 27 November until the v0.1.9 deploy at
    11:23 UTC on 28 November. Fix in PR #24: proofs from the stored leaf hashes through a cache,
    the full check in a worker thread, `--timeout-worker-healthcheck 30`.
  - CI delay: CI on main after PR #24 (943e0a6) failed twice on 27 November because GitHub
    answered 504 while the `python` and `contracts` jobs downloaded the Foundry toolchain; no
    test ran. A rerun on 28 November at 11:10 UTC passed, so v0.1.9 waited about 17 hours. No CI
    change was made.
  - v0.1.9: tag at 11:18:28 UTC, deploy run 11:18:30 to 11:23:49 UTC on 28 November, between
    OPD sessions. No 502, and no API worker restart during the checks. First calls after the
    deploy were slow: the integrity check of a note took 5.88 s (empty cache) and the admin audit
    page 14.39 s (full check of about 86,000 events on the VM); the lab result and the vital
    checks then took 0.33 s and 0.28 s, and the audit page 0.27 s. All three records were
    `match` under a confirmed Amoy anchor (tree size 86,066,
    https://amoy.polygonscan.com/tx/0xa940b1f1cec5f00cb65dad16388db8a6ef3bca95076ad2a650aaae9a68b59a17).
  - Patient receipt check: patients sign in with a code sent by email, so no HTTP sign-in as a
    patient was possible from the laptop. One receipt for the Clinic A demo patient was built
    inside the API container with the same service function the receipt endpoint calls, in a
    transaction that was rolled back, so nothing was written to the live log: 1.45 s in a fresh
    process, and the browser-equivalent check (payload hash, leaf hash, inclusion proof to the
    signed root) passed.
  - Browser check on v0.1.9: the demo nurse opened a patient and pressed "Check this record" on
    the newest vital: "Verified", every step Pass, including the chain anchor and the registered
    clinic key.
  - v0.1.10 (PR #25, startup warm-up and append-only audit check): tag at 16:41:14 UTC, deploy run
    16:41:16 to 16:46:51 UTC on 28 November, after the evening OPD session. Incident: both API
    workers started their warm-up at 16:45:51 UTC and both were ended by uvicorn about 82 s later
    ("Child process [7] died", then "[8] died", around 16:47 UTC), most likely for missing the 30 s
    health ping: dmesg ruled out an out-of-memory kill, but the cause was not proven. Load average
    4.14 on 2 vCPUs, about 930 MB of swap in use, and the anchor job's full check ran at the same
    time. The replacement workers (processes 155 and 215) warmed in 46.7 s and 56.9 s. Caddy logged
    no 502 outside the container switch (12 on `/ready`, 16:45:26 to 16:45:50 UTC). Cause and fix:
    ADR 0011.
  - First calls on v0.1.10 at 17:21 UTC, as a new client, with the caches warmed by the
    replacement workers 155 and 215 (not the original ones): integrity of a different note
    1.71 s, lab result 0.22 s, vital 0.21 s, admin audit page 2.97 s (then 0.21 s); all three
    records `match` under a confirmed Amoy anchor (tree size 88,107,
    https://amoy.polygonscan.com/tx/0xf460a9e1d9fdc8aa065f87e4c5cab58b0e2314617e989ffa06346416a79a47d3).
  - v0.1.11 (PR #26, chunked full check, delayed warm-up, turns): tag at 18:15:06 UTC, deploy
    run 18:15:08 to 18:20:50 UTC on 28 November. No "Child process died" line. The two warm-ups
    ran one after the other: the first from 18:21:54 to 18:22:09 UTC (16.5 s, waited 0.29 s for
    its turn, worst event loop lag 3.54 s), the second from 18:22:10 to 18:22:30 UTC (26.1 s,
    waited 6.28 s, worst lag 3.82 s). The lag stayed far below the 30 s health ping but is
    larger than on the laptop (0.29 s, ADR 0011). First calls at 18:32 UTC, as a new client:
    integrity of a note not checked before 1.92 s, lab result 0.33 s, vital 0.22 s, admin audit
    page 4.17 s (then 0.24 s); all three records `match` under a confirmed Amoy anchor (tree
    size 88,110,
    https://amoy.polygonscan.com/tx/0xb35452813ff3b8d1cdd9f591aa6d74d80cc5c43e2d2458730b145b6205ab5543).
    VM memory (`free -m`, used / available MB, swap used) and load average: before the deploy
    594 / 292, swap 951, load 0.31; after the warm-ups 536 / 351, swap 781, load 0.30; after the
    checks 458 / 428, swap 814, load 0.36.
  - Effect on the registered results and the anchoring study: none. Snapshot B was committed on
    24 November; `experiments/results/anchoring/live/` was not re-taken.

- **17 November 2026: sign-in limits in the database (migration 0007, ADR 0003 amended).**
  Reason: the limits were counted in each API process's memory, so with 2 workers each was
  counted per worker, and a restart cleared them (`docs/APP_GAPS.md` 31); and the API believed
  X-Forwarded-For from any peer. What changes against SPEC 4 ("slowapi, in-memory, single VM"):
  - Login per IP, email codes per address, authenticator attempts per user and the password
    lockout are counted in the new table `rate_counters`. Search, export and print stay in memory.
  - Per IP, password sign-in and the authenticator check allow 20 per minute (SPEC 4 says
    5/min/IP). Reason: staff of one clinic often share one router address, and 5 a minute
    would block a clinic opening for the day. Guessing one account is still limited by the
    per-account lockout (5 in 15 minutes) and the authenticator attempts (5 per user in 15
    minutes), which are unchanged. Email code requests, email code checks and password
    changes stay at 5 per minute per IP.
  - New limit: email code requests, 5 per minute per IP. Over the per-address limit an email
    code request now answers 202 and sends nothing (it answered 429).
  - The lockout counts each attempt before the password is checked.
  - New setting `TRUSTED_PROXY_IPS`; Caddy has a fixed address on a fixed compose subnet.
  - SPEC 4 is edited in the local copy only (SPEC.md is not in the repository).
  - Effect on the registered results: none. `sim/`, `packages/e2d-core`, `experiments/configs`,
    `experiments/results/v1` and the pre-registration are not touched.

- **17 November 2026: last accepted authenticator step in the database (migration 0006, ADR
  0003 amended).** Reason: each TOTP step was accepted once per user only within one API
  process, and the API runs 2 workers (SPEC 2), so a code could be accepted once per worker, and
  again after a restart (`docs/APP_GAPS.md` 30). What changes:
  - `mfa_secrets` gains `last_step bigint NULL`, now listed in SPEC 3.1.
  - A code is accepted only if one conditional update moves `last_step` forward; the in-memory
    `_last_step` is removed. ADR 0003's decision to keep TOTP replay state in memory is replaced.
  - The accepted window is unchanged: the current step or one either side.
  - Effect on the registered results: none. `sim/`, `packages/e2d-core`, `experiments/configs`,
    `experiments/results/v1` and the pre-registration are not touched.

- **16 November 2026: statement-time stamps and one clock (migration 0005, ADR 0008).**
  Reason: evidence rows and status changes were stamped with the transaction's start time
  (`now()`), so a row created, or a status set, after an access in the same request was dated
  before the access; and four workflow times came from the API host's clock while access times
  come from the database's, so explanation tie-breaks depended on the offset between the two
  (the gated count of the same test scenario changed from run to run). What changes:
  - The `created_at` of `patients`, `appointments`, `queue_tokens`, `encounters`, `referrals`,
    `care_team_assignments`, `invoices`, `lab_orders`, `shifts`, `schedules`, `clinical_notes`,
    `prescriptions` and `vitals`, and `status_events.at`, `vitals.recorded_at`,
    `lab_results.resulted_at` and `break_glass_events.at`, default to `clock_timestamp()`.
    Audit and anchoring timestamps are unchanged.
  - The walk-in slot, the care team start and end, and the clinic's today use the database clock.
  - Rows written before migration 0005 keep their transaction-time stamps; only new rows are
    stamped at statement time.
  - The simulator already stamps each event at its own instant, so this change brings the
    product's timestamps closer to what the experiments assume. It does not change any v1
    input: `sim/`, `packages/e2d-core`, `experiments/configs`, `experiments/results/v1` and the
    pre-registration are untouched.

- **13 November 2026: daily final alert list (ADR 0008, amended).** Reason: the product never
  computed the two late forgery flags (`no_progress`, `cancelled_after_access`), and it raised
  alerts one access at a time against a calibrated threshold, so its alerts were not the ranking
  the registered E2D results describe (forgery flags as of 24 hours after each access, top B per
  clinic day). What changes against the experiments and the earlier design:
  - Two stages. The per-minute scorer still raises provisional alerts. A daily job makes each
    clinic day's final list once every access of the day is 24 hours old; it adds alerts and
    retires unreviewed provisional ones, and never changes a reviewed alert.
  - Delay. A day becomes due at 00:00 clinic time two days after it, so an access reaches the
    final list 24 hours (access at 23:59:59) to 48 hours (access at 00:00) later, 28 hours for an
    access at 20:00 and 38.5 hours for one at 09:30, plus up to one worker tick (60 s) and the
    job's run time. The paper times every E2D alert at 24 hours.
  - Training window. The registered runs fit one model per clinic on days 1 to 120 and score days
    121 to 180. The product fits a final model for each day D on the gated staff accesses of the
    30 days before D (per clinic with at least 500 rows, otherwise one model over all clinics, as
    in the experiments), with seed 0; the experiments seed each run with its index. The 30-day
    window is the one SPEC 5.5 names.
  - Late flags. The experiments re-explain every access from the final data as of 24 hours
    after it and take the late flags of whatever evidence that picks. On live data the product
    computes the late flags for the evidence that explained the access when it happened (its
    stored explanation), as of 24 hours after it, and does not choose the template again. The
    two can differ only when later rows would change the chosen evidence (for example a token
    assigned to the nurse after her access). On the parity test's SaathiBench run, 0 of 5,447
    accesses change template or evidence between the access time and 24 hours later, and the
    product's late flags equal the experiments' for every staff access of the days it ranks
    (`infra/demo/tests/test_daily_parity.py`, which counts and checks both). The flags stay
    undecided only if the named record cannot be found; those accesses are listed in the daily
    audit event. Accesses whose evidence the late flags do not look at (queue token,
    registration, typed reason, break-glass) are counted as not applicable.
  - Naming. The product's fallback scorer is now called the starter rules in code, API values,
    docs and UI (`scorer: "starter_rules"`; alerts raised earlier keep `"rules"`). Its rules,
    points, threshold and version hash are unchanged. SPEC 1.2 still says "Rules baseline
    running"; SPEC is not changed here.
  - Data. No schema change: the stage is under `features.lifecycle`, the recomputed flags under
    `features.late_flags`, and each finalised or skipped day writes one audit event of the new
    kind `detect_daily`. The feature cache is a file in `MODEL_DIR`.
  - Effect on the registered results: none. `sim/`, `packages/e2d-core`, `experiments/configs`,
    `experiments/results/v1` and the pre-registration are not touched, so no v1 number can change.

- **24 November 2026: staff password recovery (ADR 0010, ADR 0009 table amended).** Reason:
  staff who forgot their password could only ask the platform team; `docs/PROGRESS.md` listed
  recovery as an open item. What changes against SPEC:
  - SPEC 1.2 (Identity) does not list password recovery; it is added for staff only.
  - SPEC 4 lists every rate limit; two endpoints are added, each 5 per minute per IP, and reset
    links are limited to 3 an hour per email (over it the request still answers 202).
  - `docs/SECURITY_CHECKLIST.md` 2.5.6 had kept recovery out because a flow by email alone would
    weaken the two-factor staff login. The flow added here asks for the authenticator code when
    the account has one, so that reason no longer holds; 2.5.1, 2.5.3 and 2.5.6 are updated.
  - Data: no schema change. Reset links are rows in `email_otps` with purpose `password_reset`,
    hashed under the new derived key label `healthsaathi/password-reset/v1`.
  - SPEC 1.2 and 4 are edited in the local copy only (SPEC.md is not in the repository).
  - Effect on the registered results: none. `sim/`, `packages/e2d-core`, `experiments/configs`,
    `experiments/results/v1` and the pre-registration are not touched.

- **25 November 2026: the v0.1.7 history catch-up used a 400-day window.** Reason: 400 was the
  RUNBOOK's example, and the job finalises every due day in its window, not only days with
  accesses. What happened on the live demo (read-only queries, 25 November 2026, 13:09 UTC):
  - Clinic A got 347 empty final lists, dated 2025-10-20 to 2026-10-01, before its first staff
    access (2 October 2026). Clinic B got 346, dated 2025-10-20 to 2026-09-30 (first staff access
    1 October 2026). Each has a `detect_daily` audit event, inside a tree size with confirmed
    Amoy and GitHub anchors.
  - Each clinic has 400 `detect_daily` events. With no staff access that day: 354 for clinic A
    and 353 for clinic B. The other 7 of each are days after the first access with no staff
    access.
  - `audit_events` held 145,057 rows at 10:02:44 UTC, before the deploy, and 147,755 at 13:09:01
    UTC. Of the 2,698 new rows 800 are `detect_daily` and 1,898 are of other kinds.
  - The log is append-only, so these events stay.
  - Effect: none on anchoring snapshot B, which was taken before (24 November 2026, 19:03:34
    UTC). None on any alert: the 693 entries before the first access have 0 staff accesses and
    empty final, added, finalised and retired lists.

- **27 November 2026: clinical record versions in the audit log (migrations 0008 and 0009,
  ADR 0011).** Reason: the ledger covered accesses, not record contents
  (`docs/record-integrity-audit.md`). What changes against SPEC:
  - SPEC 3.1: new table `record_versions`; unique `parent_id` on `clinical_notes` and
    `prescriptions`. SPEC 3.2: `app_rw` has SELECT and INSERT only on `record_versions`, no
    UPDATE on `vitals` and `documents`, and UPDATE of `released_at` only on `lab_results`.
  - SPEC 6: a second leaf type, `record_version`, in the same per-clinic log. Leaf hashing,
    the hash chain, signed tree heads and every witness are unchanged.
  - SPEC 10: "tamper-evident" is the wording for the record claim.
  - SPEC is edited in the local copy only (SPEC.md is not in the repository).
  - Effect on the registered results: none. `sim/`, `packages/e2d-core`, `experiments/` and the
    pre-registration are not touched; `e2d_core.ledger.jcs.canonicalize` is imported only.
  - Effect on anchoring snapshot B (24 November 2026): none. Its committed files in
    `experiments/results/anchoring/live` and everything derived from them are read as they are.
    Any later snapshot must go to a new folder, not `live/`, and must report `record_version`
    leaves separately: the study's events query counts every audit event kind, so record leaves
    would change its event counts and rewrite windows.
  - Effect on the tamper study: none. `GET /api/v1/audit/status` and the function it calls are
    unchanged in behaviour (`experiments/results/anchoring/tamper` stays as it is).
  - New results folder `experiments/results/record-integrity/` for the record tamper demo
    (`make record-tamper-demo`). No existing result or config under `experiments/` is changed.
  - Effect on the load test: a load-test copy skips version writes like it skips access logging,
    but a new run "with recording" also writes version leaves, so it is not comparable with the
    committed `experiments/results/load` run.

### Safe warm-up: chunked full check, delayed start, turns (fix for the v0.1.10 worker restarts)

- On v0.1.10 both API workers were ended by uvicorn about 82 s into their warm-up (around 16:47 UTC
  on 28 November), most likely for missing the 30 s health ping: dmesg ruled out an out-of-memory
  kill, but the cause was not proven (load 4.14 on 2 vCPUs, about 930 MB swap, the anchor job's full
  check at the same time). Replacements warmed in 46.7 s and 56.9 s; no user-facing 502 outside the
  container switch. Details in ADR 0011.
- `app/ledger/checkpoint.py`: the full check (`load_tree`, `verify_log`, `verify_appended`)
  runs in chunks of 10,000 rows, each converted and checked in a worker thread and chained from
  the last chunk's chain hash; payloads are never all in memory. Same findings for an edited or
  deleted row as before.
- `app/ledger/tree_cache.py`: the leaf fetch is chunked and converted in the worker thread.
- `app/anchor/warmup.py`: starts 90 s after startup plus 0 to 30 s at random (0 in tests); API
  processes take turns through a Postgres advisory lock (waiting, never skipping); "warmup done"
  logs `max_loop_lag_s` and `waited_s`.
- Tests: `apps/api/tests/ledger/test_chunked_check.py` (same tree over several chunks, an edited
  row in the middle chunk and a deleted row at a chunk boundary give the same messages, an
  extension leaves the old entry unchanged); `test_warmup.py` (two warm-ups take turns and both
  fill their caches, the lock is released after a failure, the delay, the loop lag);
  `test_tree_cache.py` (`_build` never changes the entry it grows from); `test_large_log.py`
  asserts the worst loop lag during the warm-up is under 1 s.

### Startup warm-up and append-only audit check (fix for slow first calls on v0.1.9)

- On v0.1.9 the 502 was gone, but the first integrity check after the deploy took 5.88 s and the
  first admin audit page 14.39 s on the VM (about 86,000 events per clinic; timed from the laptop
  by a one-off client, not a script in this repo). Both caches are per API process and empty
  after a start.
- `app/anchor/warmup.py`: each API process starts a background task that, clinic by clinic,
  builds the proof tree up to the latest checkpoint and runs the full audit check once. Startup
  and `/ready` do not wait for it; it logs "warmup start" and "warmup done" with seconds per
  clinic; a failure is logged and ignored. Skipped with `APP_ENV=test` unless a test turns it on.
- `app/anchor/receipts.py` `verified_tree`: when the log only grew since the last check (the
  verified rows still have the same count and highest xmin), only the new rows are checked and
  the tree is extended. Before, any new access event (every patient-data read writes one) made
  the next audit page re-run the full check. An edit to a verified row still runs the full check.
- `app/ledger/checkpoint.py`: `verify_log` and `verify_appended` (the full check up to a seq, and
  the check of appended rows from the last verified chain hash); `load_tree` is unchanged.
- Tests: `apps/api/tests/anchor/test_warmup.py` (warm-up fills both caches; requests after it
  fetch no leaves and run no full check; appended rows checked alone give the full check's root;
  a changed appended row fails; an edit to a verified row forces the full check; a warm-up error
  does not stop startup; `/ready` answers while the warm-up runs; skipped in tests by default).
  `test_large_log.py` also times the appended-row check and the warm-up (ADR 0011).

### Proofs without re-hashing the log (fix for the 502 after v0.1.8)

- After the v0.1.8 deploy, `GET /api/v1/records/{record_type}/{record_id}/integrity` answered 502
  on the live demo: it re-hashed the clinic's whole log (about 84,700 events) inside the event
  loop, and uvicorn killed the worker when it missed its 5 s health ping. Patient receipts and
  the admin audit page did the same full re-hash on every request.
- Integrity check and receipts: inclusion proofs come from the stored `payload_hash` column,
  only up to the checkpoint's size, through a per-process cache of the newest tree per clinic
  that is extended for a newer checkpoint (`app/ledger/tree_cache.py`). The integrity check also
  checks each record proof against its checkpoint's signed root and re-hashes the record's own
  leaves, so a rewritten log is still a `mismatch`.
- Full verification stays in the anchor job, checkpoint signing and the admin audit page:
  `load_tree` now decodes and hashes in a worker thread, and the audit page reuses its result
  while the log is unchanged (rows, highest seq, highest xmin), so a database edit is checked on
  the next refresh. The records check scan also runs in a worker thread.
- Other request paths checked and left as they are: FHIR export, portal export, the chart and the
  alert lists work on one patient or one day.
- Prod API: `--timeout-worker-healthcheck 30` (`infra/docker-compose.prod.yml`), a safety margin.
- Tests: `apps/api/tests/anchor/test_large_log.py` (100,000 events; integrity, receipt and audit
  status correct, health answered within 1 s while they ran; timings in ADR 0011),
  `apps/api/tests/ledger/test_tree_cache.py` (proofs equal the full re-hash, cache reuse and
  extension, tampered `payload_hash` fails the browser check, memory of a 100,000 leaf tree).

### Clinical record versions, part 2: on-demand records check, browser check, web, tamper demo

- `GET /api/v1/audit/records-status` (clinic admin): record counts per verdict, computed when
  asked and reused per (clinic, latest checkpoint size, chain-anchored size). `GET
  /api/v1/audit/status` no longer reads clinical tables, so the 30 second refresh and the tamper
  study behave as before. The admin "Audit log" tab has "Run records check" and shows when the
  result is from.
- The integrity check also fails (`mismatch`) when the log's root at a proof's checkpoint size is
  no longer that checkpoint's signed root: a version, its leaf and the hash chain rewritten after
  an anchor. Found with the record tamper demo (case 3), where only the browser check caught it.
- `packages/receipt-verify`: `commitment()`, `verifyRecordCheck()` (each version's leaf, inclusion
  proof and signed head; the newest commitment against its content), `checkRecordAnchor()`.
  Vectors from `app.scripts.record_vectors` (`make record-vectors`) in
  `packages/receipt-verify/test/record-vectors.json`; a Python test checks the file and pins the
  unchanged e2d-core ledger vectors.
- Web: "Check this record" on chart and portal record views, only for roles `policy.yaml` lets
  view the record; the browser's own verdict per version, backfilled and covered-since shown,
  pending explained, chain transaction link, download for `/verify` (which now accepts record
  check files). English and Hindi strings; "tamper-evident" wording (a web test checks the banned
  words are absent).
- `make record-tamper-demo` (`app/scripts/record_tamper_demo.py`): five cases on local anvil and
  a local witness, results in `experiments/results/record-integrity/tamper.json`. In the run
  committed with this change: the control passed every check; a row changed in place and a
  deleted row were caught by the API and the browser check; a row rewritten with its commitment,
  leaf and later hashes was caught by the API, the browser check, the next anchor (refused) and
  the witness; a row rewritten the same way before its first anchor was caught by nothing, as
  ADR 0011 states.
- Demo e2e: `apps/web/e2e-demo/record-tamper.spec.ts` (project `record-tamper`, after `tamper`).
- Docs: ADR 0011 (part 2), `docs/USER_GUIDE.md` ("Checking a record"), `docs/DEMO_SCRIPT.md`
  (section 8), `docs/RUNBOOK.md` (records check and deploy order).

### Clinical record versions (blockchain-anchored medical record integrity, backend)

- Every write that changes the clinical record now commits the new version in the same
  transaction: a `record_versions` row (random 32-byte salt and
  commitment = SHA-256(salt || JCS(content))) and a `record_version` audit leaf with ids and the
  commitment only (`apps/api/app/ledger/records.py`). Signed notes and prescriptions on sign;
  vitals, documents and lab orders on insert; lab results on insert and release; allergies and
  conditions on insert and on each status change. Content schemas `<type>/v1`. ADR 0011.
- Migration 0008: `record_versions` (append-only trigger, app role SELECT and INSERT only, RLS,
  clinic-scoped keys) and a partial index on `audit_events (payload ->> 'record_id')` for
  `record_version` leaves.
- Migration 0009: vitals and documents append-only; lab_results allows only setting
  `released_at` once; unique `parent_id` for notes and prescriptions, behind a guard that stops
  the migration if duplicates already exist. A concurrent second version answers 409.
- `GET /api/v1/records/{record_type}/{record_id}/integrity`: verdict `match`, `pending`,
  `mismatch`, `missing_version` or `missing_row`, and per version the content, salt, leaf,
  inclusion proof, signed tree head and anchors. Recorded through `record_and_explain()`.
- Admin record counts: see part 2 below (`GET /api/v1/audit/records-status`).
- The choice of checkpoint for a proof moved to `app/anchor/proofs.py`, shared by receipts and
  the integrity check. Receipt behaviour is unchanged.
- Lab result values that canonical JSON cannot encode (NaN, Infinity, integers past 2^53) are
  refused with 422 `bad-values`.
- `make backfill-record-versions` (dry run unless `ARGS="--apply"`): version 1 for rows written
  before this change, marked backfilled in the row and the leaf; idempotent. Not run against the
  live database; see `docs/RUNBOOK.md`, "Record integrity".
- Tests: `apps/api/tests/records/test_record_integrity.py`,
  `apps/api/tests/ledger/test_record_leaves.py` (including a fixed log whose root, computed with
  the code at main 61692ec, is unchanged), `apps/api/tests/db/test_record_hardening.py`; the RLS
  suite covers the new table.
- `apps/web/src/lib/api/openapi.json` and `schema.d.ts` regenerated. No web screen yet.

### Daily list starts at the first staff access

- `app/detect/daily.py`: a day before the clinic's first staff access (clinic time) is neither
  finalised nor skipped, in the `--daily` command and in the worker tick, and a clinic with no
  staff access has nothing due. Days without accesses after the first one still get their (empty)
  final list. ADR 0008 amended. Not in v0.1.7; the empty lists it wrote stay (see Deviations).
  Tests in `apps/api/tests/detect/test_daily.py`: a 400-day catch-up, the worker's capped call,
  a clinic with no staff access, and the local day of the first access.
- `docs/RUNBOOK.md`: set `DETECT_CATCH_UP_DAYS` in the VM `.env` before the tag, and back to 7 after.

### Docs: v0.1.7 deploy

- `docs/RUNBOOK.md`: v0.1.7 was deployed on 25 November 2026 at 10:48:59 UTC (16:18:59 IST);
  remove the legacy invite check on or after 2 December 2026. "Fixed network" now records that
  Docker Compose v5.6.1 tried to remove the old `default` network and failed while containers
  were attached, that re-running the failed job alone then worked (downtime not measured, at
  most 44 seconds from the deploy log), and that a manual rollback to v0.1.6 needs the compose
  file now on the VM, not the old one. "First deploy of the daily final list" now gives the
  catch-up window as (today minus the first access date) plus 2 days, and why.

### Anchoring snapshot B

- Snapshot B of the live demo, taken 24 November 2026 at 19:03:34 UTC (25 November, 00:33 IST)
  with a read-only session through the SSH tunnel: `experiments/results/anchoring/live`
  (events, checkpoints and receipts: positions, times, tree sizes and transaction references
  only), enriched with block times and gas from the public Amoy RPC and Blockstream. Snapshot A
  (18 November) was not taken.
- `python -m e2d_experiments.anchoring cadence`, `bench` and `report` rewrote
  `experiments/results/anchoring/cadence`, `experiments/results/anchoring/bench`,
  `paper/tables/anchoring_*.tex` and `paper/figures/fig_rewrite_window.{pdf,png}`.
  `bench-receipts` was not run, so `apps/web/public/bench/receipts.json` is unchanged.
- New `python -m e2d_experiments.anchoring.summary`: for one study period, anchors per clinic and
  witness, gas per clinic, every gap between anchors longer than 30 minutes, and the events after
  14 days, reusing the study's own functions. Output: `experiments/results/anchoring/summary_clean.json`.
  Tests in `experiments/tests/test_anchoring.py`.
- `anchoring_gas.tex` now has one row per study period (by the time each anchor was sent) and
  the Besu bench row, like the windows table. The two first anchors of the clinics (85,639 gas,
  sent before the first period) are left out, as events outside every period are in the windows
  table. Test: `test_gas_table_has_one_row_per_period_and_the_bench_row`. The snapshot data is
  unchanged.
- `docs/PROGRESS.md` explains the 85,639 maximum and the Amoy lag of the timer-working period
  (15 checkpoints with no Amoy receipt, on 2 and 4 November; the cause of the failed sends is not
  proven), and records the clinic ids.

### Staff password recovery

- "Forgot password?" on the staff sign-in page (`/forgot-password`).
  `POST /api/v1/auth/password-reset/request` answers 202 with the same body for every email,
  straight after the per-IP limit; the rest runs in a background task. A link goes only to an
  active user with a password and an active staff membership; patients and invited people
  without a password get nothing.
- The link is `/reset-password#email=...&token=...`: the token is in the fragment, never sent to
  a server, and the page removes it from the address bar at once. 30 minutes, single use, stored
  only as a keyed hash (derived key `healthsaathi/password-reset/v1`); a new link cancels older
  ones under a lock on the user row.
- `POST /api/v1/auth/password-reset/confirm` sets the new password. A person with an
  authenticator also gives a current code (single-use step claim and attempt limit as at
  sign-in); a wrong or reused code gets the same 400 `invalid-reset-link` as a bad link and
  leaves the link unused; a missing code gets 400 `authenticator-code-required`. Two requests
  with one link at once succeed once.
- After a reset every session is signed out, the password lockout is cleared, and an email says
  the password was changed. The next sign-in still asks for the authenticator (or its setup).
- Limits in `rate_counters`: 5 a minute per IP for each endpoint, 3 links an hour per email.
- Audit: kind `staff`, `{type: "password_reset", action: "requested" | "completed", at,
  user_id}` in each of the person's clinics, without email, token, password or address. None for
  unknown emails.
- English and Hindi; the browser test runs at 360 px.
- Tests: `tests/identity/test_password_reset.py`, `tests/test_keys.py`,
  `apps/web/test/passwordReset.test.tsx`, `apps/web/e2e/password-reset.spec.ts`.
- Docs: ADR 0010, USER_GUIDE, APP_GAPS 36 fixed and 37 open, SECURITY_CHECKLIST 2.5.1, 2.5.3,
  2.5.6.

### Send a staff invite again

- `POST /api/v1/staff/members/{membership_id}/invite` (clinic admin, own clinic): for a member
  with an active membership and no password, every open invite for that email is marked used
  and a new one is issued (derived invite key, 72 hours), under a row lock on the membership, so
  two requests at once leave exactly one valid link. 404 `membership-not-found` for another
  clinic's or a patient membership, 409 `membership-inactive`, 409 `already-has-password`.
  Database limits: 3 an hour per membership, 20 an hour per admin.
- The first invite and each resend write one audit event of the new kind `staff`
  (`staff_invite`, action `invite` or `invite_again`, membership, user, role, by), in the same
  transaction, without the email address. Receipts, the daily job, the detection loader and the
  research view ignore it (tested).
- If the invite email cannot be sent, both the first invite and a resend answer 502
  `invite-email-failed`; the invite row stays and the next resend replaces it.
- The staff list returns `password_set` (yes or no only). The Staff tab shows "No password yet"
  and "Send invite again" (disabled while sending) with a page-level confirmation that only the
  newest link works. English and Hindi.
- Sending an invite again marks every open invite for that email used, including one sent by
  another clinic. That clinic's link stops working; the person can still join with the newest
  link, which sets one password for all their memberships; nothing is revealed across clinics.
- Tests: `tests/identity/test_invite_again.py`, `apps/web/e2e/staff-invite.spec.ts`.
- Docs: RUNBOOK (invites are sent again after an `OTP_HMAC_KEY` rotation), APP_GAPS 35 fixed.

### One derived key per use of OTP_HMAC_KEY

- `app/core/keys.py`: HKDF-SHA256 (RFC 5869) from `OTP_HMAC_KEY`, salt `healthsaathi/keys`, one
  versioned label per use: email codes, invites, access log IP hash, consent commitments and rate
  counters (v2). No new environment variables (ADR 0009).
- Cutover at the first deploy with this change: email codes sent before it fail (10 minutes);
  invites sent before it keep working through `_legacy_invite_hash`, removed 7 days after that
  deploy (`docs/RUNBOOK.md`); rate counts start again once; old `access_events.ip_hash` and
  `consents.salt_hash` rows are never rewritten, and `verify_commitment` checks the derived key,
  then the raw key.
- Not changed: `JWT_SECRET`, `DATA_KEYS`, `LEDGER_SIGNING_SEED`, refresh tokens. Nobody is signed
  out and no stored data becomes unreadable.
- Tests: `tests/test_keys.py` (RFC 5869 test case 1, each label against a separate HKDF written
  with `hmac`, keys differ, nothing in logs or reprs), `tests/test_key_separation.py`.
- Docs: ADR 0009 (new), ADR 0003, THREAT_MODEL, SECURITY_CHECKLIST 6.2.2, 6.4.1 and 6.4.2,
  RUNBOOK (rotating `OTP_HMAC_KEY`, removing the legacy invite check), APP_GAPS 34 fixed,
  APP_GAPS 35 added (invites cannot be sent again).

### Default rate limit applied

- The SPEC 4 default limit (120 requests a minute) limited nothing: slowapi's middleware could
  not find the routes inside FastAPI 0.142's included routers (`docs/APP_GAPS.md` 32). A small
  ASGI middleware (`DefaultRateLimitMiddleware`) now counts every request, per user for a valid
  access token and per client IP otherwise; login challenge and enrolment tokens count as no
  token. Health checks, WebSockets and OPTIONS are skipped. In memory, per worker.
  SlowAPIMiddleware and slowapi's `default_limits` are removed; the search, export and print
  decorators work without them.
- Every 429 now has a Retry-After header (default, search, export, print, sign-in limits and the
  lockout).
- Web: the query client options moved to `src/lib/queryClient.ts`; a test shows a 429 is shown
  with the rate limit message and not retried.
- Docs: SECURITY_CHECKLIST 2.2.1 and 11.1.2, THREAT_MODEL, ADR 0003 (with the demo
  measurement), APP_GAPS 32 fixed.
- `make demo-measure` (`apps/web/e2e-demo/measure/requests.spec.ts`): requests per minute per
  user on the running demo, the source of the numbers in ADR 0003. It runs only in the Playwright
  project "measure", which exists only when `DEMO_MEASURE=1`, so `make demo-e2e` never runs it.

### Sign-in limits shared by API workers

- `app/core/counters.py` and migration 0007 (`rate_counters`): fixed-window counters, one atomic
  statement per hit, on the database clock, keys HMAC'd with a derived key. Fails closed (503).
- `ratelimit.hit()` and `allow()` are async and use the counters; `per_ip()` is a route
  dependency for login, authenticator check, email code request and check, and password change.
  `identity/lockout.py` counts first and clears on a correct password.
- The worker deletes ended windows every minute.
- The app applies proxy headers itself, only from `TRUSTED_PROXY_IPS`; uvicorn runs with
  `--no-proxy-headers`. The prod and demo compose files give Caddy a fixed address
  (`10.250.0.2` and `10.250.1.2`) on new networks `healthsaathi_edge` and
  `healthsaathi-demo_edge`.
- Tests: `tests/test_client_ip.py`, `tests/test_rate_counters.py`,
  `tests/identity/test_db_limits.py`, `tests/test_worker_prune.py`,
  `infra/demo/tests/test_proxy_trust.py`.
- Docs: SECURITY_CHECKLIST 2.2.1 and 11.1.2, THREAT_MODEL, ADR 0003, RUNBOOK (DNS only, fixed
  network), APP_GAPS 31 fixed and 32 to 34 added (33, Render staging, accepted).
- `FORWARDED_ALLOW_IPS` stays in the compose files, set to Caddy's address only, so rolling
  back to an older image keeps real client IPs. uvicorn runs with `--no-proxy-headers` in the
  image, the demo, the dev compose file, the native demo and the e2e server.
- Per IP: 20 a minute for password sign-in and the authenticator check, 5 for the rest.

### Authenticator codes work once across workers

- `identity/totp.py`: `verify()` becomes `matching_step()`, which only finds the code's step.
  `identity/service.py` `_claim_step` takes the step with one atomic update, used by
  `verify_totp` and `activate_totp`; `start_totp_enrolment` clears it with a new secret.
- Tests (`apps/api/tests/identity/test_single_use.py`), each running two attempts at once on
  separate database sessions and checking that both were waiting on the same row lock: the same
  authenticator code (exactly one session), the same email code (exactly one session, one
  `used_at`), and the same refresh token (one rotation; the other is treated as reuse and the
  whole family, including the new token, is revoked). Also: a used code is refused after a
  restart, an older step after a newer one is refused, a wrong code claims nothing, and a new
  enrolment secret clears the old step.
- No code change was needed for email codes, refresh rotation or invite tokens: each already
  locks its row with `SELECT ... FOR UPDATE` before checking and updating it.
- Docs: `docs/SECURITY_CHECKLIST.md` (ASVS 2.2.1, 2.7.3, 2.8.1), `docs/THREAT_MODEL.md`,
  `docs/APP_GAPS.md` 30 fixed and 31 added (rate limits and lockout counted per API process).

### Confirmations that outlive the list

- After an alert review, the admin's alert screen shows "Reviewed: ... Moved out of the open
  list." in a page-level status region (`aria-live="polite"`) outside the alert list. The
  reviewed alert leaves the open list when it refetches, and the status line inside it used to
  go with it, sometimes before it could be read. The confirmation stays until it is dismissed or
  another alert is opened. Closing a patient report and signing out a session, which also
  remove the item from their lists, show the same kind of confirmation. English and Hindi.
- Flow 8 checks the review's API response (200, outcome misuse) and the page-level
  confirmation, and no longer checks inside an alert that can leave the list.

### Docs: authenticator code reuse

- `docs/APP_GAPS.md` 30, `docs/THREAT_MODEL.md` and `docs/SECURITY_CHECKLIST.md` (ASVS 2.8.1): a
  code is refused a second time only within one API process, and the API runs 2 workers, so a
  code can be accepted once per worker. Not fixed here; the fix (last accepted step in the
  database, one atomic update) goes on its own branch.

### Statement-time stamps and one clock

- Migration 0005: `clock_timestamp()` defaults for the timestamps the explanation engine reads
  (models: `EvidenceCreatedAtMixin`, `WorkflowMixin`); audit and anchoring stamps unchanged.
- Walk-in `slot_start` and `slot_end`, care team `starts_at` and `ends_at`, and `local_today` use
  `db_now()`; the API host's clock (`_now()`) is no longer used in the clinic service.
- Tests: `apps/api/tests/db/test_statement_time.py` (the defaults on every listed column and the
  unchanged audit ones; stored times after an access in the same request for a walk-in, a token
  change and a cancellation; the access recorded in the cancelling request gets
  `cancelled_after_access`).

### Daily final alert list

- `app/detect/daily.py`: the daily final ranking (ADR 0008). Runs from the worker after the
  per-minute scoring and by hand with `python -m app.detect.job --daily`. Session advisory lock,
  one transaction per clinic day, one `detect_daily` audit event per clinic day (finalised or
  skipped), 15-minute retry after a failed clinic. Catch-up window `DETECT_CATCH_UP_DAYS`
  (default 7; `--catch-up N` on the command line for the first run on a database with history).
  The worker caps each tick at one clinic day with accesses and 3 days of training features, so
  per-minute scoring and the anchor timer are not held up behind a long run.
- `hs_demo.seed` makes the final alert list of every loaded day that is due.
- `GET /alerts?status=open` never returns retired alerts; the open view has no retired switch,
  and its empty message no longer says every alert was reviewed when some were retired.
- `app/detect/days.py`: when a clinic day is due, and which days have their audit event.
- `app/detect/starter_rules.py`: the product's fallback scorer under its new name.
- API: alerts carry `stage`, `list_state` and `day_final`; `GET /alerts` hides retired alerts
  unless `include_retired=true`; new `GET /alerts/days/{day}` says whether a day's list is
  provisional, final or skipped, and from when it can be final.
- Web: alerts show Provisional, Final, Retired or "Reviewed, not in final list"; the one-day view
  says whether the list is final and when it will be; a switch shows retired alerts; the scorer
  name is translated. English and Hindi.
- Tests: `apps/api/tests/detect/test_daily.py` (rerun changes nothing, a reviewed provisional
  alert survives, a crash before commit leaves the day to be redone, skipped days, late flags
  computed for the stored evidence and left undecided when it is missing,
  cache rebuild, role and clinic checks, worker order) and `infra/demo/tests/test_daily_parity.py`
  (the product and the experiments' E2D path pick the same top-B set, in the same order, for the
  same SaathiBench clinic days with one fitted model, and give every staff access the same two
  late flags) and `apps/api/tests/detect/test_daily_lifecycle.py` (a day recorded through the API,
  with and without the nurse assigned to the token: undecided late flags on at most 1% of the
  accesses where the flags apply).

### Tooling

- `make demo-e2e`, `demo-videos` and `demo-code` pick the native demo only when the pid in
  `.demo/pids/api.pid` is a running process that runs the command the demo started
  (`python -m hs_demo.native alive api`), not whenever the file exists. A stale pid file from an
  earlier native demo sent a run against the Docker demo to a native API it could not use.
- `hs_demo.native stop` stops a process only if its pid is still running the command the demo
  started (the command is now kept in the pid file and compared with the live command line).
  A stale pid file is removed and reported as "not running", so a pid that Windows has given to
  another program is never killed. Old pid files that hold only a number are never acted on.
  Tests: `infra/demo/tests/test_native.py`.
- `make demo-reset` also empties `.demo/witness`. The local witness is a bind mount, not a Docker
  volume, so it survived the reset, and the seeded clinics get the same ids every time: the audit
  page's witness check then compared a fresh log with the largest head left by the earlier demo
  (`the log is shorter than the published head`). The native reset already removed the folder.
  Flow 9 now also requires the witness check to show Pass.
- Browser tests: `freshCode()` sends a code for a future authenticator step only once this
  machine is 5 s into the step before it. It used to allow 0.5 s, and the Docker demo's clock can
  lag the host's by more: a demo run failed when the server, about 0.6 s behind, was still one
  step earlier and refused a code two steps ahead. The server check is unchanged.

### Docs: anchoring snapshot plan

- `docs/PROGRESS.md`: the single snapshot "around 15 November 2026" is replaced by two planned
  snapshots of the clean period: A on 18 November 2026 (7 clean days, an early look, a deviation
  from the specification, which asks for "a distribution over at least 2 weeks of real runs")
  and B on 25 November 2026 after 00:17 IST (14 clean days, primary, meets the specification).

### Docs: progress

- `docs/PROGRESS.md`: test counts from CI run 42959698908 (892 Python, 88 JavaScript, 51
  Solidity) and the v0.1.6 deploy (worker started 11 November 2026, 09:29:54 UTC).

### Staleness warning covers the evening session

- `ANCHOR_WATCH_HOURS` now defaults to 09:30-20:00 clinic time (was 09:30-17:00), so the
  17:00-20:00 OPD session is watched too. The warning still fires only while a clinic has events
  waiting, so the 13:30-17:00 break stays quiet. Only the warning changes; anchoring itself does
  not. Test: `test_default_watch_hours_cover_both_opd_sessions`.
- The warning now measures how long the oldest event not yet in a checkpoint has waited, not
  the time since the last anchor. On 11 Nov at 04:01 UTC (09:31 IST) v0.1.5 warned for both
  clinics because the last anchor was 711 minutes old (the night), although the first events of
  the session had waited one minute; the anchor followed at 04:05. With the evening session
  watched, it would also have warned at every 17:00 restart. The waiting event is found by
  position (a checkpoint of size n covers the clinic's first n events), not by comparing times:
  `signed_at` comes from the app's clock and event times from the database's. Tests:
  `test_the_first_events_of_a_session_are_not_a_stall`, `test_states_come_from_the_database`.

### Anchoring study by period

- `configs/anchoring.yaml` defines three study periods: timer working (31 Oct 17:20 to 5 Nov
  06:06 UTC; the timer's last run submitted its anchors 06:05:23 to 06:05:40), timer stalled (to
  10 Nov 18:47:10 UTC) and after the fix (from the v0.1.5 worker start, 10 Nov 18:47:10 UTC).
- `python -m e2d_experiments.anchoring cadence` (`anchoring/cadence.py`): anchors per clinic,
  backend and day in clinic time, and the gaps between consecutive anchors (all pairs, and pairs
  inside one OPD session), by period, as CSV next to the snapshot. Reads only the snapshot's
  receipts: counts and times, no payloads.
- The report splits the rewrite-window and parts tables by period and adds
  `paper/tables/anchoring_cadence.tex`. Bench (Besu) anchors get their own "Bench run" row.
- `deploy.yml`: the image build command had a literal backslash-n from the APP_VERSION change,
  so the first v0.1.5 build failed before deploying anything; fixed, and v0.1.5 was re-tagged on
  the fixed commit.

### Anchor timer cannot freeze

- From 5 November 2026 06:05 UTC until the worker restarted on 10 November, the worker's
  15-minute anchor timer stopped running while the process stayed up; only the GitHub schedule
  anchored. The likely cause is one call that never returned. Now each timer run (the fallback,
  then the staleness check) is abandoned after `ANCHOR_TIMER_LIMIT_SECONDS` (600) without waiting
  for the stuck call, and the worker sets `DB_COMMAND_TIMEOUT_SECONDS=120`, so a SQL statement
  on a dropped connection fails instead of waiting forever (`app/worker.py`, `app/core/dburl.py`).
- Every timer run logs "anchor timer start" and "anchor timer finish" with UTC times, duration
  and outcome.
- Warning "no anchor inside OPD hours while events wait" when a clinic has audit events newer
  than its last checkpoint and no anchor for `ANCHOR_STALE_MINUTES` (30) inside
  `ANCHOR_WATCH_HOURS` (09:30-17:00, clinic time), repeated at most every 30 minutes per clinic.
  A clinic with nothing new to anchor is quiet, not stuck, and is not reported.
- Tests: `tests/anchor/test_worker_timer.py` (a run that hangs, also in its clean-up; a hanging
  staleness check; the loop going on after failures; the warning rule).
- `make prod-status` also prints the poster wallet balance and, per clinic, the minutes since the
  last anchor and the anchors in the last 24 hours (`app.scripts.anchor_status`, read-only, run in
  the API container). Either says "could not be read" with the reason when it fails.

### Health shows the deployed release

- `GET /api/v1/health` reports `APP_VERSION`, which the deploy build sets to the git tag
  (`--build-arg APP_VERSION=$TAG` in `deploy.yml`, `ARG`/`ENV` in `infra/api.Dockerfile`). It
  falls back to the package version (0.1.0) when unset, as in local runs, CI and staging. New
  variable in `.env.example`. Tests: `tests/test_health.py`.
- Runbook: the manual anchor and detection commands on the VM now set `HS_TAG`, without which
  Docker Compose refuses to read the compose file.

### Audit page checks the public witness

- The admin audit page (`GET /api/v1/audit/status`) now also checks the log against the newest
  signed tree head on the witness, the same check as `app.scripts.verify_witness`
  (`app/anchor/witness_check.py`, shared by both). New fields `witness_ok` and `witness_size`,
  and a new row on the page. Before, a database owner who rewrote rows and deleted the stored
  checkpoints got a plain Pass; now the witness row fails and the page explains why. GitHub reads
  are cached for 5 minutes per clinic; a witness that cannot be read shows Skipped, not Fail.
  Tests: `tests/anchor/test_witness_check.py` (this exact attack, through the API).
- Tamper study rerun (`make tamper-study`, `experiments/results/anchoring/tamper/detection.json`):
  rows rewritten and the stored checkpoints deleted are now caught by the audit page, the chain
  and the witness check; only the next checkpoint still misses it.

### Load test in both orders

- `make load-run-reversed` runs the variant without recording first and saves results with a
  `_reversed` suffix; `python -m e2d_experiments.load` shows both orders in
  `paper/tables/load_overhead.tex`. Medians match between the two orders; the P95 with recording
  differs between them, so read the tail numbers with care.
- `make load-clean` removes the benchmark copy: the `hs-bench` container, its files on the VM,
  the `healthsaathi_bench` database and the local state. Done after this run.

### Anchoring fixes found on the live demo

- OpenTimestamps proofs now complete. The pool servers answer with pending attestations naming
  another calendar (for example `alice.btc.calendar.opentimestamps.org`), which the upgrade never
  asked; it now asks the calendar in the attestation when its domain is a well-known calendar
  domain, as the official client does (`app/anchor/ots.py`, `tests/anchor/test_ots.py`).
- The worker fallback runs the anchor job at most once per `ANCHOR_FALLBACK_MINUTES`. With no new
  events nothing marks a run, so it used to run every minute and ask the public calendars each time.
- GitHub runs the 15 minute anchor schedule only every few hours, so the hosted demo sets
  `ANCHOR_FALLBACK_MINUTES=15` and the worker keeps the 15 minute interval.

### Anchoring study (P16, part 3): tampering and load

- Witness check: `e2d_core.ledger.witness.check_log` checks a log against published signed tree
  heads (clinic signature, same root at each head's size). `app.scripts.verify_witness` runs it
  for one clinic against a local witness folder or the public GitHub witness repository.
- `make tamper-study` (local anvil and witness folder): two attacks by the database owner, each
  after three anchored and published checkpoints. Rows rewritten with the hash chain recomputed:
  caught by the admin audit page, the next checkpoint, the chain and the witness check. Rows
  rewritten and the stored checkpoints deleted: missed by the audit page and the next checkpoint,
  caught by the chain (at the next anchor) and the witness check. Results in
  `experiments/results/anchoring/tamper/detection.json`; the report adds a table.
- Load test switch `BENCHMARK_SKIP_RECORDING`: authorises as usual but skips the explanation and
  logging. The API refuses to start with it unless `APP_ENV=test`.
- `make load-bench-db` and `make load-run` (`hs_demo.loadtest`, `infra/load/locustfile.py`): a
  copy of the API on the VM with its own database `healthsaathi_bench`, loaded by Locust with and
  without recording; `python -m e2d_experiments.load` writes the table.
- First load run against v0.1.3 (10 users, 240 s per variant, recording first): results in
  `experiments/results/load`, table `paper/tables/load_overhead.tex`. Locust no longer stops the
  run when a request fails (failures are a table column), and the copy is removed on any exit.
  The switch check now passes the server's env file, since importing the service loads settings.
- Receipt check timings from an Android phone (OnePlus 12R, Chrome) added to
  `experiments/results/anchoring/browser`.

### Clinic date in the admin screens

- The alert day view and the revenue report start on today's date in the clinic's timezone
  (`useClinicToday`, from `GET /clinic`). The alert view used the device's date and the revenue
  report the UTC date, so on a device that is not on clinic time (and in CI, which runs on UTC)
  they showed the wrong day around midnight in India. This was why flow 8 failed in CI between
  18:30 and 24:00 UTC; reproduced with the browser on UTC and fixed.

### Anchoring study (P16, part 2)

- `make besu-up`, `make besu-bench N=200`, `make besu-down` (`hs_demo.besu`): a local
  4-validator Besu QBFT network (Cancun, 2 second blocks, zero base fee), the contracts deployed
  with the normal deploy script, a bench clinic registered by 2 of 3 admins, and N anchors sent
  with the app's EvmAnchor client. Results in `experiments/results/anchoring/besu`; keys and chain
  data stay in the gitignored `.demo/besu`. The report adds Besu to the finality and gas tables.
- Receipt timing page `/bench/receipt` (public, no patient data): times the offline receipt checks
  on signed bench receipts for logs of 1,000 to 1,000,000 entries (longest proof each), and the two
  chain reads of a real check against the live Amoy contracts. Timings download as JSON;
  `make bench-receipt-browser` saves this computer's run to `experiments/results/anchoring/browser`,
  and the report turns every saved device into a table.
- Bench receipts: `python -m e2d_experiments.anchoring bench-receipts` writes
  `apps/web/public/bench/receipts.json` from e2d-core.

### Anchoring study (P16, part 1)

- `python -m e2d_experiments.anchoring snapshot|enrich|bench|report`: timestamps from the database
  (read-only, no patient data), gas and block times from the chains, proof sizes and tree build
  time, then LaTeX tables and a figure. Settings in `experiments/configs/anchoring.yaml`.
- Demo activity bot (`app/scripts/demo_activity.py`, `make prod-activity`): signs in as demo staff
  and does walk-ins, vitals and chart reads through the normal API during OPD hours, so the live
  demo writes audit events for the two-week study. Synthetic, and reported as synthetic.

### Public demo set-up

- `make prod-init` to `make prod-github` (`hs_demo.hosted`, `infra/deploy/azure.sh`,
  `infra/deploy/cloud-init.yaml`) set up prod-demo from one gitignored `.env.prod`: Azure resources,
  migrations and the `hs_app` login, demo seed, contract deployment, clinic registration, VM
  settings, Cloudflare Pages and GitHub secrets. Steps are in `docs/RUNBOOK.md`.
- The demo seed works on a hosted database: registering clinics by unlocked anvil accounts and the
  anchor run at the end of the seed are for anvil only, and `DEMO_PATIENT_EMAIL` gives demo patients
  a real inbox, since `.test` addresses cannot receive sign-in codes.
- Brevo no longer receives email for the reserved `.test` domain.
- Anchoring works on Polygon Amoy: `EvmAnchor` reads blocks with long `extraData` (signer data on
  Polygon and Besu QBFT), which web3 refused before. The local anvil chain never showed this.
- The hosted demo uses `https://polygon-amoy-bor-rpc.publicnode.com`; the old public Amoy RPC host
  no longer resolves.
- The VM has 2 GB of swap: API, worker and Caddy used about 500 MB at idle on the production image.

### Fewer database round trips for list screens and charts

- List screens (day list, queue, lab worklist, invoices, review queues) recorded each patient's
  access one by one, about 25 database round trips per patient. `record_many` now loads the
  workflow evidence of all listed patients with set-based queries, explains each access with
  the in-memory evidence backend (the engine the seed already uses, checked against the SQL one
  by the shared backend tests), and writes the access events, explanations and audit events with
  one insert per table, under the same per-clinic lock, with the hash chain built in order.
- Charts record their parts (vitals, notes, lab and so on) the same way (`record_resources`);
  the doctor's first part is still recorded on its own, since it may ask for a typed reason.
- Every access takes two round trips fewer: the clock and the clinic timezone come in one query,
  and the chain head and sequence number in one (after the lock, as before).
- What is recorded does not change; accesses recorded together share one clock reading.
  `tests/access/test_batch.py` checks that the batched path gives the same evidence bundles as
  SqlRepository on every template case, and the same access events, explanations, template
  codes, strengths, forgery flags, audit payloads and chain links as recording one by one.
- `infra/demo/request_stats.py` prints request timings (p50, p95 per endpoint) from the API log.
- The web app shows a thin progress bar while any request takes longer than 0.3 s. List loading
  and empty messages sit outside `<ul>` (axe flagged them on slow loads).
- The lab result field is labelled with the test name in the reader's language (it used the
  stored English name in Hindi). Flows 1 to 8 pass in Hindi (`E2E_LANG=hi`).

### Native demo with the database on Neon

- `make demo-native`, `make demo-native-stop`, `make demo-reset-native`: the whole demo without
  Docker. anvil, the api, the worker and the production web build run as local processes; the
  database is Neon. Connection strings come from `.env.local` (names in `.env.local.example`):
  the pooled one for the api, the direct one for migrations, the seed and the worker.
- The app accepts hosted Postgres URLs (`postgresql://...?sslmode=require`), turns off prepared
  statement caches behind a transaction pooler, checks and recycles pooled connections, and
  retries the first connection while a sleeping Neon compute wakes up. LISTEN uses the direct URL.
- Database roles on hosted Postgres: the login role there is not a superuser, and PostgreSQL 16
  does not let it switch into roles it created, so revision 0001 failed at `SET ROLE migrator`.
  Before any revision runs, `migrations/env.py` now creates `migrator`, `app_rw`, `anchor_job` and
  `researcher_ro` if missing and grants them to the login role with SET and INHERIT. It does
  nothing for a superuser, and no applied revision was changed.
- The demo seed explains past accesses with the in-memory evidence backend (the same engine;
  a test checks both backends give the same evidence) and writes them in batches.
- `python -m hs_demo.native smoke` runs the API and database smoke tests on the Neon branch
  "test": 242 passed.

### P18 hardening

- Detection fits its models up to the database clock, the clock that stamps accesses; a host
  clock slightly behind the database left the latest accesses out of training.

- `POST /auth/password`: change the password with the current one; other sessions are signed
  out and the user gets an email. "Change password" card on the account page; every password
  field has a show and hide button.
- Web push subscriptions accept only the browsers' push services (the worker posts to that URL).
- Uploaded lab files must start with the bytes of their declared type (PDF, PNG, JPEG).
- Receipts use the newest checkpoint that is already anchored on chain; a pending anchor is shown
  as pending, not as a failure.
- CSP without `'unsafe-inline'` styles (print views use a class), `Cross-Origin-Resource-Policy`,
  HSTS and the same headers for the hosted web app (`public/_headers`), the demo (Caddy) and the
  API. `docs/THREAT_MODEL.md` and `docs/SECURITY_CHECKLIST.md`.
- Offline vitals drafts are saved and listed while the browser is offline (they were paused by
  the query library until the connection came back).

### P17 FHIR export

- `app.fhir.bundle` builds a FHIR R4 `collection` Bundle of the patient's record: Patient,
  Organization, Practitioner, Encounter, Observation (vital signs with LOINC codes, lab values),
  MedicationRequest, DiagnosticReport, Consent and AuditEvent, using the NRCeS ABDM profiles
  (ndhm.in 6.5.0) where they exist. The patient download (`GET /patients/{id}/export`) includes it
  as `fhir`, and the portal has a "Download as FHIR" button.
- `make fhir-validate` and the `fhir` CI job export the bundles of 10 seeded patients
  (`hs_demo.fhir_samples`) and run the HAPI FHIR validator 7.0.1 with the IG and no terminology
  server (`infra/fhir/validate.sh`). FHIR R4 export follows NRCeS ABDM profiles, validated
  offline. Not ABDM certified.

### One-command local demo (make demo)

- `make demo` builds and starts `infra/docker-compose.demo.yml`: postgres, anvil with the contracts
  deployed automatically, a one-time seed, the api, the worker (anchor job every 2 minutes,
  detector every minute) and the production web build behind Caddy on http://localhost:8080 with
  the API on the same origin. Ports listen on 127.0.0.1 only. `make demo-code EMAIL=...` prints a
  login's current authenticator code; `make demo-down` and `make demo-reset` stop or wipe it.
- `infra/demo` (package `hs_demo`): runs the unchanged SaathiBench simulator for two polyclinics
  and three weeks, loads 50 patients and all their activity into the product tables with the
  product's own explanation engine and audit chain, registers the clinics on the local chain,
  runs the detector over the past days, books today's queue, anchors once, and prints the login
  table with the insider cases from the simulation. Secrets, the poster wallet and VAPID keys are
  generated per installation in the demo volume.
- The local witness is a git repository in `.demo/witness`; OpenTimestamps is off and shows as
  not configured.

### App gap fixes (docs/APP_GAPS.md)

- Every problem code the API raises is translated in English and Hindi; the UI never shows raw
  server text and falls back to a message per HTTP status. A test fails when a new code has no
  translation.
- "My sessions" page for every signed-in user, with sign out per device.
- `/invite` page where invited staff set their password.
- Email alert when an account signs in from a device it has not used before.
- Doctors can add and resolve conditions, amend signed notes and prescriptions (new version) and
  see note versions, list and close referrals, and manage the care team. The break-glass view
  survives a page reload while it is valid. New `GET /patients/{id}/referrals`.
- Nurses can mark allergies inactive; reception can cancel appointments or mark no-shows; admins
  manage staff shifts.
- Bilingual lab report print view and `GET /lab-orders/{id}/print` (doctor and patient, released
  results only, logged as a print access).
- Web push opt-in for patients (SPEC 9): `GET /push/key`, `POST /push/subscriptions`,
  `POST /push/subscriptions/remove`. When staff open a subscribed patient's record a job is queued
  in the same transaction and the worker sends a notification that carries no patient data. New
  env vars `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` (`make env` creates the pair).
- Dev mailbox (`GET /dev/mailbox` and the `/dev/mailbox` page), answering only when
  `APP_ENV=local`. The web app reads runtime settings from `/config.js`.
- Admin alert queue opens on the open alerts of every day; the day view uses the local date.
- Anchoring: `ANCHOR_CHAIN=anvil` for a local chain (stored as the self-hosted `besu` backend) and
  `WITNESS_DIR` for a local git witness folder (stored as `github`). `GET /audit/status` returns
  the state of every witness, configured or not, and the audit page shows each one.

### Results of the registered v1 experiments

- The main run, the 16 ablations and the ECOD and COPOD scorer variants of the registered plan
  (experiments/PREREGISTRATION.md at 14f5feb), 10 seeds each. Summaries, tests, per-seed metric
  rows, configs, run manifests and audits are in `experiments/results/v1/`; the tables and
  figures written by the pipeline are in `paper/tables` and `paper/figures`. How the runs were
  executed, and every change made after registration, is in section 9 of the pre-registration.
- `e2d_experiments.paper_figures` draws the paper figures (vector PDF and 300 DPI PNG) from the
  committed results only; diagnostics that are not registered results are in
  `experiments/results/v1/diagnostics.json` and `diagnostics2.json`.

### Experiments: B3 without full-size sequence copies

- The sequence VAE (B3) samples its 100,000 training accesses before building their sequences
  and normalises test sequences in place. Results are unchanged (regression test against the old
  implementation); the first v1 main run had stopped with an out-of-memory error in B3.

### Forgery flags per type-10 variant

- `make prereg-audit` reports the forgery flag fire rates and ROC-AUCs for each type-10 variant
  (appointment, lab order, care team) as well as pooled, in `experiments/audit/v1/summary.json`.

### off_path_creation uses the status at the access; status history checked in the audit

- `off_path_creation`: an encounter with the booking clinician counts when it started before the
  booking and its appointment was not cancelled or a no-show at the access time (`status_at`),
  never by its final status. Evidence bundles carry each encounter's `appointment_id`.
- The SaathiBench audit fails a run in which any appointment, lab order, referral or invoice lacks
  a full status history, so the stored-status fallback is never used on simulator data.

### Simulator: careful forgers complete a fake visit

- A doctor who forges an appointment (attack type 10) now, with probability m, runs a fake visit
  at the slot: checks the patient in, opens the consultation, writes and signs a short note, and
  the appointment ends completed. Otherwise it becomes a no-show as before. Doctors no longer
  cancel their forged appointments; receptionists and lab technicians still do. Forgery becomes
  harder to detect, never easier. Outputs made before this change were regenerated.

### Bounded memory in simulation and audit runs

- The simulator writes append-only tables every 50,000 rows instead of 200,000. Peak memory of
  the largest v1 clinic (nursing home, seed 20261009) fell from about 960 MB to about 770 MB
  committed; the rows written are the same.
- `SIM_WORKERS` sets how many clinics the simulator and `make prereg-audit` run in parallel
  (default CPUs - 1). The output does not depend on it: v1 seed 20261008 gives byte-identical
  Parquet files with 11 workers and with 1.

### Explanations at access time; off_path_creation redefined

- `status_events` table (migration 0004): append-only status history of appointments, lab orders,
  referrals and invoices, with RLS and tests. A flush listener (`app.db.status_history`) writes a
  row whenever one of these records is created or changes status.
- e2d-core: both repositories load the status history and expose `status_at`. Templates use a
  record's status at the access time; `cancelled_after_access` and `no_progress` use the status 24
  hours after the access, never the final status.
- `off_path_creation`: an appointment booked by a clinician for a patient with no completed
  encounter with that clinician before the booking. The clinic booking norm (`reception_norm`) is
  removed. Changed after seeing the forgery flag table of the pre-registration audit.
- Encounters carry `ended_at` in the evidence bundle.

### Simulator fix: status history, lab order resolution, antenatal registration

- `status_events`: one row per status an appointment, lab order, referral or invoice takes,
  creation included, so the status at any past time can be read without `updated_at`.
- Lab orders: `lab_uncollected_rate` (0.05 in every profile) of real orders are never collected
  and are cancelled at closing time. Forged lab orders (attack type 10) are made by lab
  technicians, since a lab order only explains a lab technician's access, and are cancelled by
  the forger with probability m, otherwise at closing time.
- Antenatal patients registered during the run plan 2 to 7 visits, like those registered before.
- A walk-in is checked in no earlier than its appointment is created.
- `saathibench.realism` reports the share of consultation lab orders that were never collected.
  Outputs made before this change were regenerated.

### Simulator fix: forged appointments resolved like real ones

- Fixed: an appointment forged by attack type 10 could stay booked after its slot, which no real
  appointment does once follow-ups are fixed, so the status alone would have marked it as forged.
  Forged appointments are now resolved like any other: a no-show at the usual time (120 minutes
  after the slot), or, with probability equal to the campaign's mimicry, cancelled by the forger
  after the access and before the slot. Outputs made before this fix were regenerated.

### Simulator fix: follow-ups in later sessions

- Fixed: a follow-up a doctor booked into a later session of the same day (usually the evening)
  was dropped, so the visit never happened and the appointment stayed booked. All SaathiBench
  outputs made before this fix, including the earlier `experiments/audit/v1/` files, had this bug
  and were regenerated.
- `saathibench.realism` counts appointments with a slot inside the run separately from those
  after the last day, which stay booked by design.

### Pre-registration alignment

- e2d-core: a patient registration never sets `self_created_recent` (registering and then
  opening the record is the normal front-desk path); its other forgery flags still apply.
- `BEHAVIOUR_COLUMNS` in `e2d_core.features.columns`, shared by the separability audit and the
  raw-feature baselines. Experiment configs moved to `experiments/configs/`.
- Simulator realism settings in the run config (`realism`: hard-negative scale, no-show, cancel and
  cover-day overrides; `attacks.incidental_share`), a config fingerprint in every manifest so an
  old run is never reused, and `saathibench.realism` measures.
- Metrics as registered: type 8 left out of the budgeted metrics and reported as review-queue
  outcomes, alerts raised, alerts timed when their features are available (24 hours for the
  forgery flags), mimicry high at m >= 1/2, explanation-signal ROC-AUCs, per-clinic counts for a
  cluster bootstrap over clinics.
- Statistics: H2 primary test (temporal, B = 5) uncorrected and the other cells Holm-corrected,
  zero differences counted, H3 seed drops counted, H5 (E2D against explanation only).
- Ablations `hard_neg_half` and `hard_neg_double`.
- `make prereg-audit` (audits the 10 registered seeds into `experiments/audit/v1/`) and
  `make prereg-stamp` (OpenTimestamps proof of the registration commit).

### P15 - Experiment pipeline

- `experiments/`: Hydra configs (`experiments/configs`) for the data (smoke, v1), every ablation
  (no forgery, no graph, role conditioning, learning curves, core templates, mimicry levels,
  behaviour windows) and the run settings (seeds, splits, budgets, methods).
- Pipeline: simulate each seed, require the separability audit (v1), write the splits, explain
  every access with the shared engine (forgery flags evaluated 24 hours later), build features.
  Preparation code cannot import labels (import-linter).
- Methods: B0 rules, B1 and B2 IsolationForest, B3 sequence VAE, B4 co-access collaborative
  filtering, B5 explanation only, E2D (IsolationForest, ECOD or COPOD), LightGBM upper bound.
- Metrics (recall and precision at B, PR-AUC, campaign detection, hours to first alert, alerts
  per 1,000, coverage, false-explanation rate, recall per attack type and mimicry band),
  statistics (bootstrap intervals, one-sided paired Wilcoxon with Holm correction, rank-biserial
  effect size, H1 to H4), LaTeX tables, figures and local MLflow logging.
- `make exp NAME=smoke|v1 ARGS="..."` and `python -m e2d_experiments.report` for the hypotheses.
- `experiments/PREREGISTRATION.md` drafted for the authors to commit before any final run.

### P14 - Features, scorer and detector in the product

- e2d-core features (SPEC 5.4): explanation strength, template one-hot and break-glass; forgery
  flags; graph features (direct care link, care-graph distance, team overlap, staff or own record,
  shared surname or address, days since last visit). One builder over table-shaped frames, used by
  the simulator output and the product alike.
- e2d-core detection (SPEC 5.5): gate, rules baseline, IsolationForest, ECOD and COPOD scorers,
  per-clinic fitting with a global fallback, threshold calibration, daily top-B budget, model files
  versioned by sha256.
- Product: the worker scores each clinic's accesses every minute, raises at most ALERT_BUDGET
  alerts per clinic and day, pushes `alerts.new` over WebSocket, and refits models daily.
  `python -m app.detect.job [--fit]` runs either by hand.
- API: `GET /alerts`, `GET /alerts/{id}` (recorded as an access, with the user's last 50 accesses
  as pseudonymous timeline) and `POST /alerts/{id}/review` (audited; no self-review).
- Web: Alerts tab for clinic admins with explanation, standout features, forgery signs, timeline
  and review buttons, in English and Hindi.
- Playwright flows 7 (break-glass and its review) and 8 (alert review).
- Prod: the worker keeps fitted models on a volume.
- New env vars: `MODEL_DIR`, `ALERT_BUDGET`, `DETECT_SCORER`, `DETECT_INTERVAL_SECONDS`.
- ADR 0008 records the design.

### P13 - Attacks, mimicry, separability audit

- Ten insider attack types (SPEC 7) as campaigns inside the simulation, each with a mimicry level
  that moves its timing toward the actor's own working hours and spreads its volume. Forged
  evidence, break-glass events, note versions and new devices go into the normal tables.
- Labels for every access (`labels/access_labels`) and per campaign (`labels/campaigns`), read
  only through `saathibench.labels`. import-linter contracts in `make lint` keep e2d-core and the
  product independent of the simulator and keep labels away from feature code.
- e2d-core behaviour features (SPEC 5.4): per-user rolling accesses, distinct patients and exports
  over 1 h, 24 h and 7 d, off-shift, new device and session age.
- `make sim-audit`: single-feature and depth-2 tree ROC-AUC gate at 0.9, without explanation
  features. `make sim-splits`: temporal, clinic, attack and user splits.
- Staff relatives are registered as patients of their clinic (same surname and address), and
  month-end billing is shared between receptionists with a per-person limit.
- ADR 0007 records the simulator design.

### P12 - SaathiBench simulator (benign)

- `sim/`: SimPy model of solo GP, polyclinic and nursing home clinics (`sim/profiles`), with
  sessions, booked and walk-in visits, reception, nurse, doctor and billing queues, lab work,
  referrals, follow-ups, health camps, cover days and patient portal use. Writes the product's
  table shapes to Parquet and the run's settings and row counts to `manifest.json`.
- Benign hard negatives: covering doctor, after-hours break-glass, nurse lab follow-up, pharmacy
  check, month-end billing and staff viewing their own record, listed in
  `labels/benign_scenarios`, kept apart from the tables.
- Allow and deny decisions and `policy_version` come from the product's policy file.
- `make sim CONFIG=...` and `make sim-coverage RUN=...` (explanation coverage per role and per
  scenario from the shared e2d-core engine). `sim/DATA_CARD.md` draft.
- e2d-core: the in-memory evidence repository now builds per-patient and per-user indexes once
  and answers each query with binary searches, giving the same results as before (the shared
  backend tests and a comparison on simulator output both check this).
- The simulator is type-checked with mypy and its tests run in `make test`.

### P11 - Deployment

- Prod-demo: `infra/docker-compose.prod.yml` (API, worker, Caddy with automatic HTTPS, one-shot
  migrate) and `infra/deploy/deploy.sh`, which migrates, switches to the new image, checks
  `/ready` and goes back to the previous image if the new one is not healthy.
- `.github/workflows/deploy.yml`: staging after CI passes on `main` (Neon migrations, Render deploy
  hook, Cloudflare Pages preview) and prod-demo on `v*` tags that passed CI (image over SSH to the
  VM, Pages production). Steps are skipped until their secrets are set.
- `.github/workflows/nightly.yml`: encrypted `pg_dump` to the private backup repository (last 14
  kept) and an `alembic check` schema drift check against staging. Nightly rescoring is added with
  the detector in P14.
- `render.yaml` for the staging API, `apps/web/public/_headers` for Cloudflare Pages.
- The production image runs as a non-root user, calls the virtualenv directly and has a health
  check. CI builds it, checks the compose file and runs shellcheck on the deploy scripts.
- Alembic reads `MIGRATOR_DATABASE_URL` without needing the app secrets, and `alembic check`
  ignores monthly partitions.
- `docs/RUNBOOK.md`: database logins (the app login can only switch into `app_rw` and
  `anchor_job`), deploy, rollback, secret rotation, anchoring, backup restore and free-tier checks.
- New env vars: `API_DOMAIN`, `BACKUP_DATABASE_URL` (VM only).

### P10 - Anchoring, receipts and verification

- Anchor job: signs a checkpoint for each clinic with new audit events, posts it to AuditAnchor,
  commits it to the GitHub witness repository and stamps it with OpenTimestamps at most once an
  hour, upgrading pending stamps later. Safe to run twice at once and picks up interrupted runs.
  Refuses to anchor a log whose history no longer matches the root on chain.
- Triggers: CLI, a token-protected `POST /internal/anchor/run` called every 15 minutes by
  `.github/workflows/anchor.yml`, and a fallback timer in the new worker process.
- Patient receipts: `GET /access-events/{id}/receipt`, checked in the browser with
  `packages/receipt-verify` and viem (payload hash, inclusion proof, signature, registered key,
  on-chain root). "Check receipt" on each access log entry and a public `/verify` page.
- Admin audit tab: `GET /audit/status` with the latest checkpoint, hash chain and consistency
  checks, and links to each witness.
- `app.scripts.register_clinic` for the two-of-three ClinicRegistry registration.
- `make tamper-demo` rewrites an audit row on a local chain and shows verification fail.
- Migration 0003: lets `anchor_job` record a clinic's signer key, and indexes access audit rows.
- CI runs the anchoring tests against anvil.
- New env vars: `ANCHOR_RPC_URL`, `ANCHOR_CHAIN`, `AUDIT_ANCHOR_ADDRESS`,
  `CLINIC_REGISTRY_ADDRESS`, `ANCHOR_POSTER_PRIVATE_KEY`, `ANCHOR_EXPLORER_URL`,
  `ANCHOR_TX_TIMEOUT_SECONDS`, `ANCHOR_TRIGGER_TOKEN`, `ANCHOR_FALLBACK_MINUTES`, `WITNESS_REPO`,
  `WITNESS_BRANCH`, `WITNESS_GITHUB_TOKEN`, `OTS_ENABLED`, `OTS_CALENDARS`, and the web
  `VITE_CHAIN_RPC_URL`, `VITE_AUDIT_ANCHOR_ADDRESS`, `VITE_CLINIC_REGISTRY_ADDRESS`,
  `VITE_EXPLORER_URL`.

### P9 - Web app: lab, billing, admin, patient portal

- Lab worklist: sample collected, results with an optional PDF or image report, release to the
  doctor. Doctors see results and open reports from the chart.
- Billing: invoice from the price list, issue, payments, bilingual receipt print view.
- Clinic admin: staff list, invites and deactivation (ends their sessions), schedules, services,
  consent notice versions, break-glass review, accesses reported by patients, daily revenue.
- Patient portal: sign in with an email code, own record (signed notes and prescriptions, released
  results, bills), access log grouped by day with a plain sentence for each access in English or
  Hindi, "I do not recognise this", consent withdrawal and history, data download as JSON and a
  print view. Reception can give a patient portal access by email.
- API: `/me/patient`, `/patients/{id}/access-log`, `/access-events/{id}/query`,
  `/access-queries`, `/patients/{id}/export`, `/patients/{id}/portal-access`, `/staff/members`.
- Fixed: a request's transaction is now committed before its response is sent (found by the
  browser tests; see ADR 0004).
- Playwright tests for SPEC flows 1 to 6.
- New env var: `EMAIL_OUTBOX_DIR` (local and test only).

### P8 - Web app: sign in, reception, nurse, doctor

- Sign in with password and authenticator code, authenticator set-up with QR code, clinic choice,
  silent session restore from the refresh cookie, sign out that clears cached data and drafts.
- Reception: patient search, registration with the consent notice shown and agreed, booking,
  walk-ins and queue tokens. Nurse: today's queue, vitals and allergies. Doctor: queue, chart with
  the reason prompt and break-glass, consultation start and finish, notes with signing,
  prescription builder, lab orders, referrals and follow-ups.
- Bilingual prescription print view (Noto Sans and Noto Sans Devanagari, browser print).
- Typed API client generated from the OpenAPI document (`make api-types`); a test fails if the
  committed document is out of date. Live updates over the WebSocket.
- Offline: the app shell and today's queue are cached; vitals saved without a connection are kept
  on the device encrypted with a key that only lives in memory for the session.
- Playwright tests for SPEC flows 1 to 3 at 360 px wide (`make e2e`, and a CI job). Installability
  is checked with Chrome's own `Page.getInstallabilityErrors` on the production build, because
  Lighthouse no longer has a PWA category.

### P7 - Clinical, billing and consent APIs

- Consultations (encounters), vitals with range checks, allergies, conditions, clinical notes
  (draft, sign, new version; body encrypted with AES-256-GCM), prescriptions (draft, sign, new
  version, print), lab orders and results with an uploaded report, referrals and follow-ups.
- Migration `0002`: a database trigger rejects any change to a signed note or prescription.
- Lab report files go through one storage interface: a local folder in development, Azure Blob
  (container SAS URL) in production. The sha256 of every file is stored and checked on download.
- Billing: price list, invoices, payments (cash, UPI, card on an offline terminal), receipt view,
  daily revenue report.
- Consent: versioned notices in English and Hindi, consent at registration, withdrawal by the
  patient, history with events. Each consent stores an HMAC commitment for later anchoring.
- Every write records an access event and an audit event; the audit payload carries the operation
  and record ids (never clinical content).
- New env vars: `STORAGE_DIR`, `AZURE_BLOB_CONTAINER_SAS_URL`, `MAX_UPLOAD_BYTES`.

### P6 - Full explanation engine, forgery flags, task views, break-glass

- All eleven templates from SPEC 5.2 (T_APPT, T_QUEUE, T_FRONTDESK, T_LAB, T_REFERRAL, T_CARETEAM,
  T_FOLLOWUP, T_BILLING, T_REASON, T_BREAKGLASS, T_SELF) and all six forgery indicators from
  SPEC 5.3, with parameters in `templates.yaml`. See ADR 0005.
- Both repository backends now return encounters, lab orders with release times, referrals, care
  team assignments, break-glass events, care progress, clinic hours, the clinic booking norm and
  per-user evidence creation counts.
- `GET /patients/{id}/chart` returns a different schema per role (reception, nurse, lab, doctor,
  admin) and records one access per resource type shown.
- Doctor reason flow: 428 when the chart is not explained, then `POST /patients/{id}/chart` with a
  typed reason (T_REASON).
- Break-glass: emergency view for doctors and nurses, valid 4 hours, and an admin review queue.
- Table-driven tests run every template and flag on both backends.

### P5 - Clinic operations and access recording

- APIs for patients (register, search with cursor pagination, view, edit), staff directory,
  schedules, shifts, appointments, walk-ins, queue tokens and care team assignments.
- `access.record_and_explain()` writes the access event, its explanation and the audit event in
  the same transaction as each read or write; denials are logged too. See ADR 0004.
- e2d-core explanation engine with T_APPT, T_QUEUE, T_FRONTDESK and T_SELF (weights and windows in
  `templates.yaml`), and the evidence repository with SQL and polars backends that pass one shared
  test suite.
- Access policy in `apps/api/app/access/policy.yaml`; its sha256 is stamped on every access event
  and stored in `policy_versions` at startup.
- WebSocket `/api/v1/ws` (token in the first message) with queue and appointment updates through
  Postgres LISTEN/NOTIFY.
- Monthly partitions are created at startup and every 12 hours.

### P4 - Smart contracts

- `ClinicRegistry`: registers a clinic's signer key hash and poster address, and rotates keys
  with history. Every change needs two of the three admins to send the same call.
- `AuditAnchor`: only the clinic's poster can anchor; tree size must increase and `prevRoot` must
  equal the last anchored root. Emits `Anchored(clinicId, treeSize, root, sthDigest, timestamp)`.
- `ConsentRegistry`: optional append-only consent commitments, tested but not used yet.
- Unit and fuzz tests (1024 runs, fixed seed), committed gas snapshot checked in CI, Slither in CI.
- Deploy script for anvil (`make contracts-local`, uses anvil's unlocked accounts), Polygon Amoy
  (`make contracts-amoy`) and any RPC (`make contracts-deploy NETWORK=...`). Addresses are written
  to `contracts/deployments/<network>.json`.
- New env vars: `AMOY_RPC_URL`, `CUSTOM_RPC_URL`, `DEPLOYER_PRIVATE_KEY`, `REGISTRY_ADMIN_1..3`.

### P3 - Ledger: canonical JSON, hash chain, Merkle, signed tree heads

- `e2d_core.ledger`: RFC 8785 canonical JSON, the per-clinic hash chain from SPEC 6, RFC 6962
  Merkle trees with inclusion and consistency proofs, and Ed25519 signed tree heads with key ids.
  Clinic signing keys are derived from one seed with HKDF.
- Property tests (hypothesis) against a naive RFC 6962 reference, the Certificate Transparency
  test roots, and the RFC 8785 examples.
- `apps/api/app/ledger`: audit event writer (advisory lock per clinic, same transaction as the
  caller) and a checkpoint service that re-checks the chain and the previous root before signing.
  Inclusion proofs for a single audit event.
- `packages/receipt-verify`: the same inclusion, consistency and signature checks in TypeScript.
  Both sides are tested against `packages/receipt-verify/test/vectors/ledger.json`, generated by
  `make vectors`; a Python test fails if the committed file is out of date.
- `make test` now fails if e2d-core line coverage drops below 90%.
- New env var: `LEDGER_SIGNING_SEED`.

### P2 - Identity, sessions, MFA

- Staff sign in with password then TOTP; staff without TOTP must enrol first. Patients sign in
  with a 6 digit email code (10 minutes, 5 attempts). See ADR 0003.
- 15 minute access tokens, rotating refresh token in an HttpOnly cookie, reuse of a rotated token
  ends the whole session, sessions list and revoke, sign out, clinic selection.
- Clinic admins invite staff by email; the invitee sets a password (minimum 10 characters, not a
  common password) and then enrols TOTP.
- Rate limits from SPEC 4 (slowapi, in memory), account lockout after 5 wrong passwords, TOTP codes
  accepted once, security headers, RFC 7807 problem+json errors.
- AES-256-GCM key ring with key ids for data at rest.
- New env vars: `JWT_SECRET`, `OTP_HMAC_KEY`, `DATA_KEYS`, `REFRESH_TOKEN_DAYS`, `COOKIE_DOMAIN`,
  `COOKIE_SECURE`, `RATE_LIMIT_ENABLED`, `PUBLIC_APP_URL`, `EMAIL_BACKEND`, `BREVO_API_KEY`,
  `EMAIL_FROM`, `EMAIL_FROM_NAME`. `make env` writes a local `.env` with random secrets.

### P1 - Data model, migrations, RLS, DB roles

- SQLAlchemy models for every table in SPEC 3.1 with UUIDv7 ids and `timestamptz` columns.
- Alembic migration `0001` creates the roles `migrator`, `app_rw`, `anchor_job` and `researcher_ro`,
  row level security on every clinic scoped table, composite same-clinic foreign keys, monthly
  partitions for `access_events` and `audit_events` with `create_month_partitions()`, append-only
  triggers, and the `research.access_events_deid` view. See ADR 0002.
- Every app transaction runs as `app_rw` with `app.clinic_id`, `app.user_id` and `app.role` set
  locally (`app.core.db.tenant_session`).
- Tests: per-table read, insert, update and delete isolation between two clinics, append-only
  checks, role checks, and a schema drift check against `information_schema` and Alembic.
- `make migrate` and `make seed` (two demo clinics, staff for every role, 50 synthetic patients,
  schedules, services and consent notice v1 in English and Hindi).
- New env vars: `MIGRATOR_DATABASE_URL`, `SEED_DEMO_PASSWORD`.
- Still to do: call `create_month_partitions()` from the background worker on a schedule (P5).

### P0 - Repo scaffold, tooling, CI

- Monorepo with a uv workspace (apps/api, packages/e2d-core, sim, experiments) and a pnpm workspace
  (apps/web, packages/receipt-verify).
- API: FastAPI app with `/api/v1/health` and `/api/v1/ready` (checks the database), settings from
  environment, JSON logs with a request id on every line and in the `x-request-id` header.
- Web: Vite, React 19, strict TypeScript, Tailwind, shadcn/ui base components, TanStack Router and
  Query, i18next with English and Hindi, installable PWA with an update prompt. The home page shows
  the API health.
- Contracts: empty Foundry project with forge-std.
- Dev stack in `infra/docker-compose.dev.yml` (postgres 16, api with hot reload, web).
- Makefile, CI workflow (ruff, mypy, pytest with postgres, eslint, tsc, vitest, forge, pip-audit,
  pnpm audit), pre-commit hooks, editorconfig, `.env.example`, ADR 0001.
