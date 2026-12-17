# Engine bridge protocol (version 1)

[Round 12](../.ai-learning/CRUCIBLE_2026-12-17_R12.md) · The queue now appears before the app checks a large interrupted download. That download stays Downloading until its files verify, then turns Completed. `hello` no longer hashes interrupted bundles; a background thread verifies them and sends `jobs.changed`. An interrupted job reads Downloading while its bundle is checked. A queue started during that check hashes the bundle again. Claims still scan every damaged row ahead of a healthy one. A damaged row needs removal or restoration.

[Round 11](../.ai-learning/CRUCIBLE_2026-12-17_R11.md) · A damaged queue record appears as an unreadable job. Other downloads remain visible and can start. A damaged row needs removal or restoration. Many unreadable entries can slow assignment. Crash recovery hashing still runs during startup.

[Round 10](../.ai-learning/CRUCIBLE_2026-12-17_R10.md) · A queue process killed after publishing its verified download now reopens as completed, without a second download or leftover partial files. `hello` now adopts that verified bundle while it recovers interrupted jobs. One stored job with malformed JSON still stops the whole queue from loading. Recovery hashes a large interrupted bundle during engine start, which delays the first queue page. A kill before publication still needs a test.

[Round 9](../.ai-learning/CRUCIBLE_2026-12-17_R9.md) · A malformed setting or an unknown duration in one stored job no longer prevents the queue from loading. The queue projection does not repair stored settings. Editing and saving a damaged job may replace invalid values with defaults. Malformed JSON and a process failure during output publication still need tests.

[Round 8](../.ai-learning/CRUCIBLE_2026-12-17_R8.md) · Queue refresh now sends only recognized download settings. A large obsolete option can no longer hide all jobs. Oversized supported fields can still exceed a page. File rename interruption, memory under mutation and spoken Retry feedback remain open.

The native app talks to the Python engine through `videoshadows-engine --bridge` (in the app bundle: `Contents/Resources/engine/videoshadows-engine`; from source: `python -m videoshadows.bridge`). One JSON object per line, UTF-8, on stdin (requests) and stdout (responses and events). Everything else the engine prints goes to stderr.

```json
→ {"v":1,"id":"r7","method":"jobs.retry","params":{"ids":["5f0c…"]}}
← {"v":1,"id":"r7","ok":true,"result":{"count":1}}
← {"v":1,"id":"r8","ok":false,"error":{"code":"invalid","message":"ids must be a list of job identifiers"}}
← {"v":1,"event":"task.event","task":"t3c1…","data":{"type":"progress","percent":42.0,"speed":1048576,"eta":12}}
```

- `id`: 1–80 characters `[A-Za-z0-9_.:-]`, echoed in the response. Requests are handled in order; long work returns a `task` id at once and reports through events.
- Error codes: `invalid` (bad parameters), `unknown_method`, `protocol` (wrong `v`), `not_ready` (send `hello` first), `migration_blocked` (VideoBot library could not be copied; see `hello.migration`), `busy` (queue already running), `not_found`, `failed` (operation refused with a plain message), `internal`.
- Safety: parameters are type-checked; paths must be absolute; URLs are normalised to http(s) without credentials; settings keys are allow-listed; nothing runs through a shell. Every outgoing string passes `public_data()`: URL queries, cookies, `Authorization`/`token`/`password` values are redacted, and `cookie_file`/`cookie_browser` keys are dropped. Discovered candidates keep their real URL inside the engine and are referenced by `ref`. Thumbnails are fetched by the engine (`thumbnail`) so signed URLs never reach the app.
- Lifecycle: the engine prints `engine.started` on launch. Closing stdin, `shutdown`, or SIGTERM cancels running tasks (cancel file, then process-tree termination after 2 s) and exits 0. Worker processes watch their parent pid (`VIDEOSHADOWS_PARENT_PID`) and stop if the bridge dies abruptly.

## Events

| Event | Data |
|---|---|
| `engine.started` | `version`, `protocol` |
| `jobs.changed` | — (the job table changed; call `jobs.list`) |
| `task.started` | `kind` |
| `task.event` | the worker event: `candidate` (with `ref`), `discovery_error`, `job`, `queued`, `progress` (`percent`, `speed`, `eta`, `phase`), `phase`, `log`, `verification`, `relink`, `diagnostics`, `pipeline_result`, `result`, `error` |
| `task.finished` | `kind`, `status` (`completed`, `partial`, `failed`, `cancelled`), `returncode` |
| `log` | `level`, `message` |

