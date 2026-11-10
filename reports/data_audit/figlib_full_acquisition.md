# FIgLib acquisition — Task 4 review validation

2026-11-10. **Review fixes and one automated two-archive batch are complete. Full inventory acquisition was authorized on 2026-11-10. Live execution status and release details appear below.**

<!-- FIRESIGHT_FULL_EXECUTION_START -->

## Authorized full acquisition — live execution

Updated 2026-11-10T18:35:46.808392+00:00. **AUTHORIZED — PREPARING LAUNCH**. Run `figlib-full-20261110`.

Verified **4 / 525 archives**, **83,675,384 compressed bytes**, with **242 JPEG members** inventoried by archive inspection. Remaining: **521**. Archive acquisition verifies SHA-256, gzip CRC/EOF, safe tar members and frozen membership digests; bulk JPEG decoding and scientific labeling remain deferred.

Scientific-quarantine records: 1; unverified failure/hold records: 0; excluded empty placeholders: 1.

| Batch | Archives | Globus task | Status | Cleanup |
| --- | ---: | --- | --- | --- |
| batch-0001 | 1 | not submitted / historical manual transfer | destination_verified | False |
| batch-0002 | 2 | 97f2ff81-dd2f-11f1-b1e3-02ffc7f41b19 | SUCCEEDED | True |

The first pilot batch is retained. Only newly verified staging payloads and their owned hard links may be removed. No remote data deletion is performed.

Logs and progress: `.cache/task4_full_launch/`; durable ledger/receipts: the configured Delta projects directory. No GPU jobs, negative footage, training or annotation were started.

<!-- FIRESIGHT_FULL_EXECUTION_END -->

## Final corrections before full acquisition

These corrections acquired **no additional archives**, submitted no Globus tasks and performed no cleanup. Existing acquisition state, receipts and both verified batches remain unchanged; the canonical ledger is still the hash recorded below, with **4 of 525 scope archives verified and 521 remaining**.

- A run finishes successfully when every acquisition-scope object has a completed, matching destination verification, even below `max_batches`. Only explicit empty placeholders are excluded. Failed, quarantined-for-acquisition, pending, missing-proof or inconsistent records remain unverified; scientific holds stay in raw scope. New run summaries distinguish `inventory_verified` from `batch_limit` and report remaining scope explicitly. The exhaustion regression uses a five-batch cap, finishes after one simulated batch, and confirms that replay neither stages nor submits another task. Existing completed run files are not migrated or rewritten.
- Production Delta verification retains independent compressed-file SHA-256, size/stability checks, gzip CRC/EOF, bounded safe tar inspection, JPEG membership/count and pinned filename/epoch digests. **It does not decode JPEGs.** Receipts record `jpeg_decoding_performed=false`; image decoding/content quality remains a required later processing step. The earlier 121-image validation below is historical sample evidence, not a production login-node decoding policy. The retained implementation streams the archive for CRC/EOF and tar inspection in separate passes; there is no extraction or whole-archive memory load.
- Verification has a **900-second remote deadline**, TERM then forced stop after 5 more seconds, and a **930-second SSH-client deadline**. Optional `ssh.verification_timeout_s` may lower the 900-second cap; lightweight control requests retain 55-second limits. These are bounded operational defaults, not a benchmark of full-size batches. If necessary checks exceed the cap or become unsuitable for login-node use, stop and move that work to the appropriate authorized processing workflow. This task adds no processing jobs.
- Cleanup's 120-second freshness window starts when the verified response is received, while also checking its completion timestamp. A simulated five-minute verification now permits immediate fresh cleanup. Timeout/interruption imports no successful receipt, removes no staging files and grants no cleanup permission; resumption issues a fresh challenge and reuses the recorded task. A remote receipt left by a disconnected verifier is not automatically imported. Existing catalog-lock recovery rules still apply after abrupt process termination.

