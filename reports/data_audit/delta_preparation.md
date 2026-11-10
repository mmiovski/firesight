# Delta preparation — Task 3

2026-11-10, America/Denver. **Task 3 complete: environment and one-archive acquisition validated. Full acquisition remains subject to review.**

## Connection, repository and environment

Reused the existing authenticated SSH ControlMaster at `.cache/d` throughout; remote commands returned `dt-login02.delta.ncsa.illinois.edu`. No new authentication, credentials, ControlMaster or Slurm jobs were created. The earlier login-node boot message followed successful password/Duo authentication; the causes of earlier disconnects remain unconfirmed.

The remote checkout is `/u/mmiovski/firesight`, branch `main`, HEAD `a0abccff0c48423708aaa3d7e7f8287462ed53ad`, matching local `main` and `origin/main`. Previously transferred a verified complete-history Git bundle because direct HTTPS access to the private GitHub repository required authentication. Its origin remains `https://github.com/mmiovski/firesight.git`; future direct fetch/pull needs authentication. Task 3 changes are uncommitted on both machines, with six implementation/documentation SHA-256 values matched. No commit or push occurred.

Inspection found no active old installer and no usable previous environment. Preserved both interrupted home prefixes under `/u/mmiovski/firesight/.cache/interrupted-*` and the incomplete HDD prefix `environments/python311`. A fresh sibling installation from the same 26 cached Conda packages succeeded:

- Physical environment: `/work/hdd/bidb/mmiovski/firesight/environments/python311-task3`.
- Entry point: `/u/mmiovski/firesight/.venv`, a symlink to that prefix; use `.venv/bin/python` directly.
- Python **3.11.18**; FireSight **0.1.0** installed editable. Imports and `pip check` pass.
- Installed project dependencies: pandas **3.1.1**, PyArrow **26.0.1**, requests **2.34.2**, Pillow **13.0.0**, PyYAML **6.0.3**, pytest **9.2.0**; NumPy **2.4.6** is transitive. Complete distribution versions are in the validation JSON.

No ML framework was installed. The Mac Python 3.11.18 environment and `configs/data.yaml` were preserved. Setup used a FireSight-local Conda configuration, disabled environment registration, and HDD package/temp caches. During the previous attempt, the vendor Miniforge module changed the user's `.condarc` solver setting; its prior contents were unavailable. That side effect remains documented, with no speculative restoration or repeat module load.

## Paths and capacity

`configs/delta.yaml` resolves the following paths; all shared roots previously passed actual write/read tests. The environment, datasets and manifests remain outside home except for the environment symlink.

| Location | Use |
| --- | --- |
| `/u/mmiovski/firesight` | Code, ignored setup logs and logical environment entry point |
| `/work/hdd/bidb/mmiovski/firesight` | Environment/cache, `raw/` and future `processed/` |
| `/work/nvme/bidb/mmiovski/firesight` | Future disposable processing working sets |
| `/projects/bidb/mmiovski/firesight` | Important manifests, test evidence and results |

Final `quota` readings below are allocation-wide shared usage, except home; units are reproduced as reported. These are not personal-directory sizes.

| Scope | Used | Soft / hard limit | Files / soft file limit |
| --- | --- | --- | --- |
| Home | 10,575M | 102,400M / 103G | 7,266 / 750k |
| Projects | 33.36G | 500G / 550G | 182,763 / 750,000 |
| HDD | 28.58G | 1,000G / 1.074T | 23,381 / 2,550,000 |
| NVMe | 45.11G | 500G / 550G | 23,381 / 2,550,000 |

NVMe quota information is now available, resolving that earlier uncertainty. A whole-tree `du` query exceeded its 30-second limit; it was stopped without changing files. Sample file allocation was measured directly below. Shared-filesystem waits made installation and first imports slow; their infrastructure cause remains unconfirmed.

`accounts` still reports **1,087 hours** for **`bidb-delta-gpu`**. Existing Git/curl/rsync and GPU partition/module availability were inspected previously; no CUDA/PyTorch stack or GPU execution has been validated. The previous CPU-only scheduler check was rejected and submitted no job. No additional allocation is requested: future associated CPU preprocessing should use resources within an appropriately allocated GPU workflow, rather than a CPU-only job used to bypass restrictions.

## Metadata transfer and preservation

Reverified all **nine metadata files / 4,606,542 source bytes** against the original transfer receipt. They remain under `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/`, preserving their relative organization:

- Archive inventory and provisional event grouping under `feasibility/`.
- `resolution/event_eligibility.json`.
- Five incident-resolution manifests: sequence eligibility, candidate associations, split guards, image findings and resolution summary.
- Pinned HTML listing for the selected sequence.

No local raw-image tree was transferred. The original code/metadata transport bundles and all interrupted prefixes remain preserved for review. All **1,509 pre-existing local data files** included in the resume snapshot retain their original hashes.

## Direct archive acquisition

Selected the 2024 color sequence **`20240924_OtayLakesFire_om-w-mobo-c`**: [official archive](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/20240924_OtayLakesFire_om-w-mobo-c.tgz). The probe used the pinned inventory/listing, serial HTTPS requests, identity checks and a persistent **200,000,000-byte archive-response budget**. Environment packages and the earlier metadata transfer are separate from that budget.

