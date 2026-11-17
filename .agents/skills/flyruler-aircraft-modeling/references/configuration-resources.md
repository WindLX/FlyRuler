# Configuration and resource ownership

Use Pydantic for model configuration that parses/validates external values. Use dataclass for ordinary domain results and immutable path containers. Follow the workspace's Python data-object and module conventions rather than giving every container the same framework.

Local config lives beside local physical behavior; aggregate config composes it. Validate physical shapes, finiteness, positivity, inertia symmetry/positive definiteness and resource axis orientation at their owning boundaries. Keep validated structural values immutable, including nested collections where mutation would invalidate derived facts. Do not let users independently edit an inertia matrix and a cached inverse; derive the inverse from its one source of truth.

An aircraft factory explicitly injects common geometry into component configs. A later edit to one component must not silently regenerate another. Compile-time model choices, runtime p values, ModelSettings, CompileOptions/target options and OperationContext have different lifetimes; do not combine them into one aircraft config object.

## Add resources only when needed

Keep aircraft-specific NPZ files in package data and loading/validation in resources.py or a cohesive component loader. Preserve source axes, coefficient signs, units, interpolation/extrapolation and flattening order. Use `fr.resource.interpolator` and current BuildOptions when declaring arrays; do not embed large tables as giant expression literals. Preparation is the place to fix numerical resources, not a repeated simulation-step operation.

Convert MAT/reference data offline. Resource-backed configuration may hold validated data excluded from configuration serialization, as GTM AeroConfig does; serialized configuration is not a replacement for the SDK artifact's model/resource closure. Resolve packaged files with importlib.resources instead of assuming a source checkout.

A minimal model with no lookup tables needs no resources.py or empty data directory. When adding data, verify loading from an installed wheel outside the repository, not just from editable source.

A new standalone repo uses its own uv.lock/environment and a published SDK minimum that actually supports the example interfaces. Do not install separate fr-graph/fr-plot distributions. Workspace membership and local SDK candidate validation are explicit alternatives, not automatic scaffolder side effects.
