# Proofline follow-up: why did the snapshot reviews of cases 05 and 06 miss?

Follow-up experiment, not part of the scored first-review results.

## Evidence from the Proofline CLI (0.10.0, run from WSL with a personal token)

`proofline history --repo shivansh-review-bench/reports-proofline-snapshot --pr 2` (case 05):

| Field | Value |
| --- | --- |
| review id | `01a219d2-8c19-709b-8332-104b664223cc` |
| run_number | 1 |
| trigger_origin | AUTOMATIC |
| created_at → completed_at | 2026-11-26T21:45:58Z → 21:46:12Z (14 s) |
| finding_count / assessment_count | 0 / 0 |
| environment_display_names | `[]` (no environment linked) |

`proofline routing` for both reviews:

```json
// case 05, review 01a219d2-8c19-709b-8332-104b664223cc
{"status": "SUPPORTED", "version": "route_plan.specialist_shadow.v1",
 "plan": {"head_sha": "1f6f2a4d891c1481ae09c816fac4edcf361c45f1",
          "files": [], "assessments": [], "fallback_causes": []},
 "findings": []}

// case 06, review 01a219d2-99cd-72cb-bdee-722577e3e6da
{"status": "SUPPORTED", "version": "route_plan.specialist_shadow.v1",
 "plan": {"head_sha": "fcb0c2a94196532d3d49af8d99d731474b00c1c2",
          "files": [], "assessments": [], "fallback_causes": []},
 "findings": [{"finding_id": "01a219d3-310b-7174-89a5-80baf6119fc1",
               "placement": "INLINE", "rule": "PRE_JEV"}]}
```

## What this shows, and what it does not

- The recorded routing plan for both reviews lists no files and no assessments,
  and the case 05 run finished in 14 seconds. The published check calls these
  "a quick review of its diff".
- The single case 06 finding is the code-level worker/queue mismatch; nothing in
  the review cites the deployment snapshot in the PR description.
- The plan version is named `specialist_shadow`. What "shadow" means for routing
  is Proofline-internal and is not inferred here.

## Requested deeper review (2026-11-27)

The author opened each review in the Proofline console and requested a review
in more depth. Raw output: `raw_case05.json`, `raw_case06.json`.

| Case | First review (automatic, quick) | Requested deeper review |
| --- | --- | --- |
| 05 + snapshot | no findings | review `01a21cf4-5c11-…`, completed 12:22:14Z: no findings |
| 06 + snapshot | worker/queue mismatch, no site named | review `01a21cf6-0682-…`, completed 12:24:28Z: the same finding, no site named |

Graded with the same rules, both stay as they were (05 `MISSED`, 06 `PARTIAL`).
Review depth did not change the outcome. The deployment facts reached Proofline
only as PR description text, and neither run cited them. Proofline's intended
input for deployment facts is a linked environment, which this benchmark left
unlinked so every provider saw the same information. These results therefore
measure Proofline without its environment evidence; a linked-environment run
is the experiment that could change this conclusion.

Proofline also rewrote its existing GitHub check run in place with each new
run. The scored first review survives only because the harness stores every
version it collects.

## CLI friction found while collecting this

`proofline login` on WSL (Ubuntu, no Secret Service daemon) fails with
"the operating system keychain is unavailable" and cannot keep a sign-in. The
documented workaround, a personal token in `PROOFLINE_TOKEN`, worked.
