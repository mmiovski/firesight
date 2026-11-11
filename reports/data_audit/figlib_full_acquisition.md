# FIgLib acquisition — Task 4 review validation

2026-11-10. **Review fixes and one automated two-archive batch are complete. Full inventory acquisition was authorized on 2026-11-10. Live execution status and release details appear below.**

<!-- FIRESIGHT_FULL_EXECUTION_START -->

## Authorized full acquisition — live execution

Updated 2026-11-11T02:04:47.478287+00:00. **COMPLETE**. Run `figlib-full-20261110`.

Verified **524 / 524 archives**, **37,674,897,661 compressed bytes**, with **41,670 JPEG members** inventoried by archive inspection. Remaining: **0**. Archive acquisition verifies SHA-256, gzip CRC/EOF, safe tar members and frozen membership digests; bulk JPEG decoding and scientific labeling remain deferred.

Scientific-quarantine records: 3; unverified failure/hold records: 0; excluded empty placeholders: 1; explicit source exclusions: 1 of 525 original nonempty archives.

| Batch | Archives | Globus task | Status | Cleanup |
| --- | ---: | --- | --- | --- |
| batch-0001 | 1 | not submitted / historical manual transfer | destination_verified | False |
| batch-0002 | 2 | 97f2ff81-dd2f-11f1-b1e3-02ffc7f41b19 | SUCCEEDED | True |
| batch-0003 | 19 | 8cdbcfd0-dd36-11f1-812f-02ffc7f41b19 | SUCCEEDED | True |
| batch-0004 | 16 | 327f10df-dd38-11f1-a8c0-02ffc7f41b19 | SUCCEEDED | True |
| batch-0005 | 19 | 970dec03-dd39-11f1-9c6f-02ffc7f41b19 | SUCCEEDED | True |
| batch-0006 | 18 | df157e3a-dd3a-11f1-a011-0effda64b40f | SUCCEEDED | True |
| batch-0007 | 20 | 2329f0b9-dd3c-11f1-a033-0affd629e535 | SUCCEEDED | True |
| batch-0008 | 21 | 55021a6d-dd3d-11f1-b615-0affd629e535 | SUCCEEDED | True |
| batch-0009 | 21 | a05d2721-dd3e-11f1-aaed-02ffc7f41b19 | SUCCEEDED | True |
| batch-0010 | 20 | 04df396b-dd40-11f1-b497-02ffc7f41b19 | SUCCEEDED | True |
| batch-0011 | 21 | 3ef21924-dd41-11f1-a181-02ffc7f41b19 | SUCCEEDED | True |
| batch-0012 | 21 | 7c26620f-dd42-11f1-8886-0affd629e535 | SUCCEEDED | True |
| batch-0013 | 22 | d468fed3-dd43-11f1-96d1-02ffc7f41b19 | SUCCEEDED | True |
| batch-0014 | 18 | 20279fd5-dd45-11f1-9130-0affd629e535 | SUCCEEDED | True |
| batch-0015 | 21 | 786fdb83-dd46-11f1-b3bc-02ffc7f41b19 | SUCCEEDED | True |
| batch-0016 | 19 | c6b9f726-dd47-11f1-b4e6-02ffc7f41b19 | SUCCEEDED | True |
| batch-0017 | 22 | 124cf3ea-dd49-11f1-9b75-0effda64b40f | SUCCEEDED | True |
| batch-0018 | 20 | 5c96c19a-dd4a-11f1-a87d-02ffc7f41b19 | SUCCEEDED | True |
| batch-0019 | 16 | 9a89e1b0-dd4b-11f1-ab8d-0affd629e535 | SUCCEEDED | True |
| batch-0020 | 24 | dea29d7a-dd4c-11f1-9d4d-0affd629e535 | SUCCEEDED | True |
| batch-0021 | 24 | 2a582201-dd4e-11f1-bcdf-0affd629e535 | SUCCEEDED | True |
| batch-0022 | 24 | 7eb00999-dd4f-11f1-846f-02ffc7f41b19 | SUCCEEDED | True |
| batch-0023 | 22 | d943f62f-dd50-11f1-a19c-0effda64b40f | SUCCEEDED | True |
| batch-0024 | 25 | 03cb8888-dd63-11f1-ae5d-0affd629e535 | SUCCEEDED | True |
| batch-0025 | 21 | 866cb943-dd6b-11f1-a31a-0effda64b40f | SUCCEEDED | True |
| batch-0026 | 18 | 1bdd3a93-dd71-11f1-a9e7-0affd629e535 | SUCCEEDED | True |
| batch-0027 | 21 | 964dd61c-dd72-11f1-ac88-02ffc7f41b19 | SUCCEEDED | True |
| batch-0028 | 7 | d73bac32-dd73-11f1-9e87-02ffc7f41b19 | SUCCEEDED | True |
- Excluded `20250804_CoolFire_bi-w-mobo-c`: Excluded by explicit user policy: 40 literal %%2B archive names differ from publisher %2B display names; no exact annotated membership or byte-identical alias explanation. Original annotations remain unresolved. Ordinary reconciliation previously refused; all source evidence is retained.; evidence `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_exclusions/20250804_CoolFire_bi-w-mobo-c/v1`. Not verified or scientifically eligible.

