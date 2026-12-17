# VideoShadows · ShadowCode Product Excellence Score

**Hypothesis** — Reopening after a crash should show the queue at once and keep verified downloads.

Baseline `d2a1a80` to 3.0.0 build 54. [Measurements and limitations](CRUCIBLE_2026-12-17_R12.md).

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
| Reliability | 15 | 14 | Round 11 baseline | 14 | Damaged-prefix invariants proven; shutdown during recovery is safe. No user-facing reliability change beyond that. |
| Performance | 15 | 4 | Round 11 baseline | 5 | First queue page 0.795 to 1.300 s before, 0.058 to 0.133 s after, with a 2 GB interrupted bundle (four runs each) |
| Visual craftsmanship | 10 | pending | | pending | |
| Distinctive value | 10 | pending | | pending | |
| Accessibility | 5 | 1 | Round 11 baseline | 1 | Full keyboard and speech pending |

## Review record

[Downie history](https://software.charliemonroe.net/help/downie/?article=history) makes previous downloads retrievable. VideoShadows now reopens to its queue without waiting to check a large download that finished just before a crash, then marks it completed once its files verify. A timed comparison remains pending.

- Engineering evidence comes from [Round 12](CRUCIBLE_2026-12-17_R12.md). An interrupted job reads Downloading while its bundle is checked. Claims still scan every damaged row ahead of a healthy one.
- No new design sample this round.
- Clean-account and returning-user timing for all five jobs, appearance review and comparative evidence remain pending. The product score stays partial.
