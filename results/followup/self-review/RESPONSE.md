# Proofline's review of this PR, and what I did about it

Proofline was installed on this harness repository only after every reviewer run
had finished, so it never had access to the answer key during the benchmark.
Raw output: `raw_pr1_run1.json` (review `01a21d0b-67c0-748c-bd00-6a1b43e57707`).

The first run reported 11 findings and said it could not finish the review. Three
of the 11 repeat another finding (Greptile settings twice, edited-comment timing
three times), so there were 8 distinct issues. I checked each one against the
code and data before acting.

| # | Finding | Severity | Checked by | Verdict | What changed |
| --- | --- | --- | --- | --- | --- |
| 1 | `open` crashes with `KeyError` on an unknown `--provider` | Serious | `bench.py open --provider typo` raised a traceback | Agree | Shared `require_provider()` used by `setup` and `open`; now prints "Unknown provider 'typo'". |
| 2 | Greptile `settings_note` is the literal placeholder `WHAT YOU SAW` | Warning ×2 | `attempts.json`: all 11 Greptile attempts | Agree | My operator error: I pasted the instruction text. Replaced with what was recorded about the plan, marking what was not captured at run time. |
| 3 | Packet anonymiser deletes text after a literal `<` | Warning | Diffed packets after the fix | Agree | Strip only real tags. `grade.py rebuild` re-rendered packets under the same blind key: R-06 and R-29 had lost text. Both were already `KEY` on other text; no grade changed. |
| 4 | PROTOCOL says `run-…` repositories; the harness creates `reports-…` | Warning | Read both | Agree | Dated amendment in PROTOCOL.md rather than editing the frozen text. |
| 5 | `verify_cases.py` leaves temporary app copies behind | Warning | Counted temp dirs before and after a run | Agree | One process-wide `TemporaryDirectory`; probe connections closed so Windows can delete the SQLite files. 0 left behind. |
| 6 | A recovered PR gets a later deadline (`triggered_at` = recovery time) | Warning | Read `cmd_open` | Agree | Window starts at PR creation for `pr_opened`. No attempt in this batch was recovered, so no data changed. |
| 7 | Comment says the window closed "after" the last collection; the guard means "before" | Warning | Read the guard | Agree | Comment rewritten. |
| 8 | A comment first seen already edited is dated to its creation | Warning ×3 | `rescore` on stored raw data | Agree | Content counts from the later of creation and last update unless an earlier version was captured. 21 first-review times moved later; Proofline's own example (Proofline snapshot 04: 68 s early) reproduced exactly. No outcome changed. |

## Where I did not simply accept the suggestion

- **#4:** Proofline suggested editing PROTOCOL.md. The protocol's value is that
  it was frozen before any run, so I added a dated amendment and left the
  original text intact.
- **#8:** Proofline said late content "can count toward the benchmark score".
  That is true of the code, but I checked whether it happened here before
  claiming it mattered: no scored item moved outside its 30-minute window. The
  fix changes latency numbers only.

## Notes on the review itself

- Every distinct finding was correct and specific, and three pointed at real
  data (`attempts.json` line numbers, the R-06 packet, a 68-second error) rather
  than only code.
- It duplicated findings and reported the review as incomplete on a large PR.
- `proofline login` fails on WSL without a Secret Service keychain; the
  `PROOFLINE_TOKEN` workaround worked.
