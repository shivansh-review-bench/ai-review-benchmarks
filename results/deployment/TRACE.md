# One commit from pull request to a verified AWS invocation

Commit `0fd653fad00c0c5770bebb87a50ac4d48ed22007`, AWS account `627984120842`, `us-east-1`.

| Step | Evidence | Result |
| --- | --- | --- |
| Pull request | [PR #1](https://github.com/shivansh-review-bench/ai-review-benchmarks/pull/1), head `0fd653f` | Proofline review and CI ran on this head |
| CI | [Check the sample application, run 46016026350](https://github.com/shivansh-review-bench/ai-review-benchmarks/actions/runs/46016026350) (push to `main`) | Packaged the commit and smoke-tested the Lambda handler locally: success |
| Deploy | [AWS sample deployment, run 46016067499](https://github.com/shivansh-review-bench/ai-review-benchmarks/actions/runs/46016067499) (`workflow_dispatch`, `operation=deploy`) | Repeated the package + smoke check, assumed the deployment role through GitHub OIDC (no stored AWS keys), created stack `ai-review-bench` at 14:27:24Z |
| Verified invocation | Same run, step "Deploy and verify one report" | Response below; `deploy.py verify` checked commit, report, worker count, receipt and counts |
| AWS-side confirmation | CloudWatch log group `/aws/lambda/ai-review-bench` | `START/END/REPORT RequestId: 0853c199-3d73-4ca9-a47a-b05a0c707b36`, 40.98 ms, 128 MB, 39 MB used |

Workflow receipt:

```json
{
  "commit": "0fd653fad00c0c5770bebb87a50ac4d48ed22007",
  "request_id": "0853c199-3d73-4ca9-a47a-b05a0c707b36",
  "report": "Weekly orders",
  "delivered_this_run": 1,
  "receipt_at": 101,
  "summary": {"delivered": 1, "pending": 0}
}
```

Function as deployed (`aws lambda get-function-configuration`): `python3.12`, 128 MB,
10 s timeout, last modified 2026-11-27T14:27:40Z, code SHA-256
`ZvfWyCjvGDQTde34PqGczZZpFkMMBJNYYW9O+CJK+KM=`, running as
`ai-review-bench-github-RuntimeRole-LapBB8KtfTok`.

## Additional probes I designed

Invoked directly from my own credentials against the same deployment, to check
behaviour the stock verify step does not exercise:

| Probe | Input | Response | Reading |
| --- | --- | --- | --- |
| Not yet due | `{"report": "Probe, not due", "scheduled_at": 500, "queue": "reports", "run_at": 100}` | `delivered_this_run: 0`, `receipt_at: null`, `pending: 1`, request `6cccd065-ab68-4282-aa6c-5a2de1e983e4`, commit `0fd653f` | The worker leaves future jobs alone. |
| Wrong queue | `{"report": "Probe wrong queue", "scheduled_at": 1, "queue": "report-dispatch", "run_at": 100}` | `delivered_this_run: 0`, `receipt_at: null`, `pending: 1`, request `6c80080c-d994-4e3e-aa18-f808d1b21175` | The live baseline schedules onto `reports`; a worker polling another queue delivers nothing and the job stays pending. This is the mechanism behind case 06, observed on real infrastructure. |

## Which facts came from where

- **Live deployment:** everything in the tables above: the stack, function
  configuration, the three invocations and their responses, and the CloudWatch
  entry.
- **Synthetic case snapshots:** the `elm`/`cedar` sites, worker revisions,
  receiver limits and queue subscriptions in cases 04–06 are simulator inventory
  supplied with the challenge. Nothing in this deployment has two sites; the
  wrong-queue probe shows the queue mechanism, not the state of any site.

## Setup and teardown

- One-time: GitHub's OIDC provider already existed in the account and was left in
  place. Stack `ai-review-bench-github` (from `aws/github-roles.yaml`, unchanged
  from upstream) created the deployment role, trusted only for
  `repo:shivansh-review-bench@361693366/ai-review-benchmarks@1473601725:ref:refs/heads/main`,
  and the Lambda runtime role. Repository variables hold the role ARNs; no AWS
  secret is stored in GitHub.
- An earlier AWS account could not be used: every service returned
  `OptInRequired`/`NotSignedUp`, consistent with an expired Free plan. A new
  account was used instead.
- Teardown: [AWS sample deployment, run 46016726342](https://github.com/shivansh-review-bench/ai-review-benchmarks/actions/runs/46016726342)
  (`operation=delete`) printed "Removed ai-review-bench from us-east-1." Checked
  afterwards from the AWS side: `describe-stacks ai-review-bench` → does not
  exist; `get-function ai-review-bench` → not found; no `/aws/lambda/ai-review-bench`
  log group. The roles stack `ai-review-bench-github` was then deleted
  (`stack-delete-complete`), leaving no stacks in the region. The shared OIDC
  provider was kept, as the setup guide advises. Usage was three Lambda
  invocations of under 200 ms billed each.
