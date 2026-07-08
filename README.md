# FlyRuler Super-Repo

FlyRuler is a flight dynamics modeling and simulation toolchain. This repository is the
integration super-repo that assembles the main component repositories as git
submodules.

## Components

- `packages/fly_ruler_core`: core topology, compiler, Rust/Python runtime bindings
- `packages/fly_ruler_std`: standard library, backends, integrators, recorder, examples
- `packages/fly_ruler_rl`: stateless reinforcement-learning environments
- `toolkit/fly_ruler_plot`: Node/Vue local plotting and analysis workbench
- `fly_ruler_docs`: VitePress documentation site

## Clone and bootstrap

```bash
git clone <super-repo-url>
cd FlyRuler
git submodule update --init --recursive
```

## Development

### Python stack

```bash
uv sync
```

The top-level `pyproject.toml` wires `fly_ruler_core`, `fly_ruler_std`, and
`fly_ruler_rl` as editable path dependencies for integrated development.

### Plot tool

```bash
cd toolkit/fly_ruler_plot
pnpm install
pnpm build
```

### Docs

```bash
cd fly_ruler_docs
pnpm install
pnpm docs:build
```

## Common commands

Use the top-level `justfile` for cross-repository checks:

```bash
just bootstrap
just check
```
