# Kanban Studio

## Local Frontend Dev

```bash
npm install
npm run dev
```

## Tests (Frontend)

```bash
npm run test:unit
npm run test:e2e
```

## Full Stack Run

Use the root-level scripts so FastAPI + built Next.js run together in Docker:

- Linux: `./scripts/start-linux.sh`
- macOS: `./scripts/start-mac.sh`
- Windows: `.\scripts\start-windows.ps1`

Then open `http://localhost:8000`.
