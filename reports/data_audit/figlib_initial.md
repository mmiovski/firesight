# FIgLib initial data audit

Audit date: November 3, 2026 (America/Denver). Main-index snapshot saved at `2026-11-04T02:13:48.247490+00:00`. This is a discovery and small-sample audit, not certification of the full archive.

## 1. Archive census and formats

Programmatic parsing of the [official sequence index](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/index.html) found **525 unique sequence directories**, distributed by directory year:

| Year | Sequences |
| --- | ---: |
| 2016 | 14 |
| 2017 | 41 |
| 2018 | 66 |
| 2019 | 91 |
| 2020 | 92 |
| 2021 | 13 |
| 2022 | 23 |
| 2023 | 36 |
| 2024 | 69 |
| 2025 | 50 |
| 2026 | 30 |

The [compressed index](https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/Tar/index.html) lists **526 `.tgz` files**: all 525 main-index IDs plus `20241108_ResortFire_rm-s-mobo-c.tgz`, which lacks a main-index entry. Its contents and usability remain unverified; 526 is not an independent-fire count. No ZIP links were observed there.

Each of the 10 inspected sequence pages links JPEGs and one MP4. No videos or archives were downloaded. The [dataset description](https://www.hpwren.ucsd.edu/FIgLib/) also distinguishes longer sequences and motion-vector experiments outside this main index; their filenames need separate parsers. HPWREN reports the complete archive exceeds 100 GB; full size was not measured here.

## 2. Sample and rationale

Ten sequences cover seven years (2016, 2017, 2020, 2022, 2023, 2025, 2026), different camera sites, an older IQeye imager, and newer name formats. Whittier supplies paired imagers; Border11Fire supplies paired imagers plus a different camera view of the same named fire. This is purposeful coverage, not a statistically representative estimate of archive quality.

| Sequence ID | Listed JPEGs inspected | Downloaded |
| --- | ---: | ---: |
| `20160619_FIRE_lp-e-iqeye` | 41 | 8 |
| `20170708_Whittier_syp-n-mobo-c` | 81 | 9 |
| `20170708_Whittier_syp-n-mobo-m` | 80 | 8 |
| `20200727_Border11Fire_lp-s-mobo-c` | 75 | 9 |
| `20200727_Border11Fire_lp-s-mobo-m` | 75 | 9 |
| `20200727_Border11Fire_om-e-mobo-c` | 75 | 9 |
| `20220210-EmeraldFire-stgo-w-mobo-c` | 81 | 9 |
| `20230809.111733-BunnieFire-cp-w-mobo-c` | 81 | 9 |
| `20250107_PalisadesFire_69bravo-e-mobo-c` | 80 | 9 |
| `20261016_NorteFire_sjh-w-mobo-c` | 81 | 9 |

Requested offsets were −1200, −300, −60, 0, +60, +120, +300, +600, +1200 seconds. The sampler chooses the nearest frame on the requested side, records the actual offset, and deduplicates repeated choices. It does not substitute a nonzero frame for a missing zero. Coarser sampling and the missing Whittier monochrome zero explain the reduction from 90 to **88 images**.

## 3. Acquisition and storage

Downloaded JPEGs: **88**, **46,652,974 bytes** (46.65 MB; 44.49 MiB). Images plus cached indexes and generated metadata occupy approximately **47.95 MB**, below 500 MB and 200 JPEGs. Frames comprise 30 before-reference, 9 exact-reference, and 49 after-reference observations. Name tokens indicate 63 color, 17 monochrome, and 8 unspecified-type images.

The acquisition run made 98 serial HTTP requests after five initial HTML discovery requests, with **zero request/retry errors and zero failed downloads**. Images live under `data/raw/figlib/`; all metadata and snapshots live under `data/interim/figlib/`. No dependencies were added.

## 4. Metadata and label interpretation

[HPWREN documents](https://www.hpwren.ucsd.edu/FIgLib/) date/fire/camera directory tokens, `c`/`m` imagers, and filenames combining an origin timestamp with signed seconds from visible-plume appearance. Observed directories vary between underscores, hyphens, and date-plus-clock tokens. Camera suffixes are parsed from the right. IQeye and unsuffixed names do not establish an image type. One archive name, `20250123_GilmanFire_tdllns-mobo-c`, remains unresolved rather than being silently repaired.

`sample_manifest.json` contains one record per downloaded image:

| Fields | Meaning / evidence |
| --- | --- |
| `image_id`, `sequence_id`, `filename`, `source_url`, `sequence_url`, `local_path` | Original identity, provenance, portable path relative to configured data root |
| `date_token`, `directory_clock_token`, `fire_name_token`, `camera_*`, `image_type_from_name` | Parsed name tokens; not validated incident or camera-registry records |
| `capture_epoch_s`, `capture_timestamp_utc` | Filename numeric timestamp interpreted as Unix epoch / UTC; not independently verified capture-clock accuracy |
| `offset_from_visible_plume_s`, `reference_epoch_s`, `reference_timestamp_utc` | Source offset; derived reference = epoch − offset |
| `requested_offsets_s`, `relative_phase` | Sampling requests and timing category, not smoke presence |
| `provisional_event_id`, grouping basis, verified flag | Date/name candidate only, or unresolved sequence; always unverified |
| `validation` | Full decoding, dimensions/mode, byte count, file and RGB-pixel SHA-256, raw EXIF dates/offset |
| `manual_review`, `sequence_quality_notes` | Seven visual checks and the source-timestamp concern below |
| `smoke_label`, `smoke_label_status` | Always null / not manually verified |

**No post-reference frame is automatically smoke-positive; pre-reference frames are not certified negatives.** The reference concerns plume visibility in a particular view, not independently verified physical ignition. Limited box annotations are mentioned by HPWREN, but were not acquired or evaluated here.

## 5. Data-quality findings and validation

- **Integrity:** 88/88 JPEGs fully decode; zero corrupted files and zero exact byte or decoded-RGB duplicate groups in this sample. Near-duplicates and duplicates outside the sample were not assessed.
- **Dimensions:** 8 images are 1600×1200; 80 are 3072×2048. All decode as RGB. Monochrome-imager images can contain colored overlays, so RGB mode or channel equality cannot determine sensor type.
- **Temporal listings:** all 10 are filename-time ordered, with one internally consistent derived reference per sequence and no duplicate capture epochs. Nine have a zero frame; Whittier monochrome does not. These checks do not establish that the pictured scene is correctly timed.
- **Intervals:** the 2016 listing is uniformly 120 seconds; the other listings have a 60-second median, with observed jitter of 57–64 seconds. No internal gaps exceed 1.5× each sequence's median. Border11Fire listings end at +2040 seconds; some others stop near +2340 rather than +2400. End-window shortfalls are recorded, not assumed to be missing downloadable files. Sparse selected-frame intervals are intentional.
- **EXIF:** 40/88 images contain nested `DateTimeOriginal`; none supplies `OffsetTimeOriginal`. Comparing those naive clocks to filename UTC clock values yields differences of 0–12 seconds *if EXIF is interpreted as UTC*. This is a comparison assumption, not evidence of its timezone. Preserve both clocks.
- **Visual timestamp concern:** in `20160619_FIRE_lp-e-iqeye`, the −120-second image shows `20160619.110213`, but the following zero-offset image (`1466359453_+00000.jpg`) shows `20160619.104143`. The −1200 and +1200 images show `10:44:13` and `11:24:13`. Thus the reference overlay moves backward despite advancing filename times. No timezone is displayed on these four overlays. Flag this sequence for source/clock review before temporal alignment or training; do not silently correct or relabel it. Seven visual transcriptions are retained in `manual_review.json`; they are not smoke annotations. The checked Norte overlay explicitly says PDT; this does not establish a timezone for every camera/year.

Validation: **27 tests passed**, including the existing smoke test and fixtures for naming, encoded offsets, grouping, gaps, corrupt images, nested EXIF, rate limiting, retries, incomplete transfers, offline hash checks, and byte limits. Final offline replay re-decodes and hash-checks all 88 files and reproduces inventory, selected-sequence metadata, and manifest byte-for-byte without HTTP. Check hashes in `validation_summary.json`. An initial test temporary-directory setup error was corrected; no execution failures remain. Publisher checksums were not supplied by the inspected listings; local hashes provide reproducibility, not independent authenticity.

## 6. Preliminary independent-fire grouping

The archive contains **59 repeated date/name candidate groups** under the conservative parser, excluding generic `FIRE`. These are not confirmed incidents: prescribed burns, structure fires, drills, repeated views, naming aliases, and cross-date continuations require review. Generic `FIRE` sequences remain separate unresolved records, not assumed independent fires.

The sample has seven provisional grouping keys. Whittier's two imagers share a reference; Border11Fire's LP color/monochrome and OM color references differ by 0, 1, and 32 seconds respectively. A single global zero would discard view-specific visibility timing. Resolve incident identities before splitting training/evaluation data, keeping related cameras, imagers, overlapping sequences, and cross-date continuations together to reduce leakage.

## 7. Obstacles to weather and geospatial alignment

The inspected listings provide no authoritative incident IDs, fire coordinates, camera calibration, station matching, or camera-location history. A camera site is not the fire location. Directory dates/clocks lack a reliable timezone contract; Border11Fire's directory date is July 27 while its reference epoch maps to July 28 UTC. EXIF lacks offsets, camera clocks can disagree, and the 2016 overlay anomaly remains unresolved. Camera direction tokens do not establish precise viewing geometry or fire distance. Validate these inputs and distinguish ignition from first visibility before choosing weather locations or matching times. No weather or geospatial processing was performed.

## 8. Next steps for full acquisition on Delta

1. Review the 2016 reference-frame anomaly, smoke-label policy, incident grouping, non-wildland examples, and the archive-only ResortFire entry.
2. Freeze a dated official inventory and usage terms. Obtain storage/inode estimates and decide whether canonical JPEGs or per-sequence `.tgz` transfers best fit Delta; avoid duplicate MP4 storage. Full usable-image counts and integrity require full inspection, not extrapolation from this sample.
3. Reuse the portable client/configuration for staged, resumable acquisition with conservative request rates, retry/backoff, byte budgets, immutable provenance, hashes, and validation logs. Confirm full-transfer practices with HPWREN before increasing concurrency.
4. Obtain authoritative event/camera metadata and manually reviewed labels before alignment or split construction. Plan Delta execution only in a later reviewed task; no cluster access or Slurm scripts were created here.

### Attribution and usage terms

Imagery supplied by **HPWREN, University of California San Diego** ([HPWREN](https://www.hpwren.ucsd.edu/)); copyright belongs to the Regents of the University of California. Cite [Dewangan et al. (2022), *Remote Sensing* 14(4), 1007](https://doi.org/10.3390/rs14041007). JPEG bytes are unchanged; FireSight created selection metadata and review notes.

Current [HPWREN conditions](https://www.hpwren.ucsd.edu/cc.html) apply CC BY-NC 4.0 to archived data older than 24 hours, including noncommercial research/model training. The [license](https://creativecommons.org/licenses/by-nc/4.0/) requires credit, a license link, and disclosure of modifications, without suggesting endorsement or imposing incompatible restrictions. Use HPWREN's prescribed credit wording when publishing.

Commercial use follows a separate registration/permission route: contact HPWREN before use, attribute, share a short account within 12 months or launch (whichever is sooner), do not redistribute datasets, and revisit licensing above $100,000 annual applicable revenue or upon acquisition. Automated real-time retrieval has separate requirements even for noncommercial users; this utility refuses imagery newer than 24 hours. No registration or external messages were sent. Confirm the intended use and current terms before commercialization.

HPWREN requires publications to include: **“HPWREN data are not intended to be used as a decision-making tool, or as a replacement for such tools.”** Data are supplied without warranty. The usage-conditions HTML snapshot is retained with the audit metadata.

### Reproduction and review artifacts

```sh
source .venv/bin/activate
python scripts/figlib_sample.py --offline
mkdir -p .cache
python -m pytest --basetemp=.cache/pytest
```

Offline replay requires the ignored local sample/snapshots. `--refresh` explicitly updates HTML; ordinary runs use the pinned cache. `archive_inventory.json` records every main-index sequence and compressed URL; `selected_sequences.json` records full listings for the 10 sequences (750 linked JPEGs inspected); `sample_manifest.json` records downloaded images; `initial_acquisition_summary.json` preserves actual acquisition results; `run_summary.json` records the latest run. Dataset/manifests remain ignored; this Markdown report is reviewable in Git. No commits or pushes were made.
