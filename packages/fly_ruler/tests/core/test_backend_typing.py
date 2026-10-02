"""Static typing probes for public backend-to-model generics."""

from __future__ import annotations

from typing import TYPE_CHECKING, assert_type

if TYPE_CHECKING:
    import fly_ruler_core as fr
    from fly_ruler_core.backend_spec import Backend
    from fly_ruler_core.runtime.backend import CasadiArray, JaxArray, NumpyArray
    from fly_ruler_core.runtime.model import CompiledModel

    def _backend_typing_probe(builder: fr.PyIrBuilder) -> None:
        assert_type(fr.backends.numpy, Backend[NumpyArray])
        assert_type(fr.backends.jax, Backend[JaxArray])
        assert_type(fr.backends.casadi, Backend[CasadiArray])

        numpy_model = fr.Compiler(fr.CompilerSpec()).compile(
            builder, target=fr.targets.numpy
        )
        jax_model = fr.Compiler(fr.CompilerSpec()).compile(
            builder, target=fr.targets.jax
        )
        casadi_model = fr.Compiler(fr.CompilerSpec()).compile(
            builder, target=fr.targets.casadi
        )

        assert_type(numpy_model, CompiledModel[NumpyArray])
        assert_type(jax_model, CompiledModel[JaxArray])
        assert_type(casadi_model, CompiledModel[CasadiArray])
