set shell := ["bash", "-lc"]

default:
    @just --list

bootstrap:
    git submodule update --init --recursive

check-agents:
    python scripts/check_agents.py

check-packages: check-core check-std check-rl check-proto check-px4 check-stick

test-packages: test-core test-std test-rl test-proto test-px4 test-stick

check-models: check-quad check-gtm check-f16 check-evtol

test-models: test-quad test-gtm test-f16 test-evtol

check-toolkit: check-graph check-plot

test-toolkit: test-graph test-plot

check-docs:
    cd fly_ruler_docs && just check

test-docs:
    cd fly_ruler_docs && just test

check: check-agents check-packages check-models check-toolkit check-docs

test: test-packages test-models test-toolkit test-docs

pre-commit: check test

check-core:
    cd packages/fly_ruler_core && just check

test-core:
    cd packages/fly_ruler_core && just test

check-std:
    cd packages/fly_ruler_std && just check

test-std:
    cd packages/fly_ruler_std && just test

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
    cd toolkit/fly_ruler_graph && just check

test-graph:
    cd toolkit/fly_ruler_graph && just test

check-plot:
    cd toolkit/fly_ruler_plot && just check

test-plot:
    cd toolkit/fly_ruler_plot && just test

check-viz-sensitive:
    cd toolkit/fly-ruler-viz && just check

test-viz-sensitive:
    cd toolkit/fly-ruler-viz && just test

build-viz-sensitive:
    cd toolkit/fly-ruler-viz && just build
