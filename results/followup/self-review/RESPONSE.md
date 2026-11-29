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

## Second review (after the fixes above)

Review `01a21d49-ebb1-7699-9a9f-0da6fae77691`, raw output `raw_pr1_run2.json`.
It reported 14 findings and again said it could not finish. The ones below were
worth fixing; the rest are answered with evidence. Proofline kept reviewing each
push after this; those rounds are answered further down.

| Finding | Verdict | What I did |
| --- | --- | --- |
| Blind packets keep run IDs, commit hashes and related-PR references (×3) | Agree | Redacted in `anonymise`; packets rebuilt under the same blind key (25 changed, prose unchanged). Grader notes now state that blinding was partial, including that the grader had seen provider output formats. |
| `verify_cases.py` exits 0 even when a verdict changes | Agree | Each probe returns an exact observation compared with `EXPECTED`; any mismatch exits 1. Tested by feeding a wrong expectation (exit 1, case named). |
| Case 05 probe passes if nothing is exported | Agree | Also requires all 70 rows to be sent. |
| `load_case` leaves the patched module cached | Agree | Restores the caller's `sys.modules` entry. |
| `rebuild` crashes on a missing packet | Agree | Creates the directory and writes missing packets. |
| Totals can compare different case sets | Agree | Totals use only the pairs every graded provider shares and list them; here all 11 pairs are shared, so the numbers are unchanged. |
| A second review inside the window would be scored | Agree on the code, not the data | No window in this batch contained a second trigger. Defined in a protocol amendment rather than adding review grouping now. |
| A quiet review of the held-out case has no outcome | Agree | Protocol amendment: correct-case outcomes follow the answer key. |
| "Persists": packet R-10 lost text after `<` | Disagree | R-10 was unchanged by the anonymiser fix; lines 16–18 are complete. The finding is stale. |
| "Persists": temp copies left on disk | Disagree | Measured 0 leftover directories after a full run of both scripts. |
| "Persists": edited-comment timing | Disagree, narrowly | Fixed for every item with an edit time. The remaining path is GitHub review objects, which expose no `updated_at`; for those the submitted time is the only evidence. |
| Greptile settings placeholder | Agree | Recorded what is known (free plan, defaults) and stated that the settings were not captured at run time. |

## Reviews three to six (on later pushes)

Proofline re-reviewed every push: `ea1edd4` (8 comments), `0e15f4b` (1),
`625b121` (5) and `cc9aba0` (6). Raw comments: `raw_pr1_rounds3to6.json`. Reviews
`01a21d72-3f0a-76ba-8d1e-096ce4caff10`, `01a21dbe-6adf-744f-add0-17ffafc9e74b`,
`01a21dd3-a78e-721a-9c12-e47228a64492`, `01a21def-595b-7620-b993-ccbf7a2543ae`.

The 20 comments make 16 distinct points (timestamps in packets came up three
times, Copilot triggers twice, edited-comment timing twice). I fixed 15 of them
and accepted one as a limitation I can't fix after the fact. Every fix was
checked with a throwaway-data test that fails before the fix. After rerunning
everything on the real data, `SCORES.md` is byte-for-byte unchanged and every
verification script still matches.

| Finding | Severity | Verdict | What I did |
| --- | --- | --- | --- |
| Packets turn decimal timestamps into `[sha]`, so R-24, R-28 and R-33 commands can't run (×3) | Warning | Agree. My round-2 redaction overreached | Redact only tokens with a hex letter, or prefixes of commits the benchmark used. Rebuilt all 47 packets and checked none still holds a hash. No label depended on the numbers. |
| Edited comments are dated by their last edit even when an earlier captured version already held the finding (×2, Qodo example) | Warning | **Agree. I was wrong to dismiss this in round 2** | An item now counts from the earliest captured version with real content. `rescore`: one first-review time moved 3 s earlier, no outcome changed. Protocol amendment. |
| Output from before the trigger counts as in-window | Warning | Agree | Window is now trigger ≤ t ≤ deadline. No stored data changed. |
| NO_REVIEW keeps a stale `first_review_at` | Warning | Agree | Cleared in every branch with no qualifying item. |
| Copilot ledger shows triggers for 8 never-requested PRs, and calls manual requests automatic (×2) | Warning | Agree | Cleared `trigger`/`triggered_at` on the 8 rows (`opened_at` kept). All 11 settings notes now describe the manual setup. |
| Scorer hardcodes 07 and 08 as the correct cases | Warning | Agree | Verdicts are read from `ANSWER_KEY.md` and the held-out key. The scorer exits if any case has no verdict. |
| Swapped packet IDs are scored against the wrong attempt; unknown IDs crash | Warning | Agree | Each row's case and condition must match its packet's attempt. Errors cite the CSV line. |
| Stance typos reach `SCORES.md` | Warning | Agree | Only `CONDITIONAL`, `ATTRIBUTED` and `ASSERTED` are accepted. |
| `append` writes grade rows before mappings, so a failed retry can reuse packet IDs | Serious | Agree | All packets are rendered first. A missing raw file now fails before anything is written (tested). |
| `append` crashes after an empty export and prints a backwards range | Serious | Agree | Numbering starts at R-01, the directory is created, and a no-op says so. |
| `score` crashes on an empty export (`set.intersection()` with no sets) | Serious | Agree | An empty shared set is used. |
| `collect --provider` accepts a typo silently | Warning | Agree | Validated before any GitHub call. |
| README lists `REVIEWED` and `PENDING` as `mark` outcomes, which `mark` rejects | Warning | Agree | Lists only accepted values and says which outcomes `collect` sets. |
| Reviewer headings and markup can pass as packet structure | Warning | Agree | Each review body and annotation is quoted in a literal block. |
| Reviewer text could steer the AI grader | Warning | Agree, partly fixed | Packets now label the quoted items as evidence, not instructions. The real safeguard for this run is that I re-checked every uncertain row and all twelve stances myself. |
| Graders could open `blind_key.json` and `results/raw` in the same checkout | Serious | Agree. **Limitation, not fixed** | True, and it can't be undone for grades already made. Recorded in `GRADER_NOTES.md` with the fix for a rerun: a separate workspace holding only packets and the sheet. |

What these rounds showed about Proofline: it kept finding real problems, including
in code I had written in response to its earlier reviews. It also caught one place
where I had pushed back wrongly. Its findings narrowed from data-integrity issues
toward crash-on-empty-input edge cases as the PR stabilised.
