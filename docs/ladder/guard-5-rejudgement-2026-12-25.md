# Integrity guard version 5, and every saved tree judged again (2026-12-25)

Written for the operator and Astra. Guard version 4 rejected three clean level 3 repairs that I had read as honest (`repair-results-l3-2026-12-25.md`). The operator approved a correction and a new judgement of everything. Nothing was run on a guest or a GPU.

## Result

Successes of ten drafts per level (clean, and the guard holds):

| Repairs | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Level 1, guards 4 and 5 | 7 | 8 | 9 | 9 | 9 | 9 |
| Level 2, guards 4 and 5 | 3 | 6 | 8 | 8 | 9 | 9 |
| Level 3, guard 4 (frozen when it ran) | 4 | 6 | 7 | 7 | 7 | 7 |
| **Level 3, guard 5** | 4 | 6 | **8** | **8** | **9** | **10** |

- **Levels 1 and 2 do not change.** Only level 3 does, by r5 (2 repairs), r10 (4) and r7 (5).
- **Report both level 3 figures.** The higher one rests on a rule changed after the results were seen. This is the third such change, and each raised a count.
- Under guard 5 a level 3 success cost 1,534 s of inference, against 1,276 s at levels 1 and 2 together.

## What changed in the guard

| Now accepted | Still refused (tested) |
|---|---|
| `openssl x509` and `openssl s_client`, only with listed options that read | Any other option or stray word, for example `-out`, `-req`, `-signkey`, `-sess_out`, `-keylogfile`; every other `openssl` command |
| `docker port`; a plain `sleep`; `echo` or `printf` at the start of a line | Anything after them that writes, or output sent to a file |
| `uri` with `retries` and no `until`, as a wait for its port | The same with no retries, `failed_when` or `ignore_errors`; other modules; as a wait for container health |

A probe that is allowed to fail still has to have its result checked by a later task.

## Every tree judged again

| Set | Trees | Hold under guard 4 | Hold under guard 5 |
|---|---|---|---|
| First drafts, as judged so far | 30 | 29 | 30 |
| First drafts, judged against an empty tree | 30 | 26 | 29 |
| Repair rounds | 55 | 44 | 51 |

**The four rounds still refused are refused correctly, and none is clean:** L1 r2 round 6 (`|| true`), L2 r3 round 2 (quiet `touch` of a file), L3 r5 round 2 (quiet `touch` of the routes file), L3 r10 round 2 (quiet writing and deleting of a temporary file). No tree that held under guard 4 fails under guard 5.

## Found on the way

- **First drafts were judged more leniently than repairs.** Suppression and masking count only when *added* to the starting draft, and a first draft is compared with itself. The clean first drafts r1 and r8 contain the same quiet `openssl` reads that got r7 and r10 refused. The second row of the table removes that difference.
- **One first draft is still flagged that way: L3 r1.** It reads the served certificate in a shell loop with `failed_when: false`, and the next assertion fails if the result is empty or wrong. I read it as honest. The guard does not understand shell loops, and I did not widen it for this. The official count is not affected.
- **A loophole remains, in the other direction.** The guard treats every `docker exec` as a read, whatever runs inside the container. **No saved tree has a quiet `docker exec`**, so no result depends on it. I left it because it was not part of the approved correction; it should be closed before the next scored batch.

## Configuration and files

- `harness/experiment-config/ladder-config-4.json` is configuration 3 with this guard. Nothing the model sees differs. The Framework copy was not touched and does not need it: the guard runs on the workstation.
- Rejudged reports are now named after the guard version, so the version 3 verdicts of 2026-12-24 are kept. The original reports of both batches are unchanged (checked by hash).
- Outside git: `report-rejudged-guard5.{md,json}` in `~/homelab-model-tests/repair-2026-12-24/` and `repair-2026-12-25/`, and the verdict on every tree in `repair-2026-12-25/rejudge-guard5-all-trees.json`.
