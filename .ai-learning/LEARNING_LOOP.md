# VideoShadows continuous review

**[Round 13 · 3.0.0 build 56](CRUCIBLE_2026-12-17_R13.md)** · Move a collection containing both valid and damaged records, reopen Library and time the Finder and keyboard recovery paths on external storage.

**[Round 13 opening pass](CRUCIBLE_2026-12-17_R13.md)** · Move an item, reopen Library, relink it, verify the checksum and locate the original source without copying a private URL.

**Round 12 · 3.0.0 build 54** · [Review](CRUCIBLE_2026-12-17_R12.md). Measure claim latency with large damaged rows and consider filtering them in SQL. Time the five core jobs for new and returning users. Measure peak memory of paged queue loads at 10,000 rows.

**Round 11 · 3.0.0 build 53** · [Review](CRUCIBLE_2026-12-17_R11.md). Measure recovery and claim latency with a long prefix of damaged jobs. Confirm no invalid job is marked running, edited or deleted by recovery.

**Round 10 · 3.0.0 build 52** · [Review](CRUCIBLE_2026-12-17_R10.md). Store one job with malformed JSON in a disposable library and load the queue. Require the other jobs to load and the damaged row to stay unchanged.

**Round 9 · 3.0.0 build 51** · [Review](CRUCIBLE_2026-12-17_R9.md). Interrupt output publication with a disposable library and verify recovery on relaunch. Require consistent job status, checksum and file ownership without duplicate downloads.

**Round 8 · 3.0.0 build 50** · [Review](CRUCIBLE_2026-12-17_R8.md). Interrupt a refresh while a job completes and retry from the keyboard. Check focus, selection, row uniqueness and stored settings.

**Round 7 · 3.0.0 build 49** · [Review](CRUCIBLE_2026-12-17_R7.md). Interrupt a real refresh after the first page and trigger Retry from the keyboard. Require one consistent list, preserved selection and removal of the warning after recovery.

**Round 6 · 3.0.0 build 48** · [Review](CRUCIBLE_2026-12-17_R6.md). Measure peak and settled memory across repeated refreshes while the worker changes priorities. Require ordered unique IDs per snapshot, cancellation without partial display and stable memory after idle.

Run `python3 -B .ai-learning/loop.py` from the project root to see the next experiments. Start with the first unresolved user risk. Read the cited evidence and [existing lessons](LEARNINGS.md) before changing code. Priority reflects the latest evidence for each case. This plan is separate from the two human scorecards.

## Run a review

1. Repeat the failure or measure a baseline with generated data and isolated storage. Record hardware, load, build and the success condition. Keep credentials, local paths and personal media out of notes.
2. Add a failing regression, make one change and repeat it. Check a neighboring workflow for unintended effects. Preserve failed approaches and the reason a change helped or was rejected.
3. Record the results in a new Markdown file here. Separate direct observations from explanations that still need testing. Include the command, fixture size, distribution, limitations, rollback condition and next comparison.
4. Run `python3 -B .ai-learning/loop.py --draft` and save stdout as a new JSONL draft in workspace scratch. It clears values, results and evidence, carries forward planned experiments and sets the checked-out revision. Use the revision actually tested and describe any uncommitted change in the note.
5. Complete each row. Cite a local Markdown filename in `evidence`. Record a nonnegative measurement or `null` when unmeasured. Set status to `blocked`, `regressed`, `open`, `pending` or `passed`. Give a specific lesson, next intervention and check that could rule it out. Add a new case on its own row when a different risk emerges.
6. Run `python3 -B .ai-learning/loop.py --append "$DRAFT"` with DRAFT pointing to the reviewed file. Inspect the Git diff and rerun the plan. Keep the notes and measurements in the same commit. CI validates structure and runs the regression tests. It does not certify that an observation is true.

## How results change the next run

Each blocked fixture stays visible until a measured pass matches its metric, unit, direction and fixture. A pass on a second fixture cannot clear the first. Use the listed round and note to recover the original conditions. A numerical change in the wrong direction prompts a repeat under matched conditions. It does not prove a regression by itself. A changed metric, unit, direction or fixture suppresses the delta. Use a new fixture label for a different workload, test duration, sample size, host class or profile. Do not remove or rename a case to clear its history. Keep skipped cases pending. Only humans assign product and release scores.

## Five experiments from round 4

| Pass | Improvement to investigate | Check before adopting it |
| --- | --- | --- |
| Destruction | Kill the synthetic worker after a partial transfer and again during library commit. | Ensure exactly one completed library item and no orphan workers on restart. |
| Reconstruction | Close the final window and reopen from the Dock during local queue recovery. | Verify the accessible window reappears and the active job is not duplicated. |
| Acceleration | Measure listing and filter p95 on a synthetic 10,000-job library while progress updates run. | Check the selected row and scroll position survive refresh. |
| Refinement | Inspect a loopback item, check its rights note, queue it and find the transcript by keyboard. | Verify focus reaches the next action without activating Quick Download. |
| Certification | Launch with Finder-like paths and a deliberately missing test transcoder. | Offer a recovery action without changing completed files or retrying automatically. |

[Round 4 evidence](CRUCIBLE_2026-12-16_R4.md) · [Append-only observations](experiments.jsonl) · [Open work](IMPROVEMENT_BACKLOG.md)

## Five experiments from round 5

[Evidence and remaining risks](CRUCIBLE_2026-12-16_R5.md). Run the ranked plan first to see any earlier blockers.

| Pass | Next experiment | Decision check |
| --- | --- | --- |
| Destruction | Interrupt the bridge between writing media and committing the library row. | Require exactly one resumable item and no orphan process after reopening. |
| Reconstruction | Close the last window during a local queue recovery, then reopen through the Dock. | Check that the selected job and progress return once without duplicate work. |
| Acceleration | Populate a synthetic library with 10,000 jobs, then filter during progress bursts. | Compare p95 to an idle library and assert results retain order under pagination. |
| Refinement | Use the keyboard to inspect a local item, confirm rights, queue it and locate its transcript. | Check spoken labels and count actions from fresh and returning profiles. |
| Certification | Hide the test transcoder and start a local export from a Finder-like environment. | Require a useful recovery message and preserve existing media and queue state. |
