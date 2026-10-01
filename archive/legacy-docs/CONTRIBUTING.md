# Contributing

## Repository model

This repository is a super-repo. Day-to-day implementation happens inside the component
submodules:

- `packages/fly_ruler_core`
- `packages/fly_ruler_std`
- `toolkit/fly_ruler_plot`
- `fly_ruler_docs`

Always initialize submodules before starting work:

```bash
git submodule update --init --recursive
```

## Recommended workflow

1. Make feature changes in the relevant submodule.
2. Commit and push the submodule change in that component repository.
3. Update the submodule pointer in this super-repo.
4. Run the relevant checks from the component repository or the top-level `justfile`.

## Top-level checks

```bash
just check-core
just check-std
just check-plot
just check-docs
```
