---
title: "Backup and Recovery"
type: standard
---

# Backup and Recovery

## Summary

Stage 6 of the [q-circle standard](app-standard.md). Every place the app keeps data is in a backup job. Databases are dumped consistently first. A written restore procedure is run once into a scratch location before the app counts as deployed, and again every six months. A backup you have never restored is a hypothesis.

## Rules

- **Built from the state table.** The README's state table ([Stack and Data Model](stack-data-model.md)) is the include list. Each path is either in the app's backup job or marked "rebuildable" with how.
- **Dump, do not copy.** Snapshot SQLite with its backup API in the job's pre-step. Archive only the dump, never the live WAL files.
- **The pre-step refuses a missing database.** `sqlite3` creates an empty database for a missing path, so the step checks that the file exists and fails the run. The run then fails its missed-run check instead of archiving nothing.
- **Own job and own missed-run check.** Each app's backup job has its own monitor that alerts when the job did not run.
- **Restore procedure in the runbook:** what to extract, where each file goes, how to stop and start the app, and a check that proves the data is back.
- **One tested restore before go-live.** Extract the latest archive into a scratch folder, open each database, compare row counts with the live store, and record the date and result on the deployment page. Repeat after each schema migration.
- **Repeat the restore test every six months,** the same way, and record the date and result.
- **Secrets outside the repo** that the app needs (key files, service-account files) are listed with their backup location.

## Done When

- [ ] Every state path is in the job or marked rebuildable
- [ ] The pre-step dumps each database
- [ ] The pre-step fails on a missing database
- [ ] The restore procedure is in the runbook
- [ ] A restore is tested and recorded on the deployment page
- [ ] It was repeated after the latest migration
- [ ] The next six-month repeat is dated
