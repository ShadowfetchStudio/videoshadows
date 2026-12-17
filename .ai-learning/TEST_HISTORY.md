# Test history

**[Round 13 · 3.0.0 build 56](CRUCIBLE_2026-12-17_R13.md)** · On efa7948 a list or object in job_id raised TypeError in two regression cases. Deeply nested JSON was already handled. All six focused cases passed after the fix. The full suite passed 134 tests with one skip. Ruff lint and formatting passed.

**[Round 13 opening pass](CRUCIBLE_2026-12-17_R13.md)** · The full Python suite passed 131 tests with one skip. Ruff lint and formatting passed. This covers the backend and library recovery. No Finder interaction or external download was timed.

**Round 12 · 3.0.0 build 54** · [Review](CRUCIBLE_2026-12-17_R12.md). Ruff checks passed. Python passed 131 tests with one skip. Swift passed 9 and 16 tests. Two launch-recovery regressions failed before the change. The damaged-prefix test passed before and after.

**Round 11 · 3.0.0 build 53** · [Review](CRUCIBLE_2026-12-17_R11.md). Ruff checks passed. Python passed 128 tests with one skip. Swift passed 9 and 16 tests. Both paged and unpaged views exposed the damaged row. The next healthy job was assigned and the invalid bytes and stored status stayed unchanged.

**Round 10 · 3.0.0 build 52** · [Review](CRUCIBLE_2026-12-17_R10.md). Ruff and formatting passed. Python passed 126 tests with one skip and Swift passed nine interface and 16 core tests. The two publication regressions failed before the change.

**Round 9 · 3.0.0 build 51** · [Review](CRUCIBLE_2026-12-17_R9.md). Ruff and formatting passed. Python passed 123 tests with one skip and Swift passed nine interface and 16 core tests. The malformed-row regression failed before the change.

**Round 8 · 3.0.0 build 50** · [Review](CRUCIBLE_2026-12-17_R8.md). Ruff and formatting passed. Python reported 122 passed and one skipped. Swift passed 9 UI tests and 16 core tests.

**Round 7 · 3.0.0 build 49** · [Review](CRUCIBLE_2026-12-17_R7.md). Ruff and formatting passed. Python passed 121 tests with one skip. Swift passed 9 interface tests and 16 core tests, including all three injected bridge failures.

**Round 6 · 3.0.0 build 48** · [Review](CRUCIBLE_2026-12-17_R6.md). Ruff and formatting passed. Python passed 121 tests with one skip. The native suites passed 9 and 15 tests. The focused worker termination case passed six times before the full run.

**Round 5 · 3.0.0 build 47** · [Review](CRUCIBLE_2026-12-16_R5.md). Eleven bridge trials covered local queue operations, cancellation, clipping, transcripts and worker cleanup.

Native packaging now checks the main executable before replacing a working copy. See [round 4](CRUCIBLE_2026-12-16_R4.md) for the staging checks and open risks.

**VideoShadows 3.0.0 build 45 · source candidate · December 16, 2026.** [Round 4 evidence](CRUCIBLE_2026-12-16_R4.md). Public distribution remains blocked. No change to existing release downloads. Keep SQLite reader locks intact when the queue watcher or another store opens the same database. The two-process reader lock regression failed first and passed after the fix.

Run `swift scripts/promote.swift --test` to repeat publication checks. The 1,000-swap trial and rejection cases passed.

| Date | Commit | Command | Result |
|---|---|---|---|
| 2026-12-15 | d690d28 (VideoBot 2.7.0, baseline) | `HOME=<tmp> PLAYWRIGHT_BROWSERS_PATH=0 QT_QPA_PLATFORM=offscreen pytest -q` | 85 passed, 1 skipped (Metal test, needs `whisper-cli` + model), 63.7 s |
| 2026-12-15 | d690d28 | `ruff check videobot tests`; `ruff format --check videobot tests run.py` | clean; 29 files formatted |
| 2026-12-15 | 387cd31 (rename only, checked from an index export) | same pytest | 85 passed, 1 skipped |
| 2026-12-15 | 2.8.0 final | `PLAYWRIGHT_BROWSERS_PATH=0 QT_QPA_PLATFORM=offscreen pytest -q` (conftest isolates HOME) | 102 passed, 1 skipped (same Metal test), 46.5 s |
| 2026-12-15 | 2.8.0 | `ruff check videoshadows tests`; `ruff format --check videoshadows tests run.py` | clean |
| 2026-12-15 | 8126424 build | `scripts/package_smoke.py <scratch>/VideoShadows.app` under a temp HOME | passed: packaged GUI, player, clip, transcription (tiny model), browser inspection, native download |
| 2026-12-15 | 8126424 build | frozen app `--smoke-ui` under a temp HOME holding a generated VideoBot library | migrated: 1 file, 77,824 bytes, integrity ok, 5 jobs + Dark theme visible; source SHA-256 unchanged |
| 2026-12-15 | 8126424 build | `scripts/install.sh` with `INSTALL_DIR=<scratch>` | fresh install, reinstall, refuse while running (exit 3), `--force` replace, restore after interrupted install, missing bundle (exit 1): all as designed |
| 2026-12-15 | 8126424 build | `codesign --verify --deep --strict` after `scripts/sign_macos.sh` | valid; Authority "Apple Development: Created via API (3RCC44MNJ5)", TeamIdentifier MJ53Q33F9P. `spctl -a` rejects (expected: not Developer ID/notarized) |

New tests in 2.8.0: `tests/test_migration.py` (17): copy + verify + untouched source, uncheckpointed WAL, existing target never overwritten, nothing to migrate, running VideoBot blocks, corrupt DB fails cleanly, source changing mid-copy fails, temp-HOME first launch incl. preferences and second launch no-op, preference skip switch + guard, preferences never overwrite, env overrides, CLI exit 2 when blocked, legacy agent detect/disable/keep plist, new agent refused while old loaded, legacy staging resume/cleanup, legacy bundle recovery, real `defaults export` of a missing domain (read-only).
| 2026-12-15 | c2fed8b (Stage B baseline) | pytest | 102 passed, 1 skipped, 44.05 s, 0 warnings |
| 2026-12-15 | 3.0.0 | pytest (adds `tests/test_bridge.py`, 15 tests + clip progress) | 117 passed, 1 skipped, 69.6 s (final run; ruff check + format clean) |
| 2026-12-15 | 3.0.0 | `swift test --package-path macos` (warnings as errors) | 23 passed (Core 14: decode, errors, timeouts, cancellation, crash/restart/backoff, stop with a hung engine; UI 9: task events, restart state, filters, URL dedupe, sidebar round trip, selection regression, colour-independent status, rendering) |
| 2026-12-15 | 3.0.0 test build | real app under temp HOME + fixture library, driven by `ax_audit.swift` | inspect 3 URLs, download, Stop (job cancelled, no worker left), library inspector, player play/marks, clip export, transcript search, Settings panes, engine `kill -9` → restarted, ⌘Q → no engine left; AX audit 0 unnamed |
| 2026-12-15 | 3.0.0 | `scripts/install.sh` with `INSTALL_DIR=<scratch>` | fresh, reinstall, wrong bundle ID refused, engine running from the bundle → exit 3, `--force`, and the full no-`--app` build path: all as designed |
