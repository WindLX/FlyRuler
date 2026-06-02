from typing import Any, Generic, Mapping, Protocol, Self, Sequence, TypeAlias, TypeVar

from ...basic import Dimension

# --- System Type ---

# Define a generic type hint for indices/slices
IndexExpr: TypeAlias = int | slice | Sequence[int] | Sequence[bool] | None


class SymbolLike(Protocol):
    """
    Protocol defining the structural typing for mathematical units
    (numpy arrays, casadi SX/MX, jax arrays).
    """

    # 算术运算
    def __add__(self, other: Any, /) -> Self: ...
    def __sub__(self, other: Any, /) -> Self: ...
    def __mul__(self, other: Any, /) -> Self: ...
    def __truediv__(self, other: Any, /) -> Self: ...
    def __matmul__(self, other: Any, /) -> Self: ...

    def __pow__(self, power: Any, /) -> Self: ...
    def __neg__(self) -> Self: ...

    def __radd__(self, other: Any, /) -> Self: ...
    def __rsub__(self, other: Any, /) -> Self: ...
    def __rmul__(self, other: Any, /) -> Self: ...
    def __rtruediv__(self, other: Any, /) -> Self: ...
    def __rmatmul__(self, other: Any, /) -> Self: ...

    # 比较运算
    def __lt__(self, other: Any, /) -> Self: ...
    def __gt__(self, other: Any, /) -> Self: ...
    def __le__(self, other: Any, /) -> Self: ...
    def __ge__(self, other: Any, /) -> Self: ...

    def __getitem__(self, index: IndexExpr, /) -> Self: ...

    @property
    def T(self) -> Self: ...

    @property
    def shape(self) -> Dimension: ...


Symbol = TypeVar("Symbol", bound=SymbolLike)


class SymbolGroup(Generic[Symbol], Mapping[str, Symbol]):
    """
    Defining a mapping from string keys to SymbolLike values.
    """

    def __init__(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> None:
        self._symbols = symbols or {}
        self._symbols.update(kwargs)

    def __getitem__(self, key: str) -> Symbol:
        return self._symbols[key]

    def __setitem__(self, key: str, value: Symbol) -> None:
        self._symbols[key] = value

    def __getattr__(self, name: str) -> Symbol:
        try:
            return self._symbols[name]
        except KeyError as e:
            raise AttributeError(
                f"'SymbolGroup' object has no attribute '{name}'"
            ) from e

    def __setattr__(self, name: str, value: Symbol) -> None:
        if name == "_symbols":
            super().__setattr__(name, value)
        else:
            self._symbols[name] = value

    def __iter__(self) -> Any:  # noqa: ANN401
        return iter(self._symbols)

    def __len__(self) -> int:
        return len(self._symbols)

    def keys(self) -> Any:
        """Return list of all keys in the SymbolGroup."""
        return self._symbols.keys()