**208 tests passed locally and 208 on Delta**, with no failures, errors or skips; both dependency checks passed. Remote/local code hashes match. The existing master (PID 74235) was reused. A code-sync client exceeded 55 seconds; inspection confirmed that its guarded remote update had completed and its file hashes matched before accepting the remote test result. A harmless remote watchdog probe exited 124 after 1.008 seconds. Preservation checks matched 17 local state/receipt/staging file hashes, 26 remote state/raw entries (state hashes and raw size/inode/mtime), and the unchanged canonical ledger. No new data verification receipt was generated for the real batches.

## Scope and preservation

All 526 frozen sequence candidates, source identities, eligibility decisions and provisional incident relationships remain in the ledger. Exact URLs define acquisition objects; similar names, ETags or sampled frames do not establish whole-archive duplication. No smoke labels or independent-fire identities were assigned.

| Current reconciliation | Archives | Compressed bytes |
| --- | ---: | ---: |
| All candidates | 526 | 37,741,834,539 |
| Raw-preservation scope | 525 | 37,741,834,389 |
| Completed on Delta | 4 | 83,675,384 |
| Pending, including quarantined scientific evidence | 521 | 37,658,159,005 |
| Excluded empty Gilman placeholder | 1 | 150 |

`20241108_ResortFire_rm-s-mobo-c` (59,026,255 bytes) is now **included for acquisition as quarantined scientific evidence**. The previous `duplicate_misassigned_sequence_hold` eligibility decision is unchanged. Its separate `scientific_quarantine` field carries the unresolved alias/misassignment concern into future transfer manifests. Whole-archive duplication remains unproven; other eligibility decisions and provenance are preserved.

The migration retained completed objects and revoked legacy receipt-only cleanup permission. Its prior value remains in `legacy_cleanup_eligible`, with a policy-history entry. Backups precede migration locally and code changes remotely. All **1,521 prior data/test-file hashes** were checked unchanged, along with every existing eligibility row and frozen input hash.

The previous work is intact:

- **batch-0001:** `20160722_FIRE_mg-s-iqeye.tgz`, 17,101,090 bytes, SHA-256 `021850286d6ef1d0b2bfbc9f0d3c48d3baf5aa5862fbb0fbbc0cfc39b01cfefd`; manifest 3,056 bytes, SHA-256 `da3839a3d5c726bcbf151ec022b6bb49e8424b687738e7ff9627b8aeed01543a`. Both Mac staging names/hard links and both Delta files remain. Its earlier full validation decoded 41 JPEGs at 1600×1200 RGB. This batch was neither repeated nor cleaned.
- **Task 3 Otay Lakes:** the existing 28,789,927-byte archive remains adopted in place under `raw/figlib_archive_probe/`, SHA-256 `88cf015f1a9846297fe7a726cfab68c11e499911a879b3a518dd571ba095d3f4`. No extra copy was acquired.
- The historical Delta ledger `catalog_verified_cycle_1.json` remains SHA-256 `52837fbd31b7a8d89cf5a8aba5144deb8e1413259a5bdb5277775c2a42dc5caa`.

## Receipt replay correction

Receipt imports validate source/manifest identity and every expected object. Per-object receipt watermarks reject older verification results, including **success → failure → replay of the old success**. Reimporting the current receipt is idempotent. Legacy verification ordering uses the trusted verifier's timezone-aware timestamp; automated verification also requires a persisted, current nonce/generation tied to the batch, manifest, task and purpose. An older challenge cannot become current again.

**Importing a receipt always leaves `staging_cleanup_eligible=False`.** Cleanup requires a successful recorded automated task and a new SSH destination verification performed inside the catalog lock. The returned challenge must match; every destination archive must pass SHA-256 and gzip/tar/membership checks. Production JPEG decoding is deferred. The response must be fresh, and cleanup expires 120 seconds after its receipt, independently of verification duration. This prevents an old successful receipt from authorizing removal after a later failure.

