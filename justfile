set shell := ["bash", "-lc"]

# 检查沿用已安装环境，避免分组运行时移除其他组件或检查工具。
export UV_NO_SYNC := "1"

default:
    @just --list

bootstrap:
    git submodule update --init --recursive

setup:
    uv sync --locked --group dev

setup-jax:
    uv sync --locked --group dev --extra jax

setup-dev:
    uv sync --locked --group dev --all-packages --extra jax

build-tools:
    cd packages/fly_ruler && just build-tools

build:
    cd packages/fly_ruler && just build-wheel

test-docs-sample:
    .venv/bin/python docs/scripts/run_snippets.py

check-packages: check-core check-std check-rl check-proto check-px4 check-stick

test-packages: test-core test-std test-rl test-proto test-px4 test-stick

check-models: check-quad check-gtm check-f16 check-evtol

test-models: test-quad test-gtm test-f16 test-evtol

check-toolkit: check-graph check-plot

test-toolkit: test-graph test-plot

check-docs:
    cd docs && just check

test-docs:
    cd docs && just test

check: check-packages check-models check-toolkit check-docs

test: test-packages test-models test-toolkit test-docs

pre-commit: check test

check-core:
    cd packages/fly_ruler && just check-rust && just check-python-core

test-core:
    cd packages/fly_ruler && just test-rust && just test-python-core

check-std:
    cd packages/fly_ruler && just check-python-std

test-std:
    cd packages/fly_ruler && just test-python-std

check-rl:
    cd packages/fly_ruler_rl && just check

test-rl:
    cd packages/fly_ruler_rl && just test

check-proto:
    cd packages/fly_ruler_proto && just check

test-proto:
    cd packages/fly_ruler_proto && just test

check-px4:
    cd packages/fly_ruler_px4 && just check

test-px4:
    cd packages/fly_ruler_px4 && just test

check-stick:
    cd packages/fly_stick && just check

test-stick:
    cd packages/fly_stick && just test

check-quad:
    cd models/fr_quad && just check

test-quad:
    cd models/fr_quad && just test

check-gtm:
    cd models/fr_gtm && just check

test-gtm:
    cd models/fr_gtm && just test

check-f16:
    cd models/fr_f16 && just check

test-f16:
    cd models/fr_f16 && just test

check-evtol:
    cd models/fr_evtol && just check

test-evtol:
    cd models/fr_evtol && just test

check-graph:
    cd packages/fly_ruler/graph && just check

test-graph:
    cd packages/fly_ruler/graph && just test

check-plot:
    cd packages/fly_ruler/plot && just check

test-plot:
    cd packages/fly_ruler/plot && just test

check-viz-sensitive:
    cd toolkit/fly-ruler-viz && just check

test-viz-sensitive:
    cd toolkit/fly-ruler-viz && just test

build-viz-sensitive:
    cd toolkit/fly-ruler-viz && just build

verify-wheel wheel:
    uv run --no-project --python 3.12 python packages/fly_ruler/tests/release/verify_wheel.py {{quote(wheel)}}
