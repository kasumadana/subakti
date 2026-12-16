# Subakti frontend

## Scope

This directory owns the Next.js frontend. Read the repository's instructions
and the agreed product/API specifications before changing shared behavior.
Keep backend, agent, solver and database changes with their respective owners.
Do not commit private local documents, credentials or generated output.

## Where to work

- `app/` contains routes and the root layout. Keep routes thin.
- `features/landing/` introduces the interactive map and simulated AI workflow.
- `features/command-center/` composes the workspace and its selection state.
- `features/corridor/` owns the schematic map and its drawing coordinates.
- `features/timeline/` owns time navigation and the chart.
- `features/approval/` owns the decision workbench and confirmation dialogs.
- `domain/` defines frontend view models and time/format helpers.
- `fixtures/` contains deterministic, explicitly synthetic sample data.
- `services/` separates mock transitions, HTTP reads and local public preview.
- `styles/` contains shared tokens and global styles. Feature styles use CSS Modules.
- `tests/` contains Vitest domain tests and Playwright browser tests.

## Working conventions

Use TypeScript, two-space indentation and the repository Prettier configuration.
Run `pnpm format` before submitting changes and `pnpm format:check` to verify.
Use Indonesian UI copy with explicit units, WITA timestamps and data provenance.
Use Atkinson Hyperlegible Next for operational UI and Newsreader for landing
and public location headings. Preserve the map-first Atlas Tata Air composition.

Keep selected time and feature synchronized across map, list, detail and
timeline. Provide keyboard access and visible focus. Never treat missing data
as zero or capacity percentage as flood probability.

Mock data and transitions must remain clearly labeled. Do not infer real
hydraulic results, access rights or final status in the browser. Integrate real
APIs only after reviewing the agreed schema, versioning and authorization with
the backend and AI owners. Never silently fall back to mock data in real mode.

## Verification

From this directory run `pnpm install --frozen-lockfile`, then
`pnpm format:check`, `pnpm lint`, `pnpm typecheck`, `pnpm test`,
`pnpm build` and `pnpm test:e2e`. Browser tests use Chrome and port 3017.
Review affected screens at desktop, laptop and mobile sizes.
Record unverified behavior and integration assumptions in the handoff.

Keep changes focused. Coordinate changes to shared contracts with the team.
Do not commit, push, merge or deploy without the user's authorization.
