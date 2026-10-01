set shell := ["bash", "-lc"]

default:
    @just --list

setup:
    pnpm install

fmt:
    pnpm format
    deno fmt server tests

check:
    pnpm format:check
    pnpm lint
    pnpm exec vue-tsc -b
    deno fmt --check server tests
    deno lint server tests
    deno check server/cli.ts

test:
    pnpm test:unit
    deno task test

build:
    pnpm build
    deno task compile

dev-server *ARGS:
    deno task dev {{ARGS}}

dev-web:
    pnpm dev

pre-commit: check test build
