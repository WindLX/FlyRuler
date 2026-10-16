"""线性资源仅存原节点，MX 通道循环不会重新变成巨大 SX 直线代码。"""

import re

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.codegen.casadi.resources import build_linear_interpolant


@pytest.mark.parametrize("shape", [(26,), (4, 5, 6)])
def test_original_nodes_not_all_cell_corners(shape, tmp_path):
    n_out = 1000
    grids = [np.linspace(-1, 2, n).tolist() for n in shape]
    values = np.sin(np.arange(np.prod(shape) * n_out) * 0.1).reshape(-1, n_out)
    function = build_linear_interpolant("compact", grids, values.T.tolist())
    assert function.n_nodes() < 100
    generator = ca.CodeGenerator("compact.c")
    generator.add(function)
    generator.generate(str(tmp_path) + "/")
    text = (tmp_path / "compact.c").read_text()
    constants = [
        int(n) for n in re.findall(r"static const casadi_real \w+\[(\d+)\]", text)
    ]
    assert max(constants) == values.size
    # Constants can occupy long lines; executable instruction lines stay bounded.
    bodies = re.findall(r"static int casadi_f\d+\([^)]*\)\s*\{.*?\n}", text, re.DOTALL)
    assert bodies and max(len(body.splitlines()) for body in bodies) < 300


def test_many_output_payload_has_one_load_not_one_per_channel():
    @fr.block
    def Lookup():
        q = fr.input("q", 1)
        table = fr.resource.interpolator("large", [np.arange(26)], np.ones((26, 2000)))
        fr.output("y", table(q))

    @fr.system
    def System():
        q = fr.input("q", 1)
        b = Lookup("table")
        q >> b.q
        fr.export(y=b.y)

    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        System.build("Root"), target=fr.targets.casadi
    )
    source = model.inspect.program_sources["casadi"]
    assert len(source) < 20000
    assert source.count(".reshape((-1, 2000), order='F').T") == 1
