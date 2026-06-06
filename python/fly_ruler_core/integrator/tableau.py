"""Butcher tableaux for explicit Runge-Kutta methods.

Each tableau is pre-computed with sparse weight maps so the RK iteration
loop contains no ``if a_ij != 0.0`` branches — every stage simply iterates
its non-zero predecessors.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Type: per-stage list of (j, w) pairs for non-zero a_ij
_ActiveWeights = tuple[tuple[tuple[int, float], ...], ...]
_ActiveB = tuple[tuple[int, float], ...]


def _sparsify_a(
    a: tuple[tuple[float, ...], ...],
) -> _ActiveWeights:
    """Pre-compute ``[(j, a_ij) for each stage where a_ij != 0]``."""
    return tuple(tuple((j, w) for j, w in enumerate(row) if w != 0.0) for row in a)


def _sparsify_b(b: tuple[float, ...]) -> _ActiveB:
    """Pre-compute ``[(j, b_j) where b_j != 0]``."""
    return tuple((j, w) for j, w in enumerate(b) if w != 0.0)


@dataclass(frozen=True)
class ButcherTableau:
    """Explicit Runge-Kutta method in Butcher tableau form.

    Attributes
    ----------
    name:
        Human-readable method name (e.g. ``"RK4"``).
    order:
        Global order of accuracy.
    c:
        Stage time-points (length *s*).
    a:
        Lower-triangular coefficient matrix (*s* × *s*).
    b:
        Output weights (length *s*).
    active_weights:
        Per-stage sparse maps of ``(j, a_ij)`` for non-zero entries.
        Stage *i* only iterates its active predecessors.
    active_b:
        Sparse map of ``(j, b_j)`` for non-zero output weights.
    """

    name: str
    order: int
    c: tuple[float, ...]
    a: tuple[tuple[float, ...], ...]
    b: tuple[float, ...]

    active_weights: _ActiveWeights = field(init=False)
    active_b: _ActiveB = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "active_weights", _sparsify_a(self.a))
        object.__setattr__(self, "active_b", _sparsify_b(self.b))

    @property
    def stages(self) -> int:
        """Number of function evaluations per step."""
        return len(self.c)


# =========================================================================
# Registered tableaux
# =========================================================================

_TABLEAUX: dict[str, ButcherTableau] = {}


def _register(t: ButcherTableau) -> ButcherTableau:
    _TABLEAUX[t.name.lower().replace(" ", "_")] = t
    return t


EULER = _register(
    ButcherTableau(
        name="Euler",
        order=1,
        c=(0.0,),
        a=((),),
        b=(1.0,),
    )
)

MIDPOINT = _register(
    ButcherTableau(
        name="Midpoint",
        order=2,
        c=(0.0, 0.5),
        a=((), (0.5,)),
        b=(0.0, 1.0),
    )
)

HEUN = _register(
    ButcherTableau(
        name="Heun",
        order=2,
        c=(0.0, 1.0),
        a=((), (1.0,)),
        b=(0.5, 0.5),
    )
)

BOGACKI_SHAMPINE = _register(
    ButcherTableau(
        name="Bogacki-Shampine",
        order=3,
        c=(0.0, 0.5, 0.75, 1.0),
        a=(
            (),
            (0.5,),
            (0.0, 0.75),
            (2.0 / 9.0, 1.0 / 3.0, 4.0 / 9.0),
        ),
        b=(2.0 / 9.0, 1.0 / 3.0, 4.0 / 9.0, 0.0),
    )
)

RK4 = _register(
    ButcherTableau(
        name="RK4",
        order=4,
        c=(0.0, 0.5, 0.5, 1.0),
        a=((), (0.5,), (0.0, 0.5), (0.0, 0.0, 1.0)),
        b=(1.0 / 6.0, 1.0 / 3.0, 1.0 / 3.0, 1.0 / 6.0),
    )
)

DORMAND_PRINCE_5 = _register(
    ButcherTableau(
        name="Dormand-Prince 5",
        order=5,
        c=(0.0, 1.0 / 5.0, 3.0 / 10.0, 4.0 / 5.0, 8.0 / 9.0, 1.0, 1.0),
        a=(
            (),
            (1.0 / 5.0,),
            (3.0 / 40.0, 9.0 / 40.0),
            (44.0 / 45.0, -56.0 / 15.0, 32.0 / 9.0),
            (
                19372.0 / 6561.0,
                -25360.0 / 2187.0,
                64448.0 / 6561.0,
                -212.0 / 729.0,
            ),
            (
                9017.0 / 3168.0,
                -355.0 / 33.0,
                46732.0 / 5247.0,
                49.0 / 176.0,
                -5103.0 / 18656.0,
            ),
            (
                35.0 / 384.0,
                0.0,
                500.0 / 1113.0,
                125.0 / 192.0,
                -2187.0 / 6784.0,
                11.0 / 84.0,
            ),
        ),
        b=(
            35.0 / 384.0,
            0.0,
            500.0 / 1113.0,
            125.0 / 192.0,
            -2187.0 / 6784.0,
            11.0 / 84.0,
            0.0,
        ),
    )
)

DORMAND_PRINCE_8 = _register(
    ButcherTableau(
        name="Dormand-Prince 8",
        order=8,
        c=(
            0.0,
            0.05260015195876773,
            0.0789002279381516,
            0.1183503419072274,
            0.2816496580927726,
            1.0 / 3.0,
            0.25,
            0.3076923076923077,
            0.6512820512820513,
            0.6,
            0.8571428571428571,
            1.0,
        ),
        a=(
            (),
            (0.05260015195876773,),
            (0.0197250569845379, 0.0591751709536137),
            (0.02958758547680685, 0.0, 0.08876275643042054),
            (0.2413651341592667, 0.0, -0.8845494793282861, 0.924834003261792),
            (1.0 / 27.0, 0.0, 0.0, 0.17082860872947386, 0.12546768756682242),
            (
                0.037109375,
                0.0,
                0.0,
                0.17025221101954405,
                0.06021653898045596,
                -0.017578125,
            ),
            (
                0.03709200011850479,
                0.0,
                0.0,
                0.17038392571223998,
                0.10726203044637328,
                -0.015319437748624402,
                0.008273789163814023,
            ),
            (
                0.6241109587160757,
                0.0,
                0.0,
                -3.3608926294469414,
                -0.868219346841726,
                27.59209969944671,
                20.154067550477894,
                -43.48988418106996,
            ),
            (
                0.47766253643826434,
                0.0,
                0.0,
                -2.4881146199716677,
                -0.590290826836843,
                21.230051448181193,
                15.279233632882423,
                -33.28821096898486,
                -0.020331201708508627,
            ),
            (
                -0.9371424300859873,
                0.0,
                0.0,
                5.186372428844064,
                1.0914373489967295,
                -8.149787010746927,
                -18.52006565999696,
                22.739487099350505,
                2.4936055526796523,
                -3.0467644718982196,
            ),
            (
                2.273310147516538,
                0.0,
                0.0,
                -10.53449546673725,
                -2.0008720582248625,
                -17.9589318631188,
                27.94888452941996,
                -2.8589982771350235,
                -8.87285693353063,
                12.360567175794303,
                0.6433927460157636,
            ),
        ),
        b=(
            0.054293734116568765,
            0.0,
            0.0,
            0.0,
            0.0,
            4.450312892752409,
            1.8915178993145003,
            -5.801203960010585,
            0.3111643669578199,
            -0.1521609496625161,
            0.20136540080403034,
            0.04471061572777259,
        ),
    )
)

# Pre-built alias map for factory lookup
ALIASES: dict[str, str] = {
    # Euler
    "ode1": "euler",
    # Midpoint
    "midpoint": "midpoint",
    # Heun
    "ode2": "heun",
    # Bogacki-Shampine
    "bogacki_shampine": "bogacki-shampine",
    "ode3": "bogacki-shampine",
    # RK4
    "rk4": "rk4",
    "ode4": "rk4",
    # Dormand-Prince 5
    "dormand_prince5": "dormand-prince_5",
    "dopri5": "dormand-prince_5",
    "ode5": "dormand-prince_5",
    # Dormand-Prince 8
    "dormand_prince8": "dormand-prince_8",
    "dop853": "dormand-prince_8",
    "ode8": "dormand-prince_8",
}


def get_tableau(method: str) -> ButcherTableau | None:
    """Look up a Butcher tableau by name or alias.

    Returns ``None`` when *method* is not found.
    """
    method = method.lower()
    key = ALIASES.get(method, method)
    return _TABLEAUX.get(key)