Cleanup records inode/device/size/hash and both owned names before unlinking. It refuses symlinks, unexpected hard links, changed files and unexplained missing files. Per-name intent is persisted before removal; a partial-cleanup restart requires another live destination verification. It removes only the new batch's archive names and corresponding `_partials` hard links, retaining its manifest, receipts and ledger. Completed cleanup does not retain reusable permission. This is a current integrity check, not protection against future destination corruption or external writers.

## Official Globus CLI automation

Installed **Globus CLI 3.44.0 / SDK 4.9.0** in ignored `.cache/globus-cli/`, separate from FireSight's Python environment. The user completed browser login and Delta collection consent for the `firesight` profile. Credentials remain in the official CLI's per-user store; none were copied into the repository or onto Delta.

| Collection | Discovered and checked UUID |
| --- | --- |
| FireSight-Mac | `6ea745f8-dd22-11f1-9b7b-0effda64b40f` |
| NCSA Delta | `2d66a243-4a3f-4578-9d7f-1935fb5fba8f` |

The Mac UUID was found in the existing Globus Connect Personal public collection-ID file and confirmed through authenticated Transfer search. Delta's exact display name, NCSA organization, mapped-collection type and access to the intended directory were confirmed through the same service. No collections were created.

`firesight.data.figlib_globus`, `scripts/figlib_delta_transfer.py` and the `automate` command implement sequential, explicitly bounded runs:

1. Pin run limits, configuration and batch ownership. Check Mac free space, Delta filesystem capacity, and shared HDD/projects byte **and file** quotas before staging; recheck destination quota before initial submission.
2. Stage serially against frozen source sizes/strong ETags, preserving persistent byte budgets and resumable ranges. Default batch payload is **1.5 GB**, with a **2 GB** request budget and **2 GB** free-space/quota reserve.
3. Reserve a destination batch folder exclusively for this run. Refuse unowned directories, unexpected entries and differing existing files. No mirroring or destination deletion is enabled. Reservation is cooperative; unrelated external writers must not modify an active batch directory.
4. Obtain and persist a Globus submission ID. Validate and persist the official CLI's exact dry-run request, then submit only the listed files with checksum verification, checksum sync and quota-error failure enabled. Every item is explicitly nonrecursive. A lost submission response reuses the same submission ID and request.
5. Persist the task UUID and monitor its status. Authentication errors, failed tasks and unexpected state stop the run while retaining staging. A successful task triggers independent SSH verification and guarded cleanup.
6. Publish the small updated ledger to projects using checksum-checked compare-and-swap, retaining immutable before/after snapshots. A lost publication response is safe to retry. Proceed to another batch only within the run's explicit limit while acquisition-scope archives remain unverified.

SSH reused the existing master (PID 74235), with BatchMode and a failing fallback proxy to prevent fresh connection/authentication if the master disappears. No other master, allocation, Slurm job or GPU task was created. All processing here was lightweight setup/testing and two-archive validation.

## Live automated validation: batch-0002

Selected two previously untransferred, small archives from different years/cameras: the 2016 iqeye view and 2019 Pauma `mobo-m` view. No Resort archive or additional batch was downloaded during this validation.

Delta directory: `/work/hdd/bidb/mmiovski/firesight/raw/figlib/batch-0002/`.

| Transferred file | Bytes | SHA-256 |
| --- | ---: | --- |
| `20160718_FIRE_mg-s-iqeye.tgz` | 19,170,576 | `56d11f3e1cedfa1710a4bf75b7a593e6b7a0387ac1681e7188ed53a8f797ab26` |
| `20190610_Pauma_bh-w-mobo-m.tgz` | 18,613,791 | `caefabcc5a217f8aad4ec4b7a3f3bf22daa7415c0169b2f30143f307bb696f56` |
| `transfer_manifest.json` | 5,846 | `9f69ff77b3637a00ec3cc957f6d14987db65e424e778cdb609cd87fdebd8650c` |