Source metadata corrections: 31. Each retains original evidence and an exact per-archive reconciliation.
- `20250709_SteeleFire_sm-n-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250709_SteeleFire_sm-n-mobo-c/v1`.
- `20241216_PrescribedFireNearWitchCreek_bm-s-mobo-c/v1`: 78 → 158 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20241216_PrescribedFireNearWitchCreek_bm-s-mobo-c/v1`.
- `20250101_Fire_dwpgm-s-mobo-c/v1`: 41 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250101_Fire_dwpgm-s-mobo-c/v1`.
- `20241113_Fire_dwpgm-s-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20241113_Fire_dwpgm-s-mobo-c/v1`.
- `20250122_BernardoFire_ch-s-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250122_BernardoFire_ch-s-mobo-c/v1`.
- `20250801_BernardoFire_bl-n-mobo-c/preservation-v1`: 40 → 122 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250801_BernardoFire_bl-n-mobo-c/preservation-v1`.
- `20250709_SteeleFire_lp-w-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250709_SteeleFire_lp-w-mobo-c/v1`.
- `20250120_TedWilliamsFire_wc-w-mobo-m/v1`: 41 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250120_TedWilliamsFire_wc-w-mobo-m/v1`.
- `20250121_LiliacFire_rm-s-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250121_LiliacFire_rm-s-mobo-c/v1`.
- `20250616_MissionFire_rm-s-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250616_MissionFire_rm-s-mobo-c/v1`.
- `20250101_Fire_69bravo-e-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250101_Fire_69bravo-e-mobo-c/v1`.
- `20241113_Fire_dwpgm-w-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20241113_Fire_dwpgm-w-mobo-c/v1`.
- `20250501_FelipeFire_ml-n-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250501_FelipeFire_ml-n-mobo-c/v1`.
- `20250121_PalaFire_rm-s-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250121_PalaFire_rm-s-mobo-c/v1`.
- `20250429_TrailFire_rm-w-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250429_TrailFire_rm-w-mobo-c/v1`.
- `20250516_AcademyFire_wc-n-mobo-c/v1`: 40 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250516_AcademyFire_wc-n-mobo-c/v1`.
- `20250710_SpringsFire_lp-n-mobo-c/v1`: 41 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250710_SpringsFire_lp-n-mobo-c/v1`.
- `20250123_GilmanFire_tdlln-s-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250123_GilmanFire_tdlln-s-mobo-c/v1`.
- `20250716_DaleBradfordFire_hp-n-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250716_DaleBradfordFire_hp-n-mobo-c/v1`.
- `20250709_SteeleFire_om-n-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250709_SteeleFire_om-n-mobo-c/v1`.
- `20250724_PostaFire_mlo-s-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250724_PostaFire_mlo-s-mobo-c/v1`.
- `20250514_PrescribedFire_hp-e-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250514_PrescribedFire_hp-e-mobo-c/v1`.
- `20250226_PennyFire_ml-w-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250226_PennyFire_ml-w-mobo-c/v1`.
- `20250123_Border2Fire_om-w-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250123_Border2Fire_om-w-mobo-c/v1`.
- `20250530_HendersonFire_bh-w-mobo-c/v1`: 41 → 81 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250530_HendersonFire_bh-w-mobo-c/v1`.
- `20250610_CahuillaFire_hp-n-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250610_CahuillaFire_hp-n-mobo-c/v1`.
- `20250724_PostaFire_ws-w-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250724_PostaFire_ws-w-mobo-c/v1`.
- `20250123_Border2Fire_om-w-mobo-m/v1`: 41 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250123_Border2Fire_om-w-mobo-m/v1`.
- `20250612_HighwayFire_hp-e-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250612_HighwayFire_hp-e-mobo-c/v1`.
- `20250617_MonteFire_cp-w-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250617_MonteFire_cp-w-mobo-c/v1`.
- `20250520_CrossingFire_hp-n-mobo-c/v1`: 40 → 80 JPEGs; evidence: `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/source_revisions/20250520_CrossingFire_hp-n-mobo-c/v1`.

The first pilot batch is retained. Only newly verified staging payloads and their owned hard links may be removed. No remote data deletion is performed.

Final Delta archive storage: **37,674,897,661 logical bytes**, **37,676,118,016 allocated bytes**, 524 regular archive files. All expected paths and sizes reconciled with the independently verified ledger. Acquisition manifests/receipts/snapshots: 226,848,768 allocated bytes. These measurements cover acquisition data and manifests, not the Python environment or unrelated files.

The entire approved raw-acquisition scope is reconciled. Preserve the ResortFire scientific quarantine; schedule image decoding/data-quality review in the appropriate later processing workflow. Do not infer smoke labels or independent incident identities from acquisition completion. Export and verify final artifacts outside Delta before separately authorized remote teardown.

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

### Batch 0024 stopped: source-listing/archive discrepancy

At 2026-11-10 21:58 UTC, acquisition stopped on `20241113_Fire_dwpgm-s-mobo-c`. The frozen listing expects **41 JPEGs**; read-only inspection of the fully downloaded **38,708,226-byte** archive found **81 JPEG members** (84 tar members total). Gzip CRC/EOF passed; this alone does not establish correspondence with the frozen source inventory or scientific correctness. The archive SHA-256 is `e2271eedc5ad5c6b48cdb1d60b3330007aa672d64e105c03392848eca5bbb8b7`. No JPEGs were decoded during this inspection.

Batch 0023 completed: 22 archives, 1,478,511,055 bytes, independently verified on Delta and Mac staging cleaned. The run remains **STOPPED at 432/525 verified archives (31,334,637,851 bytes); 93 remain unverified**. Batch 0024 has no submitted Globus task. Its staged files, the mismatching archive, existing receipts, budgets and ledger are preserved. The original pilot remains retained.

Diagnostic evidence: `.cache/task4_full_launch/batch-0024-mismatch-inspection.json`. Review the frozen HTML/listing and archive membership before any explicit inventory reconciliation; do not lower integrity checks, skip the archive, reset state, or restart unchanged. Monitoring is paused pending review.

### Reviewed source-inventory correction: 20241113_Fire_dwpgm-s-mobo-c

