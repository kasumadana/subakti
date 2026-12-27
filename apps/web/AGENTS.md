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
- `features/master-data/` owns real BE-02 authentication, demo 1-click sign-in, versioned master data tables/edits, and audit log reads.
- `features/regions/` owns the Bali coverage explorer and local-only regional manager UI concept.
- `domain/` defines frontend view models and time/format helpers.
- `fixtures/` contains deterministic, explicitly synthetic sample data.
- `services/` separates mock transitions (`mock.ts`), HTTP reads/errors (`http.ts`), local public preview (`public-preview.ts`), weather snapshot decoding (`snapshot.ts`), and real BE-02 clients (`auth.ts`, `master.ts`).
- `styles/` contains shared tokens and global styles. Feature styles use CSS Modules.
- `tests/` contains Vitest domain tests and Playwright browser tests.

## Working conventions

Use TypeScript, two-space indentation and the repository Prettier configuration.
Run `pnpm format` before submitting changes and `pnpm format:check` to verify.
Use Indonesian UI copy with explicit units, WITA timestamps and data provenance.
Use `@cloudflare/kumo` components (wrapped with `KumoProviders` for `LinkProvider` and `TooltipProvider`), CSS Modules + `styles/tokens.css`, and `@phosphor-icons/react`.
Use `Inter Variable` for all UI and headings and `JetBrains Mono Variable` (`tabular-nums`) for operational metrics, timestamps, and IDs.
Keep a border-light daylight hierarchy (`#fcfcfd` canvas, `#ffffff` main surface, `#f6f8fa` side rails, `#eaeef2` single hairlines, Tirta Cerulean `#0c6b78` brand accent), concise Indonesian copy without kicker labels above headings, and purposeful `140ms–220ms` interaction motion respecting `prefers-reduced-motion`.

Keep selected time and feature synchronized across map, list, detail and
timeline. Provide keyboard access and visible focus. Never treat missing data
as zero or capacity percentage as flood probability.

Mock data and transitions must remain clearly labeled. Do not infer real
hydraulic results, access rights or final status in the browser. Integrate real
APIs only after reviewing the agreed schema, versioning and authorization with
the backend and AI owners. Never silently fall back to mock data in real mode.

## Current integration status (simulation vs real API)

The frontend is currently in a **staged transition** from local simulation to real FastAPI integration. Read this before deleting or rewriting mocks:

- **Already wired to real backend (`BE-02` & `BE-03` in `develop`):**
  - `/master-data` (`services/auth.ts`, `services/master.ts`) calls real `/api/v1/auth/login`, `/api/v1/auth/demo`, `/api/v1/auth/me`, `/api/v1/auth/logout`, and `/api/v1/corridors/{id}/master|zones|gates|parcels|economic-clusters|audit-events` with `credentials: "include"` and no silent fallback to mocks.
  - `/status/tukad-badung-gajah-mada`, `/status/tukad-badung` (alias), and `/status/[slug]` (`services/public.ts`) fetch real anonymous `GET /api/v1/public/corridors/{slug}` with `cache: "no-cache"`, no `localStorage`, and no silent fallback to mocks.
  - `services/corridors.ts` and `services/snapshot.ts` provide typed read-only `GET /api/v1/corridors`, `GET /api/v1/corridors/{id}/snapshot` (`schemaVersion: "0.3.0"`), and explicit `POST /api/v1/corridors/{id}/weather/refresh`.
  - `next.config.ts` proxies `/api/*` to `SUBAKTI_API_ORIGIN` (default `http://127.0.0.1:8000`).
- **Still intentionally simulated (do NOT delete prematurely):**
  - `/`, `/bali`, and `/command-center` (`services/mock.ts`, `fixtures/hujan-hulu.ts`, `fixtures/locations.ts`, `features/approval/DemoSession.tsx`) are still simulated while waiting for `BE-04`/`BE-05` (Issue `#9 [T-09]`: `POST /runs`, SSE trace, versioned draft edit/approve, gatekeeper readiness).
  - `services/public-preview.ts` remains only for `publicNetwork` schematic geometry and the isolated local `/command-center` demo preview; `/status/*` no longer reads `localStorage`.
  - `Pengelola wilayah` (`features/regions/`) is a local UI concept only; backend RBAC only supports `COORDINATOR` and `GATEKEEPER`.
- **Staged path to remove simulations (as backend PRs land):**
  1. After **`BE-04`/`BE-05` (Issue `#9 [T-09]`)** merges: replace `services/mock.ts` transitions in `/command-center` with real `POST /api/v1/runs`, SSE trace, versioned draft mutations (`expectedRevision`), and gatekeeper readiness — keeping `fixtures/` strictly for automated tests.
- **Agent guardrails:**
  - Never delete `services/mock.ts` or `fixtures/` before their replacement backend endpoints exist in `develop`.
  - Never silently fall back to mock data when a real API call fails.
  - Preserve the Tirta Kumo Console design system (`@cloudflare/kumo`, `@phosphor-icons/react`, CSS Modules + `styles/tokens.css`, `Inter Variable` / `JetBrains Mono Variable`, Daylight Alabaster `#fcfcfd` / `#ffffff` / `#f6f8fa` + Tirta Cerulean `#0c6b78`, border-light layout, concise copy without kickers or AI-slop gradients).

## Verification

From this directory run `pnpm install --frozen-lockfile`, then
`pnpm format:check`, `pnpm lint`, `pnpm typecheck`, `pnpm test`,
`pnpm build` and `pnpm test:e2e`. Browser tests use Chrome and port 3017.
Review affected screens at desktop, laptop and mobile sizes.
Record unverified behavior and integration assumptions in the handoff.

Keep changes focused. Coordinate changes to shared contracts with the team.
Do not commit, push, merge or deploy without the user's authorization.
