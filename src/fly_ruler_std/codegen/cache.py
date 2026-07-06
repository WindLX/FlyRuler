"""
Cache management for compiled native modules.

Avoids re-compiling identical models by content-addressable storage of
the generated C code and build artifacts.
"""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import sys
from pathlib import Path

import pybind11

from .config import CodegenConfig

_NATIVE_DIR = Path(__file__).resolve().parent / "native"


def compute_cache_key(c_code: str, config: CodegenConfig) -> str:
    """Compute a content-addressable cache key.

    The key covers generated C, wrapper/build templates, configuration,
    Python ABI, platform, and pybind11 version.
    """
    config_json = json.dumps(
        {
            "vectorize": config.vectorize,
            "batch_size": config.batch_size,
            "num_threads": config.num_threads,
            "build_type": config.build_type,
            "python_abi": sys.implementation.cache_tag,
            "platform": platform.system(),
            "machine": platform.machine(),
            "pybind11": pybind11.__version__,
        },
        sort_keys=True,
    )
    wrapper = (_NATIVE_DIR / "wrapper.cpp.in").read_text(encoding="utf-8")
    cmake = (_NATIVE_DIR / "CMakeLists.txt.in").read_text(encoding="utf-8")
    payload = (c_code + wrapper + cmake + config_json).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def get_cached_module(
    cache_key: str,
    cache_dir: Path,
) -> tuple[Path, str] | None:
    """Return the path to a cached module and its registered name if it exists.

    Args:
        cache_key: The key produced by :func:`compute_cache_key`.
        cache_dir: Cache directory (usually ``config.cache_dir_path``).

    Returns:
        Tuple of (path to ``.so`` / ``.pyd``, module_name) or ``None`` if not cached.
    """
    module_dir = cache_dir / cache_key

    if not module_dir.exists():
        return None

    name_file = module_dir / "module_name.txt"
    if not name_file.exists():
        return None
    module_name = name_file.read_text(encoding="utf-8").strip()

    candidates = sorted(module_dir.glob("_fly_ruler_native_*.so"))
    if not candidates:
        candidates = sorted(module_dir.glob("_fly_ruler_native_*.pyd"))
    if not candidates:
        return None

    return candidates[-1], module_name


def save_build_artifacts(
    cache_key: str,
    module_path: Path,
    cache_dir: Path,
    module_name: str = "",
) -> Path:
    """Copy a freshly-built module into the cache directory.

    Args:
        cache_key: Cache key for the build.
        module_path: Path to the compiled shared library.
        cache_dir: Cache directory (usually ``config.cache_dir_path``).
        module_name: Name registered in the compiled extension (stored for later reload)

    Returns:
        Path where the module was stored inside the cache.
    """
    dest_dir = cache_dir / cache_key
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / module_path.name
    shutil.copy2(module_path, dest_path)
    if module_name:
        (dest_dir / "module_name.txt").write_text(module_name, encoding="utf-8")
    return dest_path