Resolved on 2026-11-10. The [official sequence listing](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/20241113_Fire_dwpgm-s-mobo-c/index.html), frozen HTML and archive-embedded HTML are **byte-for-byte identical** (5,200 bytes; SHA-256 `0036b129c299c31b6f6199498f389c97f5f98eb3a99261a419c2957deed1bc77`). All show 81 displayed JPEG filenames. The 40 pre-reference hyperlinks incorrectly append `%2B` after `.jpg`; the original parser omitted those links and inventoried only the 41 correctly formed links. This is a publisher hyperlink defect plus an incomplete derived inventory, not observed evidence of a changed archive. Multipart ETags are identity tokens, not publisher SHA-256 checksums.

Every displayed filename matches an actual JPEG basename under the exact archive directory `Data/HPWREN-FIgLib/HPWREN-FIgLib-Data/20241113_Fire_dwpgm-s-mobo-c/`; no missing, extra or duplicate JPEG names were found. All 81 timestamps and offsets imply reference epoch `1731520053` (2024-11-13 17:47:33 UTC), spanning offsets −2,400 to +2,400 seconds. The original 41-frame parsed inventory is an unchanged subset. The archive URL, 38,708,226-byte size, ETag `"7ea823542e703c781ccc8e15d43f78d7-5"` and last-modified value match the original HEAD metadata; the retained archive SHA-256 is `e2271eedc5ad5c6b48cdb1d60b3330007aa672d64e105c03392848eca5bbb8b7`.

Version `20241113_Fire_dwpgm-s-mobo-c/v1` preserves the frozen listing, freshly retrieved listing (2026-11-10 23:27:56 UTC), HTTP response metadata, archive HEAD, embedded HTML, original catalog/run snapshots, original sequence metadata, exact 81-frame paths/timestamps/offsets and per-member SHA-256 values. Evidence is under ignored `data/interim/figlib/acquisition_v1/source_revisions/` and independently SHA-256 checked in the corresponding Delta projects manifest directory. The current publisher HTML has the same hash as the frozen copy; this version records a corrected interpretation, not a publisher content revision.

Only the affected acquisition record's expected count/digests, acquisition status/phase and appended provenance were changed. Its scientific eligibility, prior errors, source identity and all unrelated objects, batches and persistent budgets are preserved. The frozen inventory and eligibility files were not changed. Corrected filename SHA-256: `c84158eacee2b7404d47502b92c10756b36142be3f4cd009a3b63f2b704daef0`; corrected capture-epoch SHA-256: `ea6b64ffdbce9ace9070cb68cef5c7176f200dd08ee8bc0ce932bb4c74db7d32`. Strict gzip CRC/EOF, safe tar membership, exact filename and capture-epoch validation pass for 81 JPEGs / 84 tar members. No JPEG decoding or automatic smoke labeling was performed, and no general parser exception was introduced. Corrected ledger publication SHA-256 before resume: `987a400458df206c813e8af682675a4763f3056d862b713f08351ee67fce64b2`.

The same run `figlib-full-20261110` may now resume batch 0024 from retained partials and existing budget reservations. The 432 previously verified archives and first pilot remain preserved. Any additional mismatch requires its own evidence comparison and explicit per-object provenance; counts alone cannot authorize a correction.

### West-camera correction and individual mismatch recovery

A second stop in batch 0024 affected `20241113_Fire_dwpgm-w-mobo-c`. Its [official listing](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/20241113_Fire_dwpgm-w-mobo-c/index.html) was independently retrieved at 2026-11-10 23:41:24 UTC and is byte-identical to the frozen HTML (5,138 bytes, SHA-256 `36409023b5a1ffc3f27cd77d50b0d46e85cc1bbce00b4781b1ec8e5fc23d2a4a`). Forty malformed pre-reference hrefs caused the original 40-frame count; the 80 displayed filenames match the archive exactly. All JPEGs occupy the expected sequence directory, imply reference epoch `1731520053`, and span offsets −2,399 to +2,340 seconds. This archive contains 82 tar members and no embedded HTML listing. It passes strict gzip CRC/EOF, safe tar, filename-digest and epoch-digest checks. Its 70,358,718-byte source identity and original last-modified value/ETag are unchanged; SHA-256 is `369f3ae77bdf464ca996def386f9c9e3a6dd156384b51f15bc87782b0abb6ded`.

The west-camera `v1` evidence, 80-frame manifest, original snapshots and retained failure are preserved locally and in the Delta projects manifest directory. Only this archive record was corrected; the south-camera correction and every other record/batch/budget remain intact. Corrected durable ledger SHA before further recovery: `cc5e1cdefbb14f8c0526c7bffe62cc00c335e1229f1bb206f8103150858a44ab`.

Read-only screening found additional discrepancies between displayed JPEG names and the old parser's counts among the remaining inventory. They are candidates for investigation, not approved corrections. The launcher now handles a JPEG-count failure by investigating **one unsubmitted, run-owned staging archive at a time**. Recovery requires unchanged frozen/current HTML, unchanged publisher archive identity, a precisely explained malformed href, exact displayed-name/archive-path membership, consistent capture timestamps/offsets, and all existing strict archive checks. Changed publisher bodies, source identities, ambiguous references, extra/missing/duplicate/wrong-path members, corruption, failed authentication or conflicting evidence still stop the run. Counts alone never authorize recovery, and the general listing parser is unchanged.

Each successful recovery saves a distinct version of the original metadata and full corrected frame inventory, checksums the evidence on Delta before updating the one local record, and carries revision provenance into the eventual transfer manifest and durable catalog. No archive payload is fetched by the reconciliation step; existing checkpoints and byte budgets remain untouched. Interrupted evidence publication preserves prior files and cannot overwrite conflicts. The worker then returns to ordinary staging, Globus transfer, independent destination verification and fresh-proof cleanup. The live execution section lists every applied revision. Recovery source/tests remain uncommitted pending review.

