# Recovery Notes

This directory records how archived ClinicFlow material should be interpreted and
recovered. It is descriptive only and does not authorize restoration into the
active repository.

## General recovery rule

1. Locate the file in `Rustbeam/ARCHIVE_INDEX.md`.
2. Verify the archived SHA-256 matches the index.
3. Confirm that no active canonical replacement has superseded the document.
4. Restore only under a separate, explicitly authorized housekeeping action.
5. Do not treat restored material as authoritative. For security decisions, the
   sole authoritative register remains
   `docs/security/CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER.md`.

## Note for HK-001

`CF_SEC_1_C_O12_STAGE1_CONSOLIDATED_DECISION_REGISTER_V11R1_UPDATED.md` was the
historical V11-R1 update source. It explicitly identifies the active consolidated
register as authoritative. It must not be restored as a competing final register.

## A2.2 Group 2 public-definer contract chain retained

Four A2.2 Group 2 public-definer contract documents were initially moved:

- `A2.2_GROUP2_PUBLIC_DEFINER_FUNCTION_CONTRACT_SPEC.md`
- `A2.2_GROUP2_PUBLIC_DEFINER_CONTRACT_CORRECTION_ADDENDUM.md`
- `A2.2_GROUP2_PUBLIC_DEFINER_CONTRACT_FINAL_REVIEW_ADDENDUM.md`
- `A2.2_GROUP2_PUBLIC_DEFINER_CONTRACT_ACCEPTANCE_CANDIDATE.md`

All four moves were reversed because active evidence documents cite these files
by bare filename. The whole chain was retained in
`docs/architecture-evolution/` rather than rewriting historical text merely to
repair links. See HK-016, HK-017, HK-019 and HK-020 in the housekeeping log.
The active clarification remains
`docs/architecture-evolution/A2.2_GROUP2_PUBLIC_DEFINER_CONTRACT_FINAL_ACCEPTANCE.md`;
no archived A2.2 file exists in Rustbeam.

## Integrity

No transformation was applied to any archived file. Original and archived
SHA-256 hashes are recorded in `Rustbeam/ARCHIVE_INDEX.md` and were confirmed
equal at the time of the move.