**Globus task:** `97f2ff81-dd2f-11f1-b1e3-02ffc7f41b19`; **submission ID:** `97f30049-dd2f-11f1-aaf1-02ffc7f41b19`.

The task reports **SUCCEEDED**, 3 files / **37,790,213 bytes**, zero faults, no skipped files, `verify_checksum=true`, `sync_level=3`, `delete_destination_extra=false`. Request/completion times were 17:55:31–17:55:46 UTC; service-reported effective throughput was **2,406,376 bytes/s**. Its `bytes_checksummed` counter was 0; independent SHA-256 verification, rather than that counter or task status alone, establishes destination integrity.

Actual HPWREN archive bodies totaled **37,784,367 bytes**, below the validation's 100 MB persistent budget and 50 MB payload limit. An early collection-lookup compatibility error stopped before downloads; a subsequent CLI batch-option error stopped before task creation. Both were corrected and covered by tests/dry-run validation. The staged payload and original submission ID were reused; neither error caused another archive download or a second task.

Delta's independent verification passed both compressed checksums, gzip CRC/EOF, safe tar members, frozen filename/capture-epoch digests and **all 121 JPEG decodes**:

| Archive view | Tar members | JPEGs decoded | Dimensions / Pillow mode | Expanded tar bytes |
| --- | ---: | ---: | --- | ---: |
| 2016 mg-s-iqeye | 43 | 41 | 1600×1200 RGB | 19,326,464 |
| 2019 Pauma bh-w-mobo-m | 83 | 80 | 1280×960 RGB | 19,107,328 |

The `mobo-m` identifier does not imply a Pillow grayscale mode: these JPEGs decoded as RGB. Decoding certifies integrity, not scene content or smoke labels. JPEGs were streamed one at a time without extraction.

After verification, cleanup removed exactly four names: the two staged archives and their two associated hard links. Unique allocated payload blocks fell from **37,789,696 bytes to zero**. Mac filesystem free space increased from **62,083,526,656 to 62,121,320,448 bytes**, an observed increase of **37,793,792 bytes** (other filesystem metadata/activity can affect this measurement). The batch manifest remains. A later independent SSH check reproduced every transferred file's size/SHA-256 and confirmed the destination ownership marker, unchanged batch-0001 and historical ledger. No Delta files were deleted.

Before submission, rounded shared quotas reported HDD usage 28.59 GiB against a 1000 GiB soft quota, and projects usage 33.36 GiB against 500 GiB; both byte and inode headroom exceeded this batch plus the reserve. These are allocation-wide observations, not personal reservations or guarantees for future batches.

## Tests, persistent evidence and safe reproduction

**208 tests passed locally; 208 passed on Delta.** Project dependency checks passed without modifying the existing project environments or adding modeling frameworks. Coverage includes multiple archives per batch, interrupted staging/submission/active transfers, exact submission reuse, stale/replayed receipts, current verification failure, expired proofs, partial cleanup, foreign hard links, authentication/consent failure, SSH-master loss, capacity/quota failure, run ownership/configuration pinning, ledger-publication response loss, early inventory exhaustion, unresolved-record accounting, production decoding deferral, verification deadlines and interruption recovery.

A real completed-run replay was guarded against all network calls: it returned complete with **zero downloads, transfers or verification calls**, no ledger/run-file hash changes and no further cleanup. The two newly acquired objects remain completed; the empty placeholder remains excluded.

Persistent local evidence is under ignored `data/interim/figlib/acquisition_v1/`: `catalog.json`, `automation_validation.json`, `runs/task4-review-two-archives.json`, and `runs/receipts/`. Earlier receipts and cycle summaries remain. Earlier test XML, baseline backups and the official dry-run request remain in ignored `.cache/task4_review/`. Final-correction test XML, backups and preservation/timeout evidence are in `.cache/task4_final_corrections/` locally and on Delta.