Recovery validation: **230 tests passed locally and 230 on Delta**; whitespace checks pass. Source synchronization verified SHA-256 for the six changed/new source and test files and preserved prior remote source backups. No commits or pushes were made. The same persistent run and existing batch 0024 are resumed with all ledger state, budgets, verified archives and first-pilot retention preserved.

### Individual raw-preservation review: WitchCreek paired reference annotations

`20241216_PrescribedFireNearWitchCreek_bm-s-mobo-c` triggered the recovery guard because the original inventory already contains **two** reference epochs, `1734370140` and `1734370159` (19 seconds apart). The automatic single-reference recovery was refused as designed; it was not loosened. A separate, explicit investigation compared the frozen and freshly retrieved [official listing](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/20241216_PrescribedFireNearWitchCreek_bm-s-mobo-c/index.html), every archive filename/path and the byte-level identity of the pairs.

The publisher listing is unchanged (10,057 bytes; SHA-256 `ad0851c7a87bf46263a85b1e6eafd6ee8f1b7ddd76974e6020dbeac367b46380`). It displays exactly the archive's **158 distinct JPEG names**, versus 78 originally parsed; 80 pre-reference hyperlinks have the trailing `%2B` defect. There are **79 capture epochs**, each with **two byte-identical JPEG members**, one for each of the two reference annotations. Offsets span −2,399 to +2,301 seconds. The archive's embedded HTML has SHA-256 `a4a8edcc305a35169d57e646d972b257ec7f477729dba8cf26ef2ce6f7c49c34` and lists exactly the 79-name subset associated with reference `1734370140`; it is retained separately, not misreported as identical to the external HTML. Both MP4 annotation variants are retained.

Archive size (94,502,634 bytes), URL, ETag and Last-Modified match frozen source identity; SHA-256 `76fa7ffa0f9596047bd991d3b4b52ad275c2dc609bb617ff1713f32ee0773bf4`. All 162 tar members pass existing gzip CRC/EOF, safe tar and corrected exact filename/epoch-digest checks. The individual `v1` evidence preserves original metadata, both HTML versions and the embedded listing, all 158 frame records and per-member SHA-256 values locally and on Delta. Only this acquisition record was changed and a scientific quarantine `paired_reference_annotations_unresolved` added. Its original `preserved_exclude_non_target` scientific eligibility, both reference times, prior errors, all unrelated records/batches and budgets remain intact. No files were deduplicated, onset chosen, smoke label assigned or JPEG decoded.

This resolves raw membership/provenance, **not** the scientific annotation conflict. Keep both variants quarantined for later review and retain its non-target exclusion. Full acquisition continues with all 158 raw members; these must not be interpreted as 158 unique captures. The corrected durable ledger publication before resume is `559d29862b957d4112f3d01523cb9dbde763e3e2b9f67932bcd4aa9b87a1e0c8`. The strict automatic recovery guard and its 230 passing local/Delta tests are unchanged.

### Individual embedded-placeholder review: CrossingFire

`20250520_CrossingFire_hp-n-mobo-c` stopped automatic recovery because its archive-embedded HTML differs from the frozen/current external listing. The strict automatic guard was retained. Individual inspection found the embedded file is exactly a **63-byte empty template** (SHA-256 `6902ef5bef3e3cadf95b12f2a3d21f2ff4be9ebed7acb9fa23f0cb1038214ba2`), not a competing list of frames. The frozen and freshly retrieved [external publisher listing](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/20250520_CrossingFire_hp-n-mobo-c/index.html) are unchanged (SHA-256 `df78d64d56f2c892aca451ef01b827c5428aa8c28584bde196a437a411864545`) and display exactly **80 JPEG names**, all matching the archive's complete paths and filenames. Forty malformed negative-offset links explain the original parsed count of 40.

All frames imply the same original reference epoch `1747773275`, with offsets −2,341 to +2,399 seconds. The archive is 80,516,847 bytes with unchanged URL, ETag and Last-Modified; SHA-256 `025233cc0c5a086fe7408cf430ac6110b70e72efc39fba29bba76fc5ac7de767`. All 83 tar members pass strict gzip CRC/EOF, safe membership and corrected filename/epoch digest validation. The empty embedded template, original/fresh external HTML, original metadata and all 80 frame records/per-member hashes are preserved as an individual `v1` evidence version locally and on Delta. The template is documented as a provenance defect; it was not mistaken for a complete inventory or silently discarded. Existing provisional scientific eligibility and labeling assumptions remain unchanged. Only this acquisition record is corrected, with all unrelated records, batches, checkpoints, budgets and verified files preserved. No source-code changes or relaxed automatic checks were needed for this case; the 230-test validation remains applicable.

### Unresolved hold for review: BernardoFire literal percent-encoded aliases

Full acquisition is **incomplete and stopped for review at 457/525 verified archives**, **32,805,462,524 compressed bytes**, **36,124 JPEG members inventoried**; **68 archives remain unverified**. Batch 0025 is fully downloaded within its original budget (21 archives, 1,459,525,854 bytes), but has no submitted Globus task and is not verified. Its payloads and associated hard links remain on the Mac. No completed batch, source checkpoint or transfer budget was reset. The first pilot remains intact.

The [official external listing](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/20250801_BernardoFire_bl-n-mobo-c/index.html) for `20250801_BernardoFire_bl-n-mobo-c` is byte-identical to the frozen copy (SHA-256 `c42df5fbf05a5bb7a2ed5ff9cccb598f8f1219eeb9273b64942ffcf4ab766457`). Archive URL, ETag, Last-Modified and 76,174,646-byte size also match original source identity; archive SHA-256 `ed5981043fee41cd03b1fa6f51d0b2762886c3c9606524770332a505b2e8d5b0`. Both listing and archive have 122 JPEG entries, versus 40 originally parsed. **Matching counts do not establish matching contents.** Only 81 filenames agree exactly. Forty-one archive members contain literal `%%2B` where the external displayed text contains `%2B`, e.g. `1754081774_%%2B02400.jpg` versus `1754081774_%2B02400.jpg`. The raw malformed archive names fail both existing annotated-filename and timestamp-only rules; percent-decoding them into a sign would invent unsupported offset semantics.

