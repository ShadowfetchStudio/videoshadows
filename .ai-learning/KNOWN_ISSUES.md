# Known issues

- `docs/images/desktop.png` still shows the VideoBot-branded 2.7 UI; regenerate with `--smoke-ui` and fixture data.
- Historical docs (`CHANGELOG` entries ≤ 2.7.0, `docs/RELEASE-AUDIT*`, `docs/AUDIT-RESOLUTION-2.3.md`, `docs/releases/`, `docs/EVERYDAY-UPGRADE-PLAN.md`, `docs/IMPLEMENTATION-PLAN.md`, `docs/CAPABILITIES-AND-WORKFLOWS.md`) intentionally keep the VideoBot name and old GitHub links.
- The git remote still points at `ShadowfetchStudio/videobot`; README/CI links point at `ShadowfetchStudio/videoshadows`, which only resolves after the GitHub rename.
- Release builds from CI are ad-hoc signed and not notarized. Local builds can be signed with an Apple Development certificate, which Gatekeeper on other Macs does not trust either.
- `package_smoke.py` needs network access (tiny Whisper model download) and the `say` command.
- Migration is blocked while any VideoBot process runs (detected by process name/command line via psutil). A VideoBot launched from an unusual path with a renamed executable would not be detected; the before/after inventory comparison is the second line of defence.
- The legacy LaunchAgent prompt only appears when the plist exists AND launchd has it loaded; a plist that exists but is unloaded is ignored (it would not run anyway until next login, when it would load again unless disabled). Settings → Background Queue… offers the disable action whenever it is loaded.
- `packaging/windows.iss` is unmaintained and untested (renamed only).