Delta's canonical ledger is `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/catalog.json`, SHA-256 **`98d8115e97262dd8422939e7f26a45296a76f365f792807d55ae0ee24c2fd895`**. Its matching immutable `catalog-<sha256>.json` and original before-migration snapshot are retained beside it. The live receipt is `receipts/batch-0002-442341c4f00943b7872c765aff1dfbc8.verification.json`. Test XML is in the remote repository's `.cache/task4_review/`.

The following only inspects state or replays the **already completed, single-batch** run; it cannot start a third batch:

```sh
.venv/bin/python scripts/figlib_acquire.py status
.venv/bin/python scripts/figlib_acquire.py automate \
  --run-id task4-review-two-archives --max-batches 1 \
  --sequences 20190610_Pauma_bh-w-mobo-m 20160718_FIRE_mg-s-iqeye \
  --batch-bytes 50000000 --transfer-budget 100000000 --max-archives 2 --wait
```

Use the same run ID/configuration/limits to resume interruptions. Do not reset counters, change run specifications, remove stale locks without inspection, or resubmit a failed task under a fresh ID automatically. Conflicting files, source revisions or failed integrity checks require review. The default mode performs one monitor step; `--wait` continues monitoring sequentially until verified inventory exhaustion or that run's explicit batch limit; an empty candidate list containing unresolved archives is not inventory completion.

## Review before full acquisition

There is no unresolved blocker for this validation cycle. **The user authorized full acquisition on 2026-11-10.** Review the code, 525-archive preservation scope and quarantine treatment, staging/cleanup policy, and durable export capacity. Keep Globus Connect Personal and the Mac awake during transfers; renewed CLI consent or an unavailable SSH master requires user action. Shared quotas must be rechecked for every batch. Failed Globus tasks remain stopped for inspection rather than being silently replaced.

Delta is temporary infrastructure. Export required archives, manifests, configuration and results to durable storage, verify them, then remove FireSight's Delta files only during separately authorized project teardown. Cleaning Mac staging makes the destination the retained payload copy; this verification does not constitute an independent backup. Full-corpus decoding/processing belongs in a later approved compute workflow. No negative footage, alignment, model work or full inventory run occurred here.

Credit: “Data courtesy of HPWREN, University of California San Diego (https://www.hpwren.ucsd.edu/).”

Continue to follow [HPWREN's data-use terms](https://www.hpwren.ucsd.edu/cc.html), checked again on 2026-11-10, including the archived-data CC BY-NC 4.0 conditions, prescribed HPWREN/UC San Diego attribution, Dewangan et al. (2022), *Remote Sensing* 14(4), 1007 citation, and publication disclaimer documented in the Task 3 audit. Source archives came from the [official FIgLib archive](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/index.html). Automation follows the [official Globus CLI quickstart](https://docs.globus.org/cli/quickstart/), [transfer reference](https://docs.globus.org/cli/reference/transfer/) and [profile documentation](https://docs.globus.org/cli/environment_variables/). Publisher-provided SHA-256 values are unavailable; local/Delta agreement establishes transfer identity, not publisher authenticity or scientific incident identity.

## Full-acquisition release and launch

The approved scope remains 525 distinct archives (37,741,834,389 compressed bytes), with 4 already verified and 521 remaining at launch. Defaults remain 1.5 GB batches and 2 GB persistent request budgets. The first pilot batch is retained. The launcher delegates all acquisition, transfer, verification and cleanup to the reviewed engine; it adds append-only execution logs, periodic progress snapshots, safe-stop reporting and final Delta path/size/storage reconciliation. A macOS launchd job will run it with an idle-sleep assertion, independently of the interactive app. It stops on errors instead of repeatedly retrying authentication or resetting state. Source release and the final preflight are recorded in ignored `.cache/task4_full_launch/`. The managed execution section is updated automatically and remains local for review; no automatic follow-up commits are performed.