Read-only inspection verified gzip CRC/EOF and safe tar structure for all 125 members (76,342,272 expanded bytes). There are 81 capture-epoch-prefix groups and 41 two-member groups; all 41 pairs are byte-identical by SHA-256. This is evidence of aliases, **not authorization to rename, discard or relabel them**. The embedded HTML also differs (SHA-256 `11b17a71fb0a36a5c0260c8f148c383ad5886344ca78be76de3fcbb5b10a045b`) and is preserved verbatim. No JPEG decoding, onset choice, guessed offsets or automatic labels were applied. Production filename/membership validation has not passed, so this archive remains quarantined and no acquisition-metadata correction was applied. Existing provisional scientific eligibility is preserved, not elevated.

Evidence: ignored `data/interim/figlib/acquisition_v1/source_revisions/20250801_BernardoFire_bl-n-mobo-c/unresolved-v1/`, including raw/fresh/embedded HTML, retrieval metadata, unchanged archive HEAD, complete literal member paths and per-member SHA-256 values, exact filename differences, original catalog/run snapshots, and `discrepancy.json`. Nine files were independently SHA-256 checked into the matching Delta projects manifest directory. The complete stopped catalog was compare-and-swap published with immutable snapshot SHA-256 `86fd5779c15a9977e3fd91d66223db07b43f202967269cb42658a593587d6fe5`; the persistent run is `HELD_FOR_REVIEW`. All 30 earlier individual source-inventory corrections and their original evidence remain preserved. No blanket parser/validation exception was introduced.

All Globus tasks for completed automated batches 0002–0024 succeeded; the original manual pilot and the adopted Task 3 object remain preserved. ResortFire and WitchCreek are verified raw archives with their scientific quarantines intact. No archive is currently confirmed unavailable; the one blocking record is the unresolved BernardoFire filename mismatch. Remaining records have not been silently counted complete or excluded.

Storage at the hold: **32,805,462,524 logical bytes** / **32,806,531,072 allocated bytes** across 457 verified Delta archive files; acquisition manifests, receipts, snapshots and source evidence use **184,680,448 allocated bytes**. Paths/sizes were checked against the exact published stopped-ledger hash, without corpus decoding or reprocessing. These totals exclude Python environments and unrelated data. Retained Mac batch 0025 occupies **1,567,621,120 allocated bytes** across 21 payload inodes and 41 names; hard links are counted once.

Review needed before resuming: approve a concrete preservation/validation policy for the 41 malformed literal archive names. A possible approach is an explicit per-object raw-member manifest that preserves literal names and hashes, quarantines unsupported annotation semantics and leaves the general parser unchanged; this is a proposal, not an implemented exception. Do not reinterpret these aliases, skip the archive, reset the run or start batch 0026 meanwhile. The worker is stopped and monitoring is paused pending review. Resume only with the existing run, state and budgets after this issue is resolved. Source code remains at the previously tested 230-test local/Delta recovery revision, with new changes uncommitted. No commits or pushes, GPU processing, negative-footage collection, model training, or remote deletion occurred.

### Authorized BernardoFire preservation-only policy

The user explicitly authorized an exact per-archive preservation exception, superseding the previous unresolved hold for `20250801_BernardoFire_bl-n-mobo-c`. The general FIgLib parser and all unrelated archive rules remain unchanged. The policy `figlib-bernardo-literal-aliases-v1` is bound in source to this exact sequence/object ID, original URL, 76,174,646-byte size, ETag, Last-Modified, archive SHA-256 and original publisher-listing SHA-256. Its canonical raw-member manifest SHA-256 is **`c57fdc89884f4f7e4215961051bcad7d3ad4cd0aae5889b3d39005d2014eccdb`**; altered manifests or source identities fail.

The manifest preserves **all 125 original tar entries**, including **122 JPEG members**, the MP4, embedded HTML and directory. It records every literal path, member type, size and content SHA-256, the 41 explicit listing/archive filename differences, and all 41 alias/counterpart pairs. Every malformed alias is individually checked for byte identity, size and shared timestamp prefix against its documented normally named counterpart. The archive contains **81 distinct JPEG content hashes**; the 41 aliases are additional raw members, not independently captured frames. No original file is renamed, removed, merged or reinterpreted. Unsupported alias offsets, reference annotations and smoke labels remain null/unresolved.

Validation retains the original bounded gzip CRC/EOF and safe-tar checks, independently verifies the exact compressed archive SHA-256, then requires complete literal membership and every member hash. Missing/unexpected members, changed bodies, nonidentical pairs, unsafe paths, another sequence, changed source identity, modified eligibility or removal of scientific quarantine all fail. The standard filename/epoch digests explicitly cover the 81 supported names; the pinned raw-member manifest binds all 125 tar entries and accounts for every unsupported alias. Transfer manifests carry the full policy, and receipt import and completion accounting require the exact preservation proof. A generic gzip/tar success cannot satisfy this policy or authorize cleanup.

Scientific quarantine is `bernardo_literal_alias_offsets_unresolved`; the original scientific eligibility decision remains byte-for-byte unchanged. This policy assigns **zero training examples or labels**. Raw JPEG member counts, unique content hashes within this archive, capture-epoch prefixes, independent captures and scientifically eligible examples are separate concepts. Full-corpus unique captures and training eligibility are not established by acquisition.

