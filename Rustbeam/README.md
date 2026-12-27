# Rustbeam Archive

Rustbeam is the ClinicFlow historical archive and housekeeping record. It is an
archive, not a trash folder. Nothing is permanently deleted by the housekeeping
process.

## Why Rustbeam exists

The active repository should contain documents with a clear current purpose and
authority. Rustbeam preserves superseded drafts, historical review chains,
duplicate candidates and earlier working documents so that project history,
security evidence and decision provenance remain recoverable without cluttering
the active documentation tree.

## What belongs here

- Superseded versions of documents that have a verified canonical replacement.
- Historical review chains and earlier drafts that contain unique evidence but
  are no longer the current working document.
- Duplicate candidates that were reviewed but not resolved.
- Recovery notes explaining how archived material relates to active documents.

## What must remain in the active repository

- `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`, the
  authoritative O12 decision register.
- Any document currently referenced by that register whose path or wording would
  need to change in order to archive it.
- Canonical architecture, implementation, validation, testing and roadmap
  documents with a current active purpose.
- Application source code, migrations, tests, configuration, environment files,
  secrets, runtime uploads, build outputs and dependencies.

## How to locate archived documents

Start with `Rustbeam/ARCHIVE_INDEX.md`. It records the original path, archived
path, category, reason, canonical replacement (if any) and SHA-256 hashes.

`Rustbeam/HOUSEKEEPING_LOG.md` is the permanent action-by-action audit record.

## How to recover a document

1. Find the exact archived path in `Rustbeam/ARCHIVE_INDEX.md`.
2. Confirm the indexed archived SHA-256 still matches the file.
3. Copy or restore the file to its original path only under a separate,
   explicitly authorized action.
4. Do not treat the recovered file as authoritative merely because it was
   restored. Check `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`
   for the current owner decisions and governance status.

## Authority rule

Archived material is historical evidence only. It is not automatically
authoritative, does not approve implementation, and does not change any V-11,
A-01, F15, 72c, G2 or State 1/2/3 status. Owner decisions and governance
boundaries remain exactly as recorded in the authoritative register.
