# Changelog

## v0.1.0 — 2026-12-17

Initial release.

- Lists listening TCP ports and bound UDP ports with PID, process and user.
- Uses lsof on macOS and Linux, netstat and tasklist on Windows.
- Sortable columns, live filter and a refresh button.
- Clear in-window messages when the system tools are missing.
- Read-only by design: no process is ever stopped.
