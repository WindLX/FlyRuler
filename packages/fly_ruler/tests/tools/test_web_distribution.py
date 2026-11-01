"""独立安装器已移除，Graph/Plot随Python包提供。"""

import tomllib
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]


def test_no_standalone_installers_or_plot_cli() -> None:
    config = tomllib.loads((PACKAGE / "pyproject.toml").read_text())
    assert set(config["project"]["scripts"]) == {"fr-graph"}
    for tool in ("graph", "plot"):
        assert not (PACKAGE / tool / "scripts/install.sh").exists()
        assert not list((PACKAGE / tool).glob("deno*.jsonc"))