| Measurement | Actual result |
| --- | --- |
| Archive body transferred, cumulative | **28,789,927 bytes**; no repeated archive bytes |
| Seed request | HTTP 206; bytes 0–1,048,575; 0.490 s |
| Resume request | HTTP 206; bytes 1,048,576–28,789,926; 1.125 s |
| Aggregate transfer time / throughput | **1.614 s / 17.83 MB/s** (decimal MB; request setup/body time) |
| Resume-run throughput / total elapsed | 24.67 MB/s / 3.546 s, including its HEAD, pause and validation |
| Reuse run | **0 HTTP requests / 0 downloaded bytes**; existing archive size/SHA verified |
| Expanded tar stream | 29,186,048 bytes; 82 members, 80 JPEGs |
| Selected JPEGs | 3 files, 525,116 bytes; all **3072×2048 RGB**, decoded twice |
| Retained probe files | 6 files: archive, 3 JPEGs, ledger and receipt |
| Probe file sizes / allocated file blocks | **29,321,336 / 29,339,648 bytes**; directory metadata excluded |

Archive location:

`/work/hdd/bidb/mmiovski/firesight/raw/figlib_archive_probe/20240924_OtayLakesFire_om-w-mobo-c.tgz`

SHA-256:

`88cf015f1a9846297fe7a726cfab68c11e499911a879b3a518dd571ba095d3f4`

The unchanged ETag `"43a2ef74969189009e4cce21d87bf218-4"` was checked with exact Content-Range/length and If-Range on both GETs. It is an object validator, not a publisher MD5. SHA-256 was computed locally and detects subsequent changes; no publisher checksum was available for independent authenticity verification.

Gzip EOF/CRC checks passed; tar paths/types/expansion limits passed, and all 80 JPEG basenames matched the pinned listing. Only three JPEGs were extracted and decoded, at actual publisher offsets **−119, 0 and +300 seconds** (nearest available to configured −120, 0, +300). Their byte and decoded-pixel hashes reproduced. EXIF has no timezone: wall times differ from filename-derived UTC by +1, +1 and 0 seconds if interpreted as UTC. Preserve those values separately. Offsets do not certify smoke presence; no automatic post-reference positive labels were assigned.

The checkpoint was explicitly marked incomplete; no final archive existed until validation succeeded. Promotion refuses an existing destination, and reuse requires its verified receipt/hash. The real seed/resume/reuse checks passed without overwriting prior data. This demonstrates controlled resumability, not recovery from every possible transport or process failure. No archive or JPEG was copied to the Mac; seven small JSON records totaling **29,341 bytes**, plus logs/test XML, were retrieved.

## Validation evidence

**Local: 134 passed (0.77 s). Delta: 134 passed (3.34 s), zero errors, failures or skips.** Tests cover range identity, two-run resume, existing-file protection, uncheckpointed partials, unsafe tar entries, corruption/expansion bounds and limited JPEG extraction. Remote imports, dependency consistency, configured paths, metadata hashes and repeated image validation passed. Git ignore checks cover `.venv` as a directory or symlink, caches and generated data; `git diff --check` passes.

Canonical records are under `/projects/bidb/mmiovski/firesight/manifests/interim/figlib/delta_preparation/`; local JSON mirrors are under ignored `data/interim/figlib/delta_preparation/remote_20261110/`. Key records are `remote_validation_20261110.json`, `metadata_reverification_20261110.json`, and the seed/download/existing probe JSONs. Remote setup/test logs and XML are in `/projects/bidb/mmiovski/firesight/bootstrap/`; local copies are in ignored `.cache/delta/remote_20261110/`.

## Full-acquisition review and next step

The frozen inventory totals **37,741,834,539 compressed bytes** across 526 candidates, including an empty placeholder and an alias hold. Review scope using the preserved eligibility/quarantine/leakage manifests; directories are not independent-fire identities.

Prefer direct source-to-HDD acquisition without a Mac relay. [NCSA recommends Globus for bulk transfers](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/data_mgmt.html), but no HPWREN Globus source collection has been verified. **Confirm an NCSA-approved HTTPS ingestion route/host before the full run.** This small login-node probe establishes HTTPS reachability there, not permission for prolonged bulk ingestion or compute-node egress. Do not reserve a GPU merely to download data or bypass the CPU-job restriction.

Before full acquisition, review collection retry/backoff and rate limits, persistent budgets, source revisions, interrupted checkpoints and per-archive failure records. Retain immutable originals, verify size/hash/gzip/tar before promotion, and extract one sequence at a time. Avoid uncontrolled small-file concurrency and repeated scans. Prior planning estimates allow roughly **100 GB** for raw archives/extraction/staging, nearer **250 GB** including initial caches; these are estimates, not a full extraction measurement. Use NVMe/node-local storage for disposable working sets, retain important outputs in projects, and establish durable retention because [Delta storage is not archival backup](https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/data_mgmt.html).

GPU-associated preprocessing, DINOv2, LoRA and training remain later work on `bidb-delta-gpu`, with appropriate Slurm resources and a separately validated GPU environment. No processing/training jobs, weather acquisition, alignment, full FIgLib run or negative-footage collection occurred. Review the transfer route and acquisition scope next; GitHub authentication is separately needed for future direct synchronization. Preserved partial environments can be reviewed for later cleanup.

## Data-use requirements

[HPWREN's conditions](https://www.hpwren.ucsd.edu/cc.html), checked 2026-11-10, apply: archived imagery is CC BY-NC 4.0 for noncommercial research; real-time automation and commercial use have separate conditions. Credit: “Data courtesy of HPWREN, University of California San Diego (https://www.hpwren.ucsd.edu/).” Also cite Dewangan et al. (2022), *Remote Sensing* 14(4), 1007, and include HPWREN's prescribed decision-support disclaimer when publishing results. This test used archived 2024 data only.
