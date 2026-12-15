# Performance baseline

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
