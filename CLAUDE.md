# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

`fly_ruler_plot` is a local simulation-result viewer for FlyRuler. It provides a web UI and data API served by a single Deno process, reading Parquet files and visualizing time-series data with ECharts. The compiled binary (`fr-plot`) is a self-extracting single-file CLI — no Node/Deno runtime required on the target machine.

## Commands

### Frontend (Node.js / pnpm)

```bash
pnpm install          # install frontend deps
pnpm dev              # Vite dev server (port 5173, proxies /api → 127.0.0.1:18000)
pnpm build            # type-check (vue-tsc) + vite build → dist/
pnpm lint             # eslint
pnpm lint:fix         # eslint --fix
pnpm format           # prettier --write
pnpm format:check     # prettier --check
```

### Backend (Deno)

```bash
deno task dev serve --data-dir /path/to/results   # run server from source (dev mode)
deno task test                                     # deno test tests/
deno task compile                                  # compile Linux binary → bin/fr-plot
deno task compile:windows                          # compile Windows binary → bin/fr-plot.exe
```

A single test file:

```bash
deno test --allow-read --allow-write --allow-env --allow-net --allow-ffi tests/server/cache_test.ts
```

### Full dev workflow (two terminals)

```bash
# Terminal 1: Deno API backend
deno task dev serve --data-dir /path/to/results

# Terminal 2: Vite frontend (HMR, proxies /api → backend)
pnpm dev
```

Open `http://localhost:5173`.

### Production build

```bash
pnpm build               # build frontend → dist/
deno task compile        # compile self-extracting binary → bin/fr-plot
./bin/fr-plot serve --data-dir /path/to/results
```

## Architecture

### Runtime split

| Layer | Runtime | Key libraries |
|-------|---------|---------------|
| Backend | Deno | Hono, DuckDB Node API, Cliffy, Zod, `@std/path` |
| Frontend | Node/Vite → browser | Vue 3, Pinia, ECharts, Tailwind CSS 4, vue-i18n |

The Deno server also serves the **SPA** — it reads files from `dist/` and falls back to `index.html` for client-side routing. At compile time, `dist/` is embedded into the binary via `--include dist/`.

### Entry point

- **CLI**: `server/cli.ts` — Cliffy command tree (`fr-plot serve`, `fr-plot cache clear`)
- **HTTP app**: `server/app.ts` — `createPlotApplication()` builds a Hono app with API routes + static file serving + SSE endpoint
- **Frontend bootstrap**: `src/main.ts` — creates Vue app, installs Pinia + i18n, mounts `App.vue`
- **Root component**: `src/App.vue` renders `<AppShell />`

### Backend modules

| File | Responsibility |
|------|---------------|
| `server/cli.ts` | CLI definition, server lifecycle, file watcher (`.parquet` changes → SSE broadcast) |
| `server/app.ts` | Hono app factory: API routes, static file serving, SPA fallback, SSE, error handler |
| `server/data.ts` | DuckDB queries: list files, get structure, query data with downsampling, series query with batching |
| `server/workspace.ts` | Workspace persistence: load/save JSON snapshots keyed by SHA-1 of data dir path, migration from old `.runtime/` location |
| `server/cache.ts` | Platform cache dir (`~/.cache/fr-plot/` on Linux), cache clearing |

### Frontend store architecture

Four Pinia stores with a `hydrateWorkspace` pattern on each:

| Store | Owns |
|-------|------|
| `catalogStore` | Parquet file list, loaded source structures, active source, batch selection |
| `chartStore` | Chart grid (models, layout, curve styles), selection state, sync toggle |
| `seriesStore` | Curve data registry, basket (compare panel), curve data cache with dedup, fetching with pending-load dedup |
| `uiStore` | Theme, panel toggles, dialog/toast state |

Workspace persistence (`useWorkspacePersistence`) deep-watches all stores and debounces saves (180ms) to `PUT /api/workspace`. Hydration flows: `ui → chart → series → catalog` (series hydrate receives chart curve keys for preloading).

### Key data contracts

- **CurveKey format**: `"{sourceId}::{batch}::{column}"` — the universal identifier for a curve
- **Variable tree**: parsed from Parquet column names via `category:name[index]` convention (see `buildVariableTree` in `server/data.ts`)
- **Series dedup**: `ensureCurveData` groups selections by `(sourceId, batch)` before querying, sharing one DuckDB query per batch
- **Downsampling**: `queryData` uses `row_number() % step` when `total_rows > maxPoints`, always keeping the last row

### Real-time sync

- **SSE endpoint** `GET /api/events` — clients receive `catalogChanged` events
- **File watcher** in `cli.ts` watches data dir for `.parquet` create/delete/modify, debounces 300ms, then broadcasts via SSE
- **Frontend** `useCatalogSync` composable: auto-reconnects with exponential backoff (1s → 30s max)

### Compilation

`deno compile --include dist/ --self-extracting` embeds the frontend build into the binary. The server resolves `dist/` relative to `import.meta.dirname` at runtime, falling back to `rootDir/dist` for development.

## Key conventions

- **TypeScript strict mode** with `erasableSyntaxOnly` (no enums, no parameter properties)
- **`_` prefix** for unused variables (enforced by eslint)
- **Zod** for all API request validation on the backend
- **Path alias** `@/` → `src/` in frontend (configured in both Vite and tsconfig)
- **i18n**: `zh-CN` (default) and `en-US`, persisted to `localStorage` key `fr-plot-locale`
- **Tests**: Deno native test runner (`Deno.test` + `@std/assert`), located in `tests/server/`
- **Formatting**: Prettier with Tailwind CSS plugin; ESLint flat config with `vue-eslint-parser`
- **VS Code**: Deno enabled only for `server/` directory; Prettier as default formatter; ESLint auto-fix on save
