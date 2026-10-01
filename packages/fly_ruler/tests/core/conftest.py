"""Process-wide numerical backend policy for the core test suite."""

from __future__ import annotations

import os

# JAX reads these variables during its first import. Setting them in conftest
# keeps ordinary unit tests deterministic and prevents an operation-conformance
# probe from reserving desktop GPU memory. CUDA behavior is tested only by an
# explicitly selected launcher/environment.
os.environ["JAX_PLATFORMS"] = "cpu"
os.environ["XLA_PYTHON_CLIENT_PREALLOCATE"] = "false"
os.environ["JAX_ENABLE_X64"] = "true"
