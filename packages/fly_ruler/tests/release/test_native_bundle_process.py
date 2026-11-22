"""Bundle 的生产进程先退出，才能在 Windows 删除源 DLL 缓存。"""

import shutil
import subprocess
import sys
from pathlib import Path


def test_bundle_producer_exits_before_source_cache_removal(tmp_path):
    acceptance = Path(__file__).with_name("acceptance.py")
    subprocess.run(
        [
            sys.executable,
            str(acceptance),
            "--work-dir",
            str(tmp_path),
            "--prepare-native-bundle",
        ],
        check=True,
    )
    bundle = tmp_path / "native-bundle"
    bundle = bundle.rename(tmp_path / "relocated")
    cache = tmp_path / "bundle-cache"
    assert cache.is_dir()
    shutil.rmtree(cache)
    assert not cache.exists()
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from fly_ruler_core import artifacts, runtime
import numpy as np, sys

info = artifacts.open(sys.argv[1]).describe()
assert info.target.target == "native" and info.settings.dt == 0.01
m = runtime.bind(sys.argv[1])
y = m.observe_fn(0.0, m.x.build(), m.xd.build(), m.u.build(), m.p.default())
np.testing.assert_allclose(y, [-0.25, 1.0])
""",
            str(bundle),
        ],
        check=True,
    )
