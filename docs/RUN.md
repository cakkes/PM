# Run Locally With Docker

From the project root:

- Linux: `./scripts/start-linux.sh`
- macOS: `./scripts/start-mac.sh`
- Windows (PowerShell): `.\scripts\start-windows.ps1`

Then open `http://localhost:8000`.

Stop the container:

- Linux: `./scripts/stop-linux.sh`
- macOS: `./scripts/stop-mac.sh`
- Windows (PowerShell): `.\scripts\stop-windows.ps1`

## Playwright E2E

If your environment cannot open a local dev port (for example restricted sandboxes), run tests against an already-running app:

- Start app (Docker): `./scripts/start-linux.sh` (or platform equivalent)
- Run E2E: `PLAYWRIGHT_BASE_URL=http://127.0.0.1:8000 npm --prefix frontend run test:e2e`

If you do not set `PLAYWRIGHT_BASE_URL`, Playwright starts Next dev on `127.0.0.1:3000` as before.