All frozen listings, the original inventory, original catalog/run snapshots, embedded HTML and prior `unresolved-v1` evidence are retained. The new `preservation-v1` evidence includes a fresh identical publisher listing/HEAD check, the original inventory, raw-member manifest, local real-archive verification and explicit activation record. Eleven evidence files were SHA-256 checked into the corresponding Delta projects manifest directory. Only this acquisition record changed; all other objects, the existing 457 destination-verifications, batch records, checkpoints, requests and budgets are unchanged. No archive bodies were downloaded for activation. The corrected durable ledger before resume is `ac5cfcdf128799c68b708ee3b0a7cc3a4ed9ce4b9c9af7a3dc840d4048b6d774`, with an immutable snapshot retained.

Validation: **251 tests passed locally and 251 on Delta**, including 21 preservation-policy regressions. The real retained archive also passes all preservation checks locally. Source synchronization verified the five changed/new source/test metadata files and preserved previous remote source backups. Globus collections are accessible, the existing SSH master is active, Mac free space exceeds 60 GB, and shared Delta byte/inode quotas have ample room. The same persistent run `figlib-full-20261110` resumes batch 0025 from its retained files and original budget. Independent Delta verification and guarded cleanup remain mandatory; source/annotation conflicts outside this explicit policy must still stop safely. No commits, pushes, GPU processing, negative footage or training are authorized here.


### Batch 0025 verified; new CoolFire hold

At 2026-11-11 01:16 UTC, raw acquisition is **incomplete: 478/525 archives verified, 34,264,988,378 compressed bytes, 37,854 JPEG members; 47 archives remain**. These are raw member counts, not unique captures or scientifically eligible training examples. The original empty placeholder is still the only excluded archive. All 30 earlier listing-inventory corrections and the explicit Bernardo preservation policy remain documented with their original evidence.

Batch 0025 completed with **21 archives / 1,459,525,854 compressed bytes**. Globus task `866cb943-dd6b-11f1-a31a-0effda64b40f` succeeded at 01:07:27 UTC with checksum verification enabled, no faults, and no destination deletion. All completed automated batch tasks 0002–0025 succeeded; the manual pilot and adopted Task 3 object remain preserved. Independent Delta SHA-256 and gzip/tar/membership verification passed. In particular, the actual Bernardo destination receipt proves complete preservation of all 125 tar entries / 122 JPEGs, all 41 pinned byte-identical alias pairs and 81 distinct JPEG content hashes. Unsupported annotations remain unresolved and its scientific quarantine remains required.

Fresh destination verification authorized batch 0025 cleanup, completed at 01:08:35 UTC. All 42 owned payload paths, including associated hard links, were removed; allocated payload storage fell from **1,567,621,120 bytes to zero**. Measured filesystem free space increased by **1,489,313,792 bytes**; concurrent filesystem activity means this need not equal released allocation. The first pilot was not cleaned. No retained archive was redownloaded to activate Bernardo's policy, and no budget or checkpoint was reset.

The worker then stopped safely in **batch 0026**, before submitting any Globus task, on `20250804_CoolFire_bi-w-mobo-c` (object `1405c8d748e2f78c9d145b34`). Its retained complete 66,936,728-byte archive has SHA-256 `a421544e81db678896092d748b8a3c26dfd0e859a58c18360753af69d44f1be3`. Original source URL, size, ETag and Last-Modified remain unchanged. The [current official listing](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/20250804_CoolFire_bi-w-mobo-c/index.html) is byte-identical to the frozen HTML (5,362 bytes; SHA-256 `1384ff4ed8cb5e85b41e19275dfdb482e4fd71165fef7dd5734192dce22dde18`). It displays 81 JPEG names while the frozen parsed inventory contains 41.

Count agreement does not resolve membership: only 41 names match exactly. Forty literal archive filenames contain `%%2B`, whereas the displayed names contain `%2B`; for example, `1754328792_%%2B02400.jpg` versus `1754328792_%2B02400.jpg`. Their hrefs introduce an additional malformed `.jpg%2B` suffix. Gzip CRC/EOF and safe tar checks pass for 83 entries / 67,683,328 expanded bytes, but production filename/membership validation fails. There is no embedded HTML. All **81 JPEG content hashes are distinct**, and there are 81 separate timestamp-prefix groups. The 40 malformed members have no documented byte-identical counterparts; Bernardo's alias policy is inapplicable. Distinct hashes do not establish independent captures or valid annotations. Unsupported offsets, reference annotations and smoke labels remain unresolved; no renaming, deduplication, offset interpretation or eligibility change was performed.

Eight immutable evidence files are retained under ignored `data/interim/figlib/acquisition_v1/source_revisions/20250804_CoolFire_bi-w-mobo-c/unresolved-v1/` and independently SHA-256 verified in the corresponding Delta projects directory. They preserve both listings/retrieval metadata, archive HEAD, original catalog/run snapshots, all literal member paths and per-member hashes, raw listing anchors and exact name differences. `discrepancy.json` records the unresolved quarantine; `frame_inventory_unresolved.json` leaves unsupported annotation fields null. The payload remains in Mac `_partials/1405c8d748e2f78c9d145b34.tgz.part`. No acquisition metadata was corrected, and the existing provisional scientific eligibility was preserved without elevation.

The stopped catalog was compare-and-swap published to `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/catalog.json`, SHA-256 **`82e547d23e8001a77e81c37f1b8858961515b25effbb870bfcc242fc76e90478`**, with its immutable matching snapshot. The same `figlib-full-20261110` run is **HELD_FOR_REVIEW**, the launchd worker is stopped, and monitoring is paused. Batch 0026 retains its original 19-record selection, budget and checkpoints; it is not fully staged or transferred. Existing verified archives, receipts and pilot remain untouched.

