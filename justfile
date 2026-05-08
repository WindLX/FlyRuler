set shell := ["bash", "-lc"]

bootstrap:
	git submodule update --init --recursive

check: check-core check-std check-plot check-docs

check-core:
	cd packages/fly_ruler_core && just check

check-std:
	cd packages/fly_ruler_std && just check

check-plot:
	cd toolkit/fly_ruler_plot && pnpm lint && pnpm build

check-docs:
	cd fly_ruler_docs && pnpm docs:build
