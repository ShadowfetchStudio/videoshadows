# VideoShadows continuous review

Run `python3 -B .ai-learning/loop.py` from the project root to see the next experiments. Start with the first unresolved user risk. Read the cited evidence and [existing lessons](LEARNINGS.md) before changing code. Priority reflects the latest evidence for each case. This plan is separate from the two human scorecards.

## Run a review

1. Repeat the failure or measure a baseline with generated data and isolated storage. Record hardware, load, build and the success condition. Keep credentials, local paths and personal media out of notes.
2. Add a failing regression, make one change and repeat it. Check a neighboring workflow for unintended effects. Preserve failed approaches and the reason a change helped or was rejected.
3. Record the results in a new Markdown file here. Separate direct observations from explanations that still need testing. Include the command, fixture size, distribution, limitations, rollback condition and next comparison.
4. Run `python3 -B .ai-learning/loop.py --draft` and save stdout as a new JSONL draft in workspace scratch. It clears values, results and evidence, carries forward planned experiments and sets the checked-out revision. Use the revision actually tested and describe any uncommitted change in the note.
5. Complete each row. Cite a local Markdown filename in `evidence`. Record a nonnegative measurement or `null` when unmeasured. Set status to `blocked`, `regressed`, `open`, `pending` or `passed`. Give a specific lesson, next intervention and check that could rule it out. Add a new case on its own row when a different risk emerges.
6. Run `python3 -B .ai-learning/loop.py --append "$DRAFT"` with DRAFT pointing to the reviewed file. Inspect the Git diff and rerun the plan. Keep the notes and measurements in the same commit. CI validates structure and runs the regression tests. It does not certify that an observation is true.

## How results change the next run

A blocker remains first until a matched pass addresses it. A numerical change in the wrong direction prompts a repeat under matched conditions. It does not prove a regression by itself. A changed metric, unit, direction or fixture suppresses the delta. Use a new fixture label for a different workload, test duration, sample size, host class or profile. Do not remove or rename a case to clear its history. Keep skipped cases pending. Only humans assign product and release scores.

## Five experiments from round 4

| Pass | Improvement to investigate | Check before adopting it |
| --- | --- | --- |
| Destruction | Kill the synthetic worker after a partial transfer and again during library commit. | Ensure exactly one completed library item and no orphan workers on restart. |
| Reconstruction | Close the final window and reopen from the Dock during local queue recovery. | Verify the accessible window reappears and the active job is not duplicated. |
| Acceleration | Measure listing and filter p95 on a synthetic 10,000-job library while progress updates run. | Check the selected row and scroll position survive refresh. |
| Refinement | Inspect a loopback item, check its rights note, queue it and find the transcript by keyboard. | Verify focus reaches the next action without activating Quick Download. |
| Certification | Launch with Finder-like paths and a deliberately missing test transcoder. | Offer a recovery action without changing completed files or retrying automatically. |

[Round 4 evidence](CRUCIBLE_2026-12-16_R4.md) · [Append-only observations](experiments.jsonl) · [Open work](IMPROVEMENT_BACKLOG.md)
