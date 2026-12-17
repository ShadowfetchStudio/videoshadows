# VideoShadows · ShadowCode Product Excellence Score

**Hypothesis** — Media retrieval should preserve queue progress across interruptions.

Baseline `cd2ca54` to 3.0.0 build 53. [Measurements and limitations](CRUCIBLE_2026-12-17_R11.md).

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
| Reliability | 15 | 13 | Round 10 baseline | 14 | A damaged queue record appears as an unreadable job. Other downloads remain visible and can start. |
| Performance | 15 | 4 | Prior launch samples | 4 | No matched improvement established |
| Visual craftsmanship | 10 | pending | | pending | |
| Distinctive value | 10 | pending | | pending | |
| Accessibility | 5 | 1 | Named controls | 1 | Repeated AX checks, full keyboard and speech pending |

## Review record

[Downie history](https://software.charliemonroe.net/help/downie/?article=history) makes previous downloads retrievable. VideoShadows now also reopens a download that finished just before a crash as completed, with no Retry. A timed comparison remains pending.

- Engineering evidence comes from [Round 11](CRUCIBLE_2026-12-17_R11.md). A damaged row needs removal or restoration. Many unreadable entries can slow assignment. Crash recovery hashing still runs during startup.
- Design sample covers one repeated interaction. Command-F reached Filter results after setup.
- Clean-account and returning-user timing for all five jobs, appearance review and comparative evidence remain pending. The product score stays partial.
