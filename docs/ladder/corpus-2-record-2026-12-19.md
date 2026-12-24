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

## Addition, 2026-12-25: the search code also changed

"Corpus 2" names the documents. It does not name the service's search code, which changed during the ladder runs. This was found on 2026-12-25 from the deploy records in the
`proxmox-homelab` repo (`docs/docs-rag-vendor/test-plan.md`) and from the saved searches of our own runs.

| Runs | Search |
|---|---|
| The checks above (2026-12-19, morning) | by meaning only |
| Batch 1 (2026-12-19, 16:20 to 16:58) | hybrid (meaning plus rare keywords), across a redeploy at 16:33 that cost level 1 r3 three lookups |
| Batch 2 and the repairs (2026-12-24) | hybrid, the deploy of 2026-12-23 (`bbba7af7`): faster keyword search with a 1 s limit, and chunks that share a heading no longer merged |

- **Every draft and repair had hybrid search**, so no scored result used the search that the checks above measured. Batch 1 and batch 2 did not have the same version of it.
- **Results can differ between identical searches.** A keyword search that takes over 1 s is dropped without notice. In batch 2, 33 of 228 searches both took 1 s or more and came back in
  plain similarity order, which fits that; the service's logs were not read, so it is not confirmed.
- **An unknown component name** returns only "Error executing tool search_vendor_docs", without the intended list of close names. Three repair searches met this.

The code was merged into `proxmox-homelab` stable on 2026-12-25 (`95f00726`), identical to the last recorded deploy.

**Coverage repeated on 2026-12-25 with hybrid search on** (`ladder/doc-coverage-hybrid-2026-12-25.json`): the documents are unchanged (42 components, 130,353 chunks).

| Level | Needs found in the top 8 | At rank 1 |
|---|---|---|
| 1 | 11 of 11 (was 10) | 8 |
| 2 | 11 of 11 | 11 |
| 3 (first check) | 12 of 12 | 11 |

Level 1 "admin login" is now found, at rank 7. "Upstream proxy" fell from rank 4 to 6 and "report page" from 2 to 6. Level 2 "redis save" rose from 2 to 1. Level 3's one need below rank 1 is the read-only mount in compose, at rank 4.
The page that explains Traefik's certificate reload behaviour is at rank 1. As before, this shows that a passage can be found, not that a model uses it well.