Current measured Delta storage, reconciled against that exact ledger, is **34,264,988,378 logical bytes / 34,266,095,616 allocated bytes** across 478 verified archives. Projects acquisition manifests, receipts, snapshots and source evidence consume **201,163,264 allocated bytes**. These totals exclude Python environments and unrelated data; no corpus decoding was performed. Evidence/publication and storage measurements are retained locally in `.cache/task4_source_revision/coolfire_hold_publication.json` and `coolfire_hold_storage.json`.

Validation remains **251 tests passed locally and 251 on Delta**, including 21 Bernardo preservation regressions; no source code changed during this hold investigation. ResortFire, WitchCreek and BernardoFire retain their distinct scientific quarantines after successful raw verification. CoolFire is an additional unresolved raw-acquisition hold, not an authorized preservation exception. No archive is confirmed unavailable; one unresolved archive blocks the remaining scope. Review a separate evidence-backed policy for CoolFire before any resume. Do not apply Bernardo's exception, silently skip CoolFire, weaken general validation or claim full acquisition complete. No commits/pushes, remote deletion, GPU processing, negative-footage acquisition, annotation or training occurred.


### Authorized source-anomaly exclusions and acquisition resume

The user changed the acquisition policy: ordinary evidence-backed metadata corrections remain preferred, but unresolved source metadata anomalies may now be explicitly excluded rather than requiring new preservation exceptions. Policy **`exclude-unresolved-source-metadata-v1`** is versioned in the live catalog, with original inventory hash, authorization, original catalog/run snapshots and policy evidence preserved locally under `policy_revisions/` and SHA-verified on Delta. Frozen inventory and scientific eligibility files are unchanged. Previously verified archives and their receipts are unchanged.

**CoolFire is explicitly excluded, not verified or scientifically eligible.** Sequence: `20250804_CoolFire_bi-w-mobo-c`; source: `https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/20250804_CoolFire_bi-w-mobo-c.tgz`; original size **66,936,728 bytes**; SHA-256 **`a421544e81db678896092d748b8a3c26dfd0e859a58c18360753af69d44f1be3`**. Forty literal `%%2B` archive filenames differ from `%2B` publisher display names; exact annotated membership could not be reconciled, and there are no byte-identical counterparts supporting Bernardo's alias explanation. No annotation was reinterpreted. Original recommendation `preserved_provisional_include` (candidate review pool, not benchmark usable or incident verified) remains in the immutable original eligibility evidence; the acquisition exclusion explicitly overrides participation in this acquisition and does not establish any scientific usability.

Exclusion evidence `source_exclusions/20250804_CoolFire_bi-w-mobo-c/v1/` preserves the original record and batch, unchanged publisher listing, source identity/HEAD, complete literal tar membership and every file SHA-256, exclusion reason and original eligibility. It links to the earlier `source_revisions/.../unresolved-v1/` evidence. Five exclusion evidence files and three policy files were independently SHA-verified on Delta before state publication. All prior discrepancy records remain intact. CoolFire's local payload remains retained; no excluded payload cleanup or remote deletion was performed.

The scope revision records the previous batch membership/expected bytes and the removed object. Original nonempty scope **525 = 478 verified + 1 explicit exclusion + 46 pending** at activation; the verified empty placeholder is separately retained as excluded. Active scope is **524 archives**, of which 478 are verified (**34,264,988,378 compressed bytes / 37,854 raw JPEG members**). Scientific-quarantine records ResortFire, WitchCreek and BernardoFire remain separately preserved and raw-verified. Raw members are not unique captures or eligible training examples.

The durable post-exclusion ledger SHA-256 is **`75dfeb6f7d176fca2bb4aab446de73660279c43c98e9d19c7ebeb38ad54511d1`**, with an immutable snapshot retained; this hash will change as acquisition progresses. Batch 0026 retains its original ID, owner, creation time, **66,936,728 committed/observed bytes** and **2,000,000,000-byte persistent budget**. Its active membership is now 18 archives / **1,427,491,835 expected bytes**; the original 19-record selection and 1,494,428,563-byte total are retained in the scope revision and original batch evidence. No state or budget was reset and no completed payload was redownloaded for exclusion.

Automatic exclusion requires a reproducible metadata-only validation failure, a complete hash-matching owned checkpoint, unchanged frozen/current listing and original publisher archive identity, valid gzip CRC/EOF, safe tar members and complete diagnostic hashes. The ordinary correction procedure runs first. Exclusions require immutable SHA-verified Delta evidence and compare-and-swap ledger publication. Unexpected publisher/remote changes, corruption, unsafe members, excessive expansion, authentication/network/quota/storage problems, conflicts and failed evidence publication stop acquisition. No new per-archive preservation policy or general parser relaxation was introduced. Excluded payloads are retained locally for review; valid transferred payloads still require fresh independent Delta proof before guarded staging cleanup.

**277 tests pass locally and 277 on Delta.** Regression coverage includes exclusions without false verification, changed identities, corruption/unsafe paths, authentication/network/evidence failures, altered exclusion proofs, preserved eligibility/budgets/other records, reuse of staged files, inventory exhaustion with exclusions and no new transfer, lost publication responses, and restart after a journaled metadata failure. Source/test synchronization is checksum-verified with remote backups. Full test XML/logs and activation/preflight evidence are in ignored `.cache/task4_exclusion_policy/`. Globus collection access, the existing SSH master and Mac/Delta storage headroom passed preflight. Resume uses the same persistent launchd worker and `figlib-full-20261110` run. Completion requires every original record accounted for, all active archives independently verified, worker COMPLETE, and the durable Delta ledger/storage reconciliation agreeing. No commits/pushes, GPU processing, negative-footage acquisition, annotation or training are authorized.


### Final acquisition reconciliation — complete

