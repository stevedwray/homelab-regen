# Evaluator versions and how failures are classified

## Evaluator versions

| Version | Date | Change | Effect on earlier results |
|---|---|---|---|
| 1 | 2026-12-16 | First acceptance tests (12). `ldap_operator` counted any non-zero exit for the wrong password as "rejected". `bind_flow` accepted only identification, password, login as three stages. | The historical results (`~/homelab-model-tests/validation/runs/*`) were made with this version and are kept unchanged. |
| 1b | 2026-12-18 | `bind_flow` also accepts identification + login when the identification stage's `password_stage` is set (operator decision). | F1, D2 rescored (F1-r2, D2-r2); D6 unchanged. The earlier runs stay as recorded. |
| 2 | 2026-12-18 | `ldap_operator` requires LDAP result 49 and the words "invalid credentials" for the wrong password. A refused connection (255), TLS error, timeout, or an exit 49 without the message no longer counts. The run result records `evaluator_version`. | Checked on all 176 recorded acceptance files: the 28 `ldap_operator` passes all had `wrong_password_exit` 49, the 142 fails had 255 (server unreachable) and 6 had 0 (D6); so no earlier pass changes. D6 (wrong password exits 0) still fails. Earlier runs have no `evaluator_version` field: read as 1 or 1b. |

Rule: a change to a test is a new version, recorded here with its effect. Old result files are never rewritten; to apply a new
version to an old candidate, run it again under a new run id.

Regression fixtures (`validation/test_acceptance.py`): D6's bypass (any password binds), a refused connection, a TLS failure,
exit 49 without the message, a timeout (blocked, not passed), and the version number.

## Classification of a failure

Every failure recorded in an autonomous-repair round gets exactly one class. The class is decided by a person (or by a stated
rule below) after the round, not by the model, and is recorded beside the round.

| Class | Meaning | Test |
|---|---|---|
| Candidate defect | The generated code is wrong for the lab and would be wrong on the real system. | Would the same code fail in the real lab with the same inputs? If yes, a candidate defect. |
| Environment limitation | The guest differs from the lab in a way the candidate cannot be blamed for. | The failure disappears when the guest is made like the lab (for example `pull: always` with no registry route). Applied by `validation/accommodate.py` to the run's copy and recorded; never by the model. |
| Timing race | The same code passes on a repeat, or after waiting. | The same tree gives a different result on a second run, or the failure is a request sent seconds before the application accepts it (bootstrap token after /ready, default flows after /ready). Retries added by a repair for this are recorded as such. |
| Evaluator defect | The test is wrong or too strict or too lax. | A correct implementation fails it, or an incorrect one passes it. Fixed only as a new evaluator version. |

Known cases: `pull: always` is an environment limitation; the bootstrap-token delay is a timing race; the v1 negative LDAP test
and the three-stage-only `bind_flow` were evaluator defects; the accepted-400 tasks (see the scan below) are candidate
defects unless a person classes a case as an expected duplicate.

## Transcription errors (from 2026-12-27)

A candidate defect gets a second label that says how it came about. It does not change the class, the verdict or any count.

| Label | Meaning | Test |
|---|---|---|
| Transcription error | The model had the right value and wrote a damaged copy of it. | The specification (or a documentation page the model had read) states the exact value; the code holds a word that is almost it: characters missing, changed, swapped, or replaced by an ellipsis. |
| Reasoning error | The model chose a wrong value, structure or step. | Everything else, including a name that nobody gave it (an invented one) and a different but well-formed value, unless the captured session shows that it meant to copy. |

- **The authority is the source, never the model.** `harness/exact_values.py` reads the values from the spec, parses the draft and compares. The draft's own checks, comments and `GAPS.md` do not count.
- The tool's `damaged` findings are candidates; a person confirms each one. Its `different` and `not_seen` findings are for reading and are not transcription errors by themselves.
- It knows the values in the spec. A miscopied module parameter or field name from a documentation page is found by a person, from the captured requests.
- One error counts once per draft, with the number of places. Found in a draft and again in its repairs, it is one origin, and the repairs that failed to remove it are named.
- The 30 drafts made before this rule hold one: batch 1 level 2 r1, `AUTHENTIK_POSTG…WORD` for `AUTHENTIK_POSTGRES_PASSWORD`. Its first repair saw the error and wrote another damaged copy, `AUTHENTIK_POS…RD`.

## Tasks that accept an HTTP error as success

`validation/scan_error_acceptance.py TREE` lists uri tasks whose `status_code` includes a 4xx and whether a later GET of the
same collection could verify the state. Results on the six original candidates (2026-12-18):

| Candidate | Tasks accepting a 4xx | of them with no later GET of the same collection |
|---|---|---|
| D2 | 16 | 13 |
| D6 | 15 | 14 |
| F1 | 0 | 0 |
| F5 | 14 | 9 |
| G2 | 16 | 15 |
| G4 | 18 | 11 |

The rule the scan supports: an expected error is named (the one code, with the reason) and the resulting state is verified
independently. The scan is a report, not a gate: it cannot tell an intended "already exists" from a hidden failure, so each case is
classified by a person. It is not shown to the model in the scored experiment, so it adds nothing to the repair feedback.
