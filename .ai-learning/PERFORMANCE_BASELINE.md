# Performance baseline

**Round 12 · 3.0.0 build 54** · [Review](CRUCIBLE_2026-12-17_R12.md). With a 2 GB interrupted bundle, the first queue page took 0.795 to 1.300 s before and 0.058 to 0.133 s after (four runs each). With 10,000 small damaged jobs ahead of a healthy one, each claim took 44 to 57 ms. The 131 passing Python checks took 73.25 seconds.

**Round 11 · 3.0.0 build 53** · [Review](CRUCIBLE_2026-12-17_R11.md). The 128 passing Python checks took 82.91 seconds. The two Swift suites took 7.01 and 3.44 seconds. The claim path now validates records in priority order. Latency with many damaged jobs remains unmeasured.

**Round 10 · 3.0.0 build 52** · [Review](CRUCIBLE_2026-12-17_R10.md). A 256 MB relaunch run took a median 0.121 to 0.129 s before and 0.123 to 0.135 s after, but no longer needs Retry and leaves no staging folder. Recovery at launch now hashes the bundle: 0.0009 s before, 0.121 to 0.134 s after. No memory improvement is claimed.

**Round 9 · 3.0.0 build 51** · [Review](CRUCIBLE_2026-12-17_R9.md). The stress run covered 10,000 rows and a concurrent removal. Paging still starts from an in-memory snapshot. No memory improvement is claimed.

**Round 8 · 3.0.0 build 50** · [Review](CRUCIBLE_2026-12-17_R8.md). Both native and Python stress tests ran with VIDEOSHADOWS_QUEUE_STRESS=1. The 10,000-job fixture and the oversized single-row regression passed. The database snapshot still loads all rows into memory.

**Round 7 · 3.0.0 build 49** · [Review](CRUCIBLE_2026-12-17_R7.md). With VIDEOSHADOWS_QUEUE_STRESS=1, the Python and native tests reconstructed a 10,000-row queue with Unicode titles. The Swift client now uses a set of IDs during decoding. Peak and settled memory under sustained mutation remain unmeasured.

**Round 6 · 3.0.0 build 48** · [Review](CRUCIBLE_2026-12-17_R6.md). With VIDEOSHADOWS_QUEUE_STRESS=1 the Python test collected 10,000 ordered IDs in 40 pages, at most 398,388 bytes per result, in 0.424 seconds in one local run. The Swift client separately read the same number of ordered IDs through the real bridge. The app combines overlapping refresh requests and intersects selected IDs with a set to avoid repeated linear scans.

**Round 5 · 3.0.0 build 47** · [Review](CRUCIBLE_2026-12-16_R5.md). See the minute samples, app process scans and action timings under Acceleration and Refinement.

Measured on the owner's Mac mini (Apple silicon, macOS 27.2), 2026-12-15, v2.8.0:

| What | Result |
|---|---|
| `pytest -q` full suite (103 tests) | ~46 s (baseline 2.7.0 suite of 86 tests: 63.7 s on first, cold run) |
| `scripts/build.py` (PyInstaller, `--clean`) | ~40 s wall; PyInstaller reports ~36.5 s |
| `VideoShadows.app` size | 673 MB (bundles Python, Qt, Playwright headless Chromium, CTranslate2) |
| `VideoShadows.icns` | 2.5 MB (all ten iconset sizes) |
| First-launch migration of a 77 KB library (1 file) | well under 1 s inside the frozen app (`--smoke-ui` run completed normally) |

Carried over from the 2.7.0 CHANGELOG (not re-measured in this session): 1,000-row live filter 42.6 ms → 1.5 ms with the job-row cache; 34 ms startup font-alias scan removed.

Migration cost scales with the size of the VideoBot folder (it is a full copy plus SHA-256 of database files and an `integrity_check`). `speech-models/` can hold up to ~485 MB (small model); expect a few seconds on SSD in that case.

## 3.0.0 native vs 2.8.0 Qt (same Mac, 2026-12-15, temp HOME, 3 runs, median; `scripts/measure_launch.swift`, 5 s settle)

| What | Qt 2.8.0 | Native 3.0.0 |
|---|---|---|
| Time to first window | 0.443 s (0.947 / 0.443 / 0.434) | 0.380 s (1.515 cold / 0.380 / 0.379) |
| Idle CPU after 5 s | 0.5 % | 0.0 % |
| Resident memory (app + engine child) | 180 MB | 167 MB |
| Bundle size | 673 MB | 582 MB (engine without Qt) |
| Clean engine + app build | ~40 s (PyInstaller) | ~52 s first build; ~15 s Swift-only rebuild with `--reuse-engine` |
| Swift tests | — | 23 tests, ~9 s |

The Mac was shared with other agents (load average ~4–5) during these runs; numbers are indicative.