The authorized run `figlib-full-20261110` finished successfully at **2026-11-10 19:04:47 America/Denver** (2026-11-11 02:04:47 UTC). The worker reports **COMPLETE**, exited with code 0, and the final durable Delta ledger was independently rechecked against the local catalog and worker storage summary. All **526 original sequence/source records** are accounted for: **524 verified archives**, **1 explicitly excluded source anomaly (CoolFire)** and **1 confirmed empty placeholder (`20250123_GilmanFire_tdllns-mobo-c`)**. Thus the original 525 nonempty scope is 524 verified + 1 explicitly excluded, with **zero pending or unresolved acquisition failures**. The excluded CoolFire annotation defect remains unresolved scientific evidence; it was not counted verified or eligible.

Verified compressed archives total **37,674,897,661 bytes** and contain **41,670 raw JPEG members**. All active archives passed independent Delta SHA-256 and gzip CRC/EOF, safe tar and applicable exact membership/epoch validation; Bernardo passed its exact preservation-only member/hash/alias policy. Bulk JPEG decoding was intentionally deferred. JPEG member totals include retained raw variants and aliases; neither full-corpus unique captures nor scientifically eligible training-example counts are established.

Final batch **0028** contains **7 archives / 489,484,178 compressed bytes**. Globus task `d73bac32-dd73-11f1-9e87-02ffc7f41b19` succeeded; independent verification and guarded local staging/hard-link cleanup completed. All **27 automated Globus tasks (batches 0002–0028) succeeded**, with no outstanding failed task or transfer. The historical manual pilot and adopted Task 3 archive remain preserved. All automated batch cleanups completed after fresh destination proof. The original pilot and the excluded CoolFire payload remain retained locally; no remote payload was deleted.

The sole source-anomaly exclusion is `20250804_CoolFire_bi-w-mobo-c`: 66,936,728 bytes, SHA-256 `a421544e81db678896092d748b8a3c26dfd0e859a58c18360753af69d44f1be3`, 40 literal `%%2B` filenames inconsistent with displayed `%2B` names and no byte-identical counterpart explanation. Its exact source URL, original eligibility, full member hashes, unchanged publisher/source evidence, explicit exclusion reason and original records remain in the exclusion evidence documented above. No additional sequences were excluded. Frozen inventory and original eligibility remain unchanged.

There are **31 preserved source-metadata revision records: 30 individual listing corrections and 1 explicit Bernardo preservation policy**. Scientific quarantine is separate from acquisition status: **ResortFire** retains unresolved incident/alias attribution without proof of whole-archive duplication; **WitchCreek** retains paired reference annotations and all raw variants; **BernardoFire** retains literal aliases with unresolved offset semantics. All three raw archives are verified and retained, without deduplication, onset selection or automatic labels. CrossingFire's empty embedded HTML and other publisher provenance defects remain documented.

Actual Delta archive storage is **37,674,897,661 logical bytes / 37,676,118,016 allocated bytes** across 524 regular archive files. Acquisition manifests, receipts, immutable snapshots, source corrections and exclusion/policy evidence use **226,848,768 allocated bytes**. These measurements exclude Python environments and unrelated data. Final durable ledger `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/acquisition_v1/catalog.json` and its immutable matching snapshot have SHA-256 **`99625f5cac17372864308f469a2289bd7e39c6e199ffce61bbda82849712dbcc`**. The fresh final readback agrees on scope, archive bytes and JPEG-member totals; proof is in ignored `.cache/task4_exclusion_policy/final_remote_reconciliation.json`.

Validation: **277 tests passed locally and 277 on Delta**; final whitespace validation passed. Acquisition downloads, generated manifests, caches and environments remain ignored. The acquisition monitor is retired after completion; no duplicate worker was started. All source/report changes remain uncommitted and unpushed.

Before preprocessing, review the source corrections, exclusions and three scientific quarantines; define annotation/incident eligibility and any handling of duplicate raw variants, then run corpus decoding and data-quality checks in a separately approved processing workflow. Preserve Delta data and plan a durable export of required archives, manifests and results outside Delta, with verification before any separately authorized teardown. No GPU processing, negative-footage collection, annotation, alignment or model training was started.


### Task 5 handoff: independent recheck and permanent shutdown

Before Task 5, an independent read-only recheck confirmed the final local/Delta ledger SHA-256 `99625f5cac17372864308f469a2289bd7e39c6e199ffce61bbda82849712dbcc`, all 524 regular archive paths and sizes, every record's checksum/identity against its verification proof, and the SHA-256 and request bindings of all 27 automated cleanup receipts. Fresh payload SHA-256 checks passed for three representative retained archives (2016 IQeye, Bernardo preservation case and a 2020 drill sequence). This was a bounded spot rehash, not a repeated 37.67 GB corpus payload scan or JPEG decode. Storage still reconciles to 37,674,897,661 logical / 37,676,118,016 allocated archive bytes and 226,848,768 allocated manifest bytes. All exclusions and three scientific quarantines remain unchanged. A first 55-second read-only check timed out; the existing SSH master and hostname check passed, and a bounded 180-second recheck completed successfully. No acquisition worker was restarted.

The completed `edu.firesight.figlib-acquisition` LaunchAgent is now persistently disabled and unloaded. Its plist and execution logs remain preserved. The recurring `monitor-firesight-full-acquisition` heartbeat was deleted, with its prior configuration saved under ignored `.cache/task5/`. No matching acquisition process or loaded service remains; no user crontab exists and no other FireSight acquisition automation was found. Unrelated schedules and Globus were unchanged. Shutdown and recheck evidence are `.cache/task5/task4_monitor_shutdown.json`, `task4_independent_recheck.json` and `task4_remote_recheck.log`. The reviewed Task 4 suite passed again: **277 tests**. Task 4 source, tests and this report are ready for the user-authorized commit/push; data, credentials, generated state and logs remain excluded.
