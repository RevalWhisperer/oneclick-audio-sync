# Changelog

## v121 speaker group preview

- Add experimental multi-select reconnect and optional single engine restart. Track group targets by Bluetooth address and verify that all links stay up.

## v121 shortcut picker

- One Desktop shortcuts row with No Delay, Added Delay, and Bluetooth + Restart modes. Existing shortcut actions and filenames are unchanged.

## v121, updated

- Make Remove Delay reversible with per-output backup, Restore Delay controls and desktop shortcuts, and manual recovery for previously cleared values.

## v121

- Combined desktop shortcut uses the current selection with automatic save.
- Added per-output Voicemeeter zero-delay shortcuts and direct action with readback.
- Preserved the Bluetooth reconnect and Voicemeeter restart paths.

## Voicemeeter restart follow-up

- Keep the Remote API session alive briefly after submitting the restart request instead of logging out immediately. The UI still does not claim the restart was confirmed. Bluetooth code is unchanged.

## Voicemeeter controls

- Added standalone engine restart, combined Bluetooth reconnect and engine restart, and desktop shortcut creation.
- Added the RevalWhisperer credit and fixed the Windows build smoke-test environment key.

## Bluetooth 13 compatibility rebuild

- Fixed missing `--type Bluetooth` on the disconnect command in the shared Bluetooth backend.
- Display signed Windows exit codes, preserve helper output locally and stop on explicit argument rejection.
- Added regression tests for the command arguments and failure path. Retained the portable Windows build.

## Portable build preview

- Added a Windows x64 bundled executable build, portable launchers, and a manual GitHub Actions build with a startup smoke test.

## Studio Preview

- Added a branded dashboard plus independent demo and saved-reconnect launchers.
- Added local saved target, explicit forget action and helper fingerprint checking.
- Added optional handoff to the saved stereo delay profile after link reconnection.
- Added copyable, redacted session diagnostics and a hardware acceptance checklist.
- Kept both standalone tools as fallbacks.
