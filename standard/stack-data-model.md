---
title: "Stack and Data Model"
type: standard
---

# Stack and Data Model

## Summary

Stage 3 of the [q-circle standard](app-standard.md). The stack is decided on the project page with its options. The data model is written down before code. Every store has an owner, a versioned schema and a way forward.

## Rules

- **Stack decision on the project page,** with the options and the reason. A simple default (Python with FastAPI or Flask, SQLite, a frontend without a build step, its libraries vendored with their version) needs no reason. Anything else does.
- **Pinned environment.** Python dependencies are pinned exactly in a lockfile or a fully pinned `requirements.txt`. The Python version is declared. JavaScript uses a committed lockfile. Container base images are pinned by tag.
- **Data model in the repo** (`docs/data-model.md`): tables or schemas with one line per field, and which component writes each store.
- **The database file is named after the slug:** `<slug>.db`, in a data folder named after the app (and `<slug>-test` for the test instance). A backup listing or an ad-hoc `sqlite3` session then says which app it is. An existing app keeps its file name, because renaming a live database is a migration.
- **Versioned schema.** SQLite uses `PRAGMA user_version` with forward migrations, and the app refuses to start on a version it does not know. JSON stores carry a `schema_version` field. Every migration ships with a test that keeps existing rows.
- **An additive change is an in-place upgrade step.** It runs at app start or on a read-write open, never on a read-only one. Stale files are refused before any write. Records written before the change (undo receipts, logs) read the added columns as NULL.
- **Tests compare the schema version with the migrations,** never with a literal: `len(MIGRATIONS)` or the like, so an index-only migration needs no test edit.
- **SQLite durability is decided per app.** WAL with `synchronous=NORMAL` is faster, but the last transaction can be lost on power loss. `FULL` is safer. Choose by whether the data can be fetched again, and record the choice on the app page.
- **A migration command states its restart sequence.** The app reopens its database on start, so a plain restart does not help. The README gives the exact steps: stop the app, move the old database and its `-wal` and `-shm` files aside, run `migrate` in a one-off process of the same build, start. The command refuses to overwrite an existing database or its sidecar files.
- **A data cutover runs from a rehearsed runbook.** Any change that rewrites a live data file has a runbook with three sections:
  - **T (test):** the whole runbook on test, from a fresh copy of the prod backup, rollback and going forward again included. Never reuse an earlier migrated file. If a decision keeps prod data off test, run the prod-data part in a scratch folder with the release code.
  - **P (prod):** the owner's go before the stop; a fresh backup (`.backup`, integrity check, live-against-copy counts, a tar of the rest, checksums, a copy off the host); the migration; counts reconciled against the backup; the owner's go before the start; then the clients, in one listed order.
  - **R (rollback):** rename the old file back and start the previous release. Nothing is deleted without the owner's yes.
  - Every input that decides the result is pinned by sha256. A manual backup run on cutover day may prune that night's archive, so the P backup folders hold the pre-cutover state.
  - When the app takes over writing a legacy file, the runbook names every field it fills with a fixed legacy value and which store holds the real value. R checks the restored copy against the backup with `cmp`.
- **Every state path is listed** in the README's state table, because [Backup and Recovery](backup-recovery.md) is built from that list.
- **Model calls.**
  - Batch work with a language model runs through a locked-down headless call: no tools, settings, MCP or saved session, a pinned model, and an environment holding only the token.
  - An app's first paid model runs use a dedicated API key, so its spend is metered on its own.
  - Generated content is checked by a different, stronger model than the one that wrote it.
  - Spend goes to an append-only ledger by kind, with an optional monthly ceiling checked before each run.
  - Calls are checked in code, not trusted: reserve the worst-case cost before sending, retry once with the errors, keep the better answer, and never replace a fuller answer with an emptier one.
- **A job claim carries boot and process identity.** A worker's claim on a job records the host's boot id and the process start time beside the pid. A claim keyed on a pid alone looks alive after a restart reuses the pid, and the job never runs again. At start, a claim whose identity matches no live process is taken over. A test restarts with a stale claim.
- **Generated content and copyrighted media.** A generated item that cites a source carries a fingerprint of the cited text, and drift refuses the item instead of shipping a wrong citation. Copyrighted media is served from a private content checkout behind the app token, with a size-bounded cache, and never goes into GitHub.

## Done When

- [ ] The stack decision with options is on the project page
- [ ] Dependencies are pinned and the runtime version is declared
- [ ] The data model document and the state table are in the repo
- [ ] The SQLite file is named `<slug>.db`
- [ ] The schema is versioned and migrations are tested
- [ ] The migration restart sequence is in the README
- [ ] A data cutover has a runbook with T, P and R, rehearsed on test from a fresh prod backup