## Methods

| Method | Params | Result |
|---|---|---|
| `hello` | `client?` | `protocol`, `engine_version`, `data_dir`, `database`, `ready`, `migration`, `pid`. First call runs the VideoBot → VideoShadows migration unless `--db` was given, then recovers interrupted jobs. Jobs with a published bundle stay `running` until a background check verifies it, followed by `jobs.changed`. |
| `ping`, `shutdown` | — | — |
| `tools.status` | — | `tools` (ffmpeg, ffprobe, deno, node paths), `ready`, `js_runtime`, `tool_path` |
| `diagnostics.run` | — | task (emits `diagnostics`) |
| `jobs.list` | `include_removed?`, `paged?`, `cursor?` | With paging, pass the single-use `next` token as `cursor` with unchanged flags until absent. A fresh paged request supersedes the previous snapshot. Each page holds up to 256 jobs and 4 MiB of job data. Legacy calls return all `jobs[]` (id, status, title, url (redacted), creator, duration, options, project, tags, attempts, error, output, priority, not_before, created, updated, removed, revision) |
| `jobs.add` | `refs[]`, `options` | `ids`, `added`, `existing` |
| `jobs.retry` / `jobs.remove` / `jobs.restore` | `ids[]` | `count` |
| `jobs.organize` | `ids[]`, `priority?` (−100…100), `not_before?` (epoch s) | `count` |
| `jobs.edit` | `id`, `options` | — |
| `jobs.partials` | `ids[]`, `delete?` | `partials[]` (`id`, `path`, `bytes`) |
| `queue.run` | `ids?`, `auth?` | task |
| `queue.quick` | `urls[]`, `options`, `auth?` | task (inspect + queue + download) |
| `inspect` | `urls[]`, `options?`, `auth?` | task (emits `candidate`) |
| `task.cancel` | `task` | `cancelled` |
| `tasks.list` | — | `tasks[]` |
| `library.verify` | `ids[]` | task (emits `verification`) |
| `library.export` | `path` (.json/.csv) | `count`, `path` |
| `library.export_collection` | `ids[]`, `destination` | task |
| `library.relink` | `ids[]`, `root` | task (emits `relink`) |
| `library.import` | `root` | task |
| `media.info` | `id` | `job`, `media` (playable file), `files[]` (name, bytes, sha256, path), `manifest` (provenance, rights notes, chapters), `markers`, `excerpts` |
| `media.clip` | `id`, `start`, `end`, `destination` | task |
| `media.transcribe` | `id`, `model` (tiny/base/small), `allow_download?`, `backend?` (cpu/metal), `model_path?` | task |
| `media.transcript` | `id` | `transcript` (segments, model, language, folder) or null |
| `media.correct_transcript` | `id`, `revision`, `segments[]` | task |
| `media.markers` | `id`, `in`, `out` | — |
| `media.excerpt_save` | `id`, `name`, `start`, `end` | `excerpts[]` |
| `media.excerpts_export` | `id`, `destination` | task |
| `transcripts.search` | `query`, `words?`, `id?` | `results[]` (job_id, ordinal, start, end, text, title, output) |
| `settings.get` / `settings.set` | `keys[]` / `key`, `value` (options, notifications, auto_run, tool_path, metal_model, onboarded, theme) | `values` / — |
| `profiles.list` / `profiles.save` / `profiles.delete` | — / `name`, `options` / `name` | `profiles` |
| `watches.list` / `watches.add` / `watches.remove` | — / `url`, `minutes` (15–10080), `options` / `url` | `watches[]` |
| `backup.create` / `backup.restore` | `path` / `source`, `target` (new file) | `path` |
| `support.export` | `path`, `diagnostics?`, `activity?` | `path` (redacted JSON) |
| `background.status` / `background.set` / `background.disable_legacy` | — / `enabled` / — | `enabled`, `legacy_active`, `label` |
| `thumbnail` | `ref` (candidate ref or job id) | `data` (base64, ≤ 2 MB), `type` |

Tests: `tests/test_bridge.py` (engine side) and `macos/Tests/VideoShadowsCoreTests` (client side).
