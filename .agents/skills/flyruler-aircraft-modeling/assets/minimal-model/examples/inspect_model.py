"""Compile and inspect the baseline model layout."""

from __future__ import annotations

from _common import compile_model


def main() -> None:
    model = compile_model()
    print(f"n_x: {model.module.n_x}")
    print("states:")
    for path in model.x.keys:
        print(f"  {path}")
    print("inputs:")
    for path in model.u.keys:
        print(f"  {path}")
    print("outputs:")
    for path in model.y.keys:
        print(f"  {path}")


if __name__ == "__main__":
    main()
