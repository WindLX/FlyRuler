set shell := ["bash", "-lc"]

default:
    @just --list

setup:
    CI=true pnpm install

fmt:
    pnpm exec prettier --write --prose-wrap never docs scripts

dev:
    CI=true pnpm docs:dev

build:
    CI=true pnpm docs:build

preview:
    CI=true pnpm docs:preview

check: build

test-links:
    node scripts/check_links.mjs

test-snippets:
    python scripts/run_snippets.py

test: test-links test-snippets build

pre-commit: check test
