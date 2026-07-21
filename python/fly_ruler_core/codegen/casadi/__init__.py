"""CasADi symbolic-function and second-stage code generation internals.

This package starts *after* :class:`~fly_ruler_core.Compiler` has produced a
CasADi ``CompiledModel``. Its modules follow the lifecycle in execution order:

``functions``
    Gives the backend callables stable CasADi Function names, a dense flat ABI,
    and persistent ``.casadi`` serialization.
``spec``
    Defines the three target-specific public configurations. It deliberately
    has no base config carrying fields that are meaningless for other targets.
``api``
    Checks the CasADi boundary and dispatches; it performs no generation.
``native`` / ``project``
    Each owns one complete target lifecycle. ArtifactStore owns locking,
    checksums and manifests; ``builder`` owns only the external CMake process.

The package does not implement a fourth numerical backend. Native, standalone
C++, and PX4 outputs inherit the operation semantics already fixed by the
CasADi backend artifact.
"""
