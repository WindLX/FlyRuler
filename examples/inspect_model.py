"""Compile fr_quad and inspect topology, generated code, and vector layout."""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
from _common import PROJECT_ROOT, build_system, compile_model, load_example_config


def _semantic_blocks(schema: dict[str, Any]) -> list[str]:
    raw_blocks = schema.get("blocks", {})
    blocks: list[str] = []
    if isinstance(raw_blocks, dict):
        blocks.extend(
            path
            for path in raw_blocks
            if isinstance(path, str) and "._expr_" not in path and "._expr" not in path
        )
    raw_subsystems = schema.get("subsystems", [])
    if isinstance(raw_subsystems, list):
        for subsystem in raw_subsystems:
            if isinstance(subsystem, dict):
                blocks.extend(_semantic_blocks(subsystem))
    return sorted(blocks)


def main() -> None:
    cfg = load_example_config()
    builder = build_system(cfg)

    json_path = PROJECT_ROOT / "quad_system.json"
    fr.dump_system_to_file(builder, json_path)
    schema = fr.dump_system(builder)
    model = compile_model(cfg, fr.backends.numpy, output_dir=str(PROJECT_ROOT))

    print(f"topology json: {json_path}")
    print(f"generated source: {model.source_path}")
    print(f"layout markdown: {PROJECT_ROOT / 'generated_numpy_layout.md'}")
    print("\nBlocks:")
    for path in _semantic_blocks(schema):
        print(f"  {path}")

    print("\nVector sizes:")
    print(f"  n_x:    {model.module.n_x}")
    print(f"  n_xdot: {model.module.n_xdot}")
    print(f"  n_xd:   {model.module.n_xd}")
    print(f"  n_u:    {model.module.n_u}")
    print(f"  n_p:    {model.module.n_p}")
    print(f"  n_y:    {model.module.n_y}")

    print("\nState paths:")
    for path in model.x.keys:
        print(f"  {path}")
    print("\nInput paths:")
    for path in model.u.keys:
        print(f"  {path}")
    print("\nOutput paths:")
    for path in model.y.keys:
        print(f"  {path}")


if __name__ == "__main__":
    main()
