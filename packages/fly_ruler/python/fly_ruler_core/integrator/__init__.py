"""FlyRuler integrator package.

Only Butcher tableaux are retained — codegen inlines them directly.
The runtime integrator classes have been removed (superseded by
code-generating the integration loop in ``_emit_discrete_fn``).
"""

from .tableau import ButcherTableau, get_tableau

__all__ = [
    "ButcherTableau",
    "get_tableau",
]
