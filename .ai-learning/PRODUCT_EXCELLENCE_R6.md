# VideoShadows · ShadowCode Product Excellence Score

**Hypothesis** — Media retrieval should preserve queue progress across interruptions.

Baseline `45ed1ed` to 3.0.0 build 48. [Measurements and limitations](CRUCIBLE_2026-12-17_R6.md).

## Five workflows

Use the same starting state and success condition across revisions. Record completion, actions, context switches, elapsed time, mistakes and recovery in each cell or linked run log.

| Task | New before | New after | Returning before | Returning after |
| --- | --- | --- | --- | --- |
| Queue and recover a download | pending | pending | pending | pending |
| Discover media | pending | pending | pending | pending |
| Inspect rights and checksums | pending | pending | pending | pending |
| Export a clip | pending | pending | pending | pending |
| Find a transcript | pending | pending | pending | pending |

## Evidence and points

Feature count earns 0 points. Give each score a reason and a reproducible reference.

| Category | Cap | Before | Before evidence | After | After evidence |
| --- | ---: | ---: | --- | ---: | --- |
| Workflow efficiency | 25 | pending | | pending | |
| Usability | 20 | pending | | pending | |
| Reliability | 15 | 8 | Round 5 baseline | 9 | The native app now refreshes large queues in bounded pages and applies the result only after all jobs arrive. |
| Performance | 15 | 4 | Prior launch samples | 4 | No matched improvement established |
| Visual craftsmanship | 10 | pending | | pending | |
| Distinctive value | 10 | pending | | pending | |
| Accessibility | 5 | 1 | Named controls | 1 | Repeated AX checks, full keyboard and speech pending |

## Review record

- Engineering evidence comes from [round 6](CRUCIBLE_2026-12-17_R6.md). The bridge still retains one snapshot proportional to the queue size. A single job above the page limit fails the refresh. Retry after a crash between file publication and library commit still needs a separate test.
- Design sample covers one repeated interaction. Command-F reached Filter results after setup.
- Clean-account and returning-user timing for all five jobs, appearance review and comparative evidence remain pending. The product score stays partial.
