"""
线性系统分析、设计与综合工具库。

对标 MATLAB Control System Toolbox 的核心功能。
"""

from .analysis import (
    controllability_matrix,
    dc_gain,
    gramian_controllability,
    gramian_observability,
    is_controllable,
    is_detectable,
    is_observable,
    is_stabilizable,
    is_stable,
    observability_matrix,
    poles,
    stability_margins,
    zeros,
)
from .canonical import (
    controllable_canonical_form,
    observable_canonical_form,
    ss2tf,
    tf2ss,
)
from .design import (
    acker,
    c2d,
    d2c,
    lqr,
    place,
    solve_continuous_are,
    solve_continuous_lyapunov,
    solve_discrete_lyapunov,
)
from .transform import balreal, similarity_transform

__all__ = [
    # Canonical
    "controllable_canonical_form",
    "observable_canonical_form",
    "tf2ss",
    "ss2tf",
    # Analysis
    "controllability_matrix",
    "observability_matrix",
    "is_controllable",
    "is_observable",
    "is_stabilizable",
    "is_detectable",
    "is_stable",
    "poles",
    "zeros",
    "dc_gain",
    "stability_margins",
    "gramian_controllability",
    "gramian_observability",
    # Design
    "lqr",
    "solve_continuous_are",
    "solve_continuous_lyapunov",
    "solve_discrete_lyapunov",
    "acker",
    "place",
    "c2d",
    "d2c",
    # Transform
    "similarity_transform",
    "balreal",
]
