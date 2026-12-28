# Offline metadata-only guards — portable candidate v1

**Demonstration package. No production data, connectors, media, credentials or authority to publish.** Python 3.11+ standard library; no pip dependencies. Both guard programs only read caller-supplied JSON and write a result to stdout. They neither query Drive nor run TTS/ASR, edit sheets, upload, delete, or acquire locks.

## Quick start (synthetic fixture only)

Use a newly created output path; `make_examples.py` refuses to overwrite a directory. All sample IDs and hashes are fictional. Never send these sample values to a connector.

```text
python -B verify_offline.py
python -B make_examples.py demo
python -B guard_preexistencia_radio.py demo/policy.json demo/target.json demo/snapshot.json
python -B guard_publicacao_radio.py pre demo/policy.json demo/request.json
python -B guard_publicacao_radio.py post demo/policy.json demo/request.json --readback demo/readback.json
```

Use `python -B` to avoid bytecode writes. The bundled `examples/` JSON files use an intentionally historical snapshot; the standalone pre-existence CLI should return N/D for it. `make_examples.py` refreshes *synthetic* capture time solely for local demonstration. It does not fetch, mint, or authenticate real evidence.

## Contract and exit status

`policy.json`: `{years: {YYYY: {ancestors: [{id,name}, ...four], months: {MM: {id,name}}}}}`. Canonical chain of six folder objects: root > year > daily bulletins > radio audio > month > day. Names and date/weekday rules in the code are the established BOLETIM naming convention; not a generic NJUD/GIRO validator. Actual private IDs are supplied only by the authorized operator, outside version control. `chain`: each folder requires `id`, `name`, `mimeType`, exact single `parents` (except root); `trashed=false` or provider proof. Where a connector omits trash status, use `active_search_evidence`: successful unfiltered `trashed = false` query results with exact `id`, `title`, `mime_type`, `parent_ids` for child folders. Never fabricate metadata not present in a response.

`target`/`master`: ISO date, positive integer number, canonical `.mp3` name and SHA-256/bytes for publication (positive integer). Pre-synthesis target may omit name/hash before generation. Identity match is date+B, name or actual SHA when available; an existing match leads to retention for gate, **not** replacement or resynthesis. Source identity/revision/hash, VoiceStudio history/local masters, editorial approval, and correct local destination are separate mandatory preflights.

`request`: `master`, `chain`, `destination_id`, `month_pages`, `destination_pages`, optional `active_search_evidence`. Every listing page has `parent_id`, `request_token` (null first, exact subsequent token), `next_token` (null only at final), `unfiltered=true`, `incompleteSearch=false`, `files`. File metadata includes `id`, `name`, `mimeType`, exact `parents`, positive `size`, `sha256Checksum` for audio. For pre-existence only, documented direct-child listing scope may explicitly supply `parent_scope_proof=google_drive_list_folder_page_direct_child` if the connector omits parents; folder parent still requires evidence. Missing/contradictory evidence, nonterminal pagination, duplicated IDs, wrong lineage/destination, or collision fails closed; unknown file trash status does not authorize ignoring a collision. A malformed nonboolean/non-null trash status is rejected rather than treating the inventory as proven.

`snapshot`: `source=google_drive_list_folder_page`, `chain`, `month_id`, `captured_at` UTC, `serial_guarded_since_capture`, complete `month_pages` and `day_pages` mapping every day-folder ID to complete pages. A match from stale evidence still blocks; absence requires complete current coverage (default 900 seconds, configurable within 1–3600) and single-writer protection since capture. A fresh flag is caller evidence, never independent verification by these guards. Do not assert it without actual lock/scope. Check for direct monthly and all official child day folders, not just desired leaf. No absence claim outside supplied scope.

`readback`: `uploaded_id`, `pre_proof_sha256` exact returned preflight digest, independently obtained `file` metadata, current complete `destination_pages`. Revalidate exact identity/name/parent/checksum/bytes, MIME `audio/mpeg` in both readback and listing, and uniqueness. Post only covers fresh CREATE, **not** existing-ID replacement or reconciliation. `unknown_new_create_and_list_proof` is not verified `trashed=false`; preserve that uncertainty. Perform preflight and post-readback under the same independently verified writer lease and current metadata. The guards do not authenticate timestamps or source responses or acquire a lease themselves.

| CLI | 0 | 2 | 3 |
|---|---|---|---|
| `guard_preexistencia_radio.py` | Scope complete and fresh, no equivalent | N/D/error: stop and refresh or investigate | Existing master: retain, inspect and gate |
| `guard_publicacao_radio.py pre/post` | Metadata pre/post proof matches | Block (including collision or malformed proof) | not used |

Unexpected nonzero or malformed JSON output also means HOLD. A zero exit from either guard is not permission to synthesize, publish, delete, or mark an item approved. Use exact source/revision/hash, local lookup, independently approved editorial/technical gate, authorized single writer, and Drive/Sheet readback. This validator covers only supplied metadata, not the remote service authenticity; do not replay or forge proofs.

## Scope exclusions and release gate

The existing production-specific incremental receipt parser and exception registry require a separate follow-up: extract portable core, require explicit paths, external private signed/pinned policy, synthetic fixtures (instead of real proof files), and fail-closed exact delta tests. Neither parser nor real state is included.

The two guard modules are based on the inspected local versions, with defensive changes limited to this portable candidate and four synthetic regressions (26 tests total). A shared trash-status validator rejects malformed values in folders, all listing items and independent readback (only boolean, null or omitted is accepted). Positive folder search proof cannot repair malformed trash metadata. Publication post requires both readback and current listing MIME type `audio/mpeg`. The 22 original fixture cases remain unchanged. These corrections are not deployed to production. `verify_offline.py` replaces network constructors with immediate failure for the unit test process. `make_examples.py` only uses synthetic fixture builders. Before public versioning: independent code review, verify no real identifiers or paths, run clean checkout tests on supported Windows/Python3.11+, validate connector adapter completeness against authorized real read-only metadata separately, and obtain the operator's approval. Do not copy a private config, receipt, transcript, audio, or proof into the repo.
