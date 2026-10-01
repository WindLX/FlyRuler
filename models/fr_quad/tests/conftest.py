"""Process-wide numerical backend policy for deterministic quad tests."""

from __future__ import annotations

import os

# Configure before pytest imports test modules and their optional JAX backend.
os.environ.setdefault("JAX_PLATFORMS", "cpu")
os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
os.environ.setdefault("JAX_ENABLE_X64", "true")
