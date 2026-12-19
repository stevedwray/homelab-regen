# Corpus 2 record (2026-12-19)

The documentation library changed on 2026-12-19 when the ladder additions were loaded. From this load on, every ladder run, and any later Authentik run, is **corpus 2**
and says so in its result. Authentik runs made before the load stay **corpus 1**. This follows the recommendation in `documentation-load-procedure-2026-12-18.md`.

All values below were measured on 2026-12-19, local time (NZDT). Raw evidence is outside git, in `~/homelab-model-tests/ladder/corpus-before-2026-12-19/` unless another place is named.

## What was loaded

| Item | Value |
|---|---|
| Source | `~/homelab-model-tests/ladder/docs-additions/rag-additions/` (38 pages; sources in its `SOURCES.md`) |
| Where | the vendor corpus of the documentation service on LXC 50011, hosted on pve-tiny |
| Written | 10:50, files then manifest. Files extracted with `--keep-old-files`; none of the 38 paths existed first; all 38 match the local copies by SHA-256 |
| Embedded | 11:10 to 11:12 (`ingest_vendor --component`, each after its own dry run); each run finished with no failures and no removals |
| Not changed | the service's code and configuration, its containers (no restart), `.archive-sha256`, every earlier manifest entry |

## Counts

| | Before | After |
|---|---|---|
| Manifest entries | 13,538 | **13,576** (+38) |
| Components | 41 | **42** (`apt-cacher-ng` is new) |
| Vendor chunks | 129,445 | **130,353** (+908) |
| Manifest SHA-256 | `fc6ee7e6719080827fb189db31da0d3851c47a6b1af8b984d1aea93ec3260d03` | `958744a8c6051b576ab12329b3d0fa5ba302317db8840e9a97887c259e01ee80` |

| Component | Files added | Chunks before | Chunks after |
|---|---|---|---|
| apt-cacher-ng | 8 | 0 | 152 |
| ansible-core | 22 | 819 | 1,271 |
| ansible-community-docker | 5 | 408 | 652 |
| datastores | 3 | 20,407 | 20,467 |

Every other component has the same chunk count as before (`list_components`, 2026-12-19: `ladder/list-components-after-2026-12-19.txt`). Two untouched components list fewer files than the
manifest has entries (`authentik` 563 of 564, `proxmox-backup-server` 88 of 90) with identical chunk counts. I inferred, from `ingest_vendor.py`, that a manifest file which yields no chunks is
counted as unchanged and not indexed; I did not look at those files.

## Checks after loading

- **Coverage** (`ladder/doc_coverage.py`, result `ladder/doc-coverage-after-load-2026-12-19.json`): level 1 **10 of 11** needs found (was 3); level 2 **11 of 11** (was 8). Not found: level 1 "admin login" (`AdminAuth`).
  Level 1 "upstream proxy" is found only at rank 4. This measures where passages rank, not whether a model uses them well.
- **Authentik task 9** (`harness/retrieval_task09.py`, result `vendor-docs/retrieval-task09-after-load-2026-12-19.json`, compared with `vendor-docs/retrieval-task09.json` from 2026-12-15, made after the corpus's previous change):
  **no difference** in any rank or file list; 17 of 22 needs found limited to a component, 16 of 22 unlimited. None of the new pages appear in its top results.
- **Database**: all chunk counts equal the before-record plus the four components' additions.

## Rollback

Delete only what was added: the `doc_chunks` rows under the file-path patterns in the rollback section of `documentation-load-procedure-2026-12-18.md`, then the 38 files, then restore the saved
manifest `vendor-manifest.before.json` (SHA-256 `fc6ee7e6…3d`). Each of these steps needs its own approval.

## Notes for later runs

- The service's certificate is now a public one that the system trust store verifies. Run the harness scripts without `--ca`; the homelab root fails against it. Verification stays on.
- Any comparison with a run made before this load has to say it crosses corpus 1 to corpus 2.
- The embedding run used the Framework's embeddings server. At that time its GPU was 0% busy and no client was connected.
