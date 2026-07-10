"""Generate test Parquet data with the new upstream format including effect columns.

Usage:
  python scripts/generate_test_data.py [output_dir]

Default output_dir: tests/server/test-data
"""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl


def generate(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    steps = 100
    batches = 2
    total = batches * steps
    t = np.arange(steps, dtype=np.float64) * 0.01

    data: dict[str, np.ndarray] = {
        "batch": np.repeat(np.arange(batches, dtype=np.int64), steps),
        "step": np.tile(np.arange(steps, dtype=np.int64), batches),
        "time": np.tile(t, batches),
        "x:Root.ss::position[0]": np.sin(np.arange(total) * 0.1),
        "x:Root.ss::velocity[0]": np.cos(np.arange(total) * 0.1),
        "y:position": np.sin(np.arange(total) * 0.1),
        "y:velocity": np.cos(np.arange(total) * 0.1),
        "u:Root.input_u[0]": np.ones(total),
        "p:Root.ss::A[0]": np.full(total, 0.0),
        "p:Root.ss::A[1]": np.full(total, 1.0),
        "p:Root.ss::B[0]": np.full(total, 0.0),
        "effect:Root.ss::energy": np.sin(np.arange(total) * 0.1) ** 2 * 0.5,
    }

    df = pl.DataFrame(data)
    parquet_path = output_dir / "test_data.parquet"
    df.write_parquet(parquet_path)

    metadata = {
        "timestamp": "2026-06-07T00:00:00",
        "compiled_model": {
            "backend": "NumPyBackend",
            "dt": 0.01,
            "source_code_snippet": "test snippet",
            "n_x": 2,
            "n_u": 1,
            "n_y": 2,
            "execution_order": ["Root.ss"],
        },
        "total_records": total,
        "save_timestamp": "2026-06-07T00:00:01",
        "columns": list(data.keys()),
    }

    meta_path = output_dir / "test_data_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(metadata, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print(f"Wrote {parquet_path} ({len(data)} columns, {total} rows)")
    print(f"Wrote {meta_path}")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("tests/server/test-data")
    generate(out.resolve())
