"""固定 4D 表的数值融合 C 原型，与当前可嵌套 AD 的生成 C 对照。

本脚本只探索数值内核收益，不注册 AD 规则，也不提供新的公开插值方法。
在包目录运行 uv run python scripts/benchmark_cubic_kernel.py
--output ../../build/cubic-fused/raw-probe.json；外层用 taskset -c 8 固定核。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import casadi as ca
import numpy as np
from fly_ruler_core.codegen.casadi.resources import _build_cubic_interpolant
from fly_ruler_core.compiler._prepare._interpolation import _prepare_cubic
from numpy.typing import NDArray


def format_constant(name: str, values: NDArray[np.float64]) -> str:
    """生成固定系数常量；只在编译探针时格式化一次。"""
    return (
        "static const casadi_real "
        + name
        + "[] = {"
        + ",".join(format(float(v), ".17g") for v in values.ravel())
        + "};\n"
    )


def main() -> None:
    """用同一组系数构造两个独立 C 函数，排除编译与记录 I/O。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=1000)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("iterations must be positive")
    Path("build/cubic-fused").mkdir(parents=True, exist_ok=True)
    D = 4
    M = 3
    grids = [np.linspace(0, 1, n) ** 1.15 for n in (32, 27, 4, 6)]
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    values = np.stack(
        [
            np.sin(mesh[..., 0] + 2 * mesh[..., 1]) + np.prod(mesh, axis=-1),
            np.sum(mesh**3, axis=-1) + np.prod(mesh, axis=-1),
            1 + np.prod(mesh, axis=-1),
        ],
        axis=-1,
    )
    data = _prepare_cubic(grids, values)

    body = format_constant("coef", data.coefficients)
    for a in range(D):
        body += format_constant("b" + str(a), data.breaks[a]) + format_constant(
            "p" + str(a), data.basis[a]
        )
    body += "int start[4]; casadi_real wb[4][4],g[4][4],h[4][4];\n"
    for a in range(D):
        n = len(data.breaks[a])
        body += f"""{{
  int lo=0, hi={n - 1};
  while (lo+1<hi) {{
    int mid=(lo+hi)/2;
    if (q[{a}]<b{a}[mid]) hi=mid; else lo=mid;
  }}
  start[{a}]=lo;
  casadi_real inv=1/(b{a}[lo+1]-b{a}[lo]);
  casadi_real u=(q[{a}]-b{a}[lo])*inv;
  for (int j=0;j<4;++j) {{
    const casadi_real *p=p{a}+16*lo+4*j;
    wb[{a}][j]=((p[3]*u+p[2])*u+p[1])*u+p[0];
    g[{a}][j]=((3*p[3]*u+2*p[2])*u+p[1])*inv;
    h[{a}][j]=(6*p[3]*u+2*p[2])*inv*inv;
  }}
}}
"""
    body += """
for (int k=0;k<27;++k) out[k]=0;
for (int code=0;code<256;++code) {
  int t=code,ix[4];
  for (int a=3;a>=0;--a) {ix[a]=t%4;t/=4;}
  casadi_real value=1,vdot=0,grad[4]={0},gd[4]={0};
  for (int a=0;a<4;++a) {
    casadi_real b=wb[a][ix[a]],db=g[a][ix[a]],dd=h[a][ix[a]];
    casadi_real old=value,ot=vdot;
    for (int j=0;j<4;++j) {
      casadi_real og=grad[j];
      gd[j]=gd[j]*b+og*db*v[a]+(j==a?ot*db+old*dd*v[a]:0);
      grad[j]=og*b+(j==a?old*db:0);
    }
    vdot=ot*b+old*db*v[a];value=old*b;
  }
  int idx=(((start[0]+ix[0])*27+start[1]+ix[1])*4+start[2]+ix[2])*6;
  idx+=start[3]+ix[3];
  for (int m=0;m<3;++m) {
    casadi_real c=coef[3*idx+m];out[m]+=c*value;
    for (int a=0;a<4;++a) {
      out[3+3*a+m]+=c*grad[a];out[15+3*a+m]+=c*gd[a];
    }
  }
}
"""
    f = ca.Function.jit(
        "raw_jet",
        body,
        ["q", "v"],
        ["out"],
        [ca.Sparsity.dense(4, 1), ca.Sparsity.dense(4, 1)],
        [ca.Sparsity.dense(27, 1)],
        {"jit_options": {"directory": "build/cubic-fused/", "flags": ["-O3"]}},
    )
    q = ca.SX.sym("q", 4)
    v = ca.SX.sym("v", 4)
    ref = _build_cubic_interpolant(
        "reference",
        [[float(node) for node in axis] for axis in data.breaks],
        data.basis,
        data.coefficients,
        [len(g) for g in grids],
        M,
    )(q)
    gain = ca.jacobian(ref, q)
    r = ca.Function(
        "ref_jet",
        [q, v],
        [ca.vertcat(ref, ca.vec(gain), ca.vec(ca.jtimes(gain, q, v)))],
        {
            "jit": True,
            "jit_options": {"directory": "build/cubic-fused/", "flags": ["-O3"]},
        },
    )
    for p in [
        np.arange(4) * 0.1 + 0.31,
        np.array([g[2] for g in grids]),
        np.array([-0.1, 1.1, -0.1, 1.1]),
    ]:
        actual = np.asarray(f(p, [1.0, 2.0, 3.0, 4.0])).ravel()
        expected = np.asarray(r(p, [1.0, 2.0, 3.0, 4.0])).ravel()
        np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=1e-9)
    functions = [r, f]
    query_dm = ca.DM(np.arange(4) * 0.1 + 0.31)
    direction_dm = ca.DM([1, 2, 3, 4])
    for fn in functions:
        for _ in range(10):
            fn(query_dm, direction_dm)
    samples: list[list[float]] = [[], []]
    for group in range(5):
        for index in (0, 1) if group % 2 == 0 else (1, 0):
            t = perf_counter()
            for _ in range(args.iterations):
                functions[index](query_dm, direction_dm)
            samples[index].append((perf_counter() - t) / args.iterations * 1e6)
    res = {
        "ad_registered": False,
        "outputs_verified": True,
        "load": "value_gradient_hessian_direction",
        "current_grouped": {"median_us": median(samples[0]), "samples_us": samples[0]},
        "raw_fused": {"median_us": median(samples[1]), "samples_us": samples[1]},
    }
    print(json.dumps(res), flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(res, indent=2) + "\n")


if __name__ == "__main__":
    main()
