"""Python module code generation — backend-agnostic module structure.

Provides ``PythonModuleCodeGen``, the concrete template-method base used by
all Python-source code-generation backends. It owns the shared module structure
(unpack/pack, block functions, system-level orchestration) and delegates
backend-specific details to subclasses via hooks.

Subclasses only need to override:
  - Expression lowering (``lower_expr()``)
  - Backend identifiers (``name``, ``_alias``, ``_import``)
  - Resource initialization (``_emit_resource_init()``)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, cast

from .._core import (
    PyBlockContext,
    PyCompiledPlan,
    PyRouting,
    PyVectorLayout,
)
from ..artifacts import (
    ConstrainFn,
    DefaultPFn,
    DiscreteFn,
    GeneratedModule,
    ResourceMap,
    StepFn,
)
from ..basic import SO3Integrator
from ..payloads import collect_payload_arrays, payload_expr, write_payload_npz
from .backend import CodeGenBackend
from .resources import (
    resource_map_from_plan,
    resource_template_context,
    sanitize_identifier,
)
from .templates import render

# Type alias for the line-emitter callback used by _emit_* methods.
_Emitter = Callable[[str], None]
_TemplateItem = dict[str, object]


class PythonModuleCodeGen(CodeGenBackend):
    """Base class with shared Python module code generation logic.

    All ``_emit_*`` methods produce backend-agnostic Python code structure.
    Backend-specific tokens (``np.zeros``, ``np.asarray``, etc.) are
    obtained via hook methods that subclasses override.

    To create a new backend, subclass this and implement:
      - ``name`` property
      - ``_alias`` property
      - ``_import`` property
      - ``lower_expr()`` — expression lowering
      - ``_emit_resource_init()`` — resource bootstrap code
      - ``_literal_py()`` — MUST override (no default)
      - optionally: ``_zeros()``, ``_ones()``, ``_vector()``, ``_matrix()``,
        ``_scalar()``, ``_flatten()``, ``_reshape()``, ``_asarray()``,
        ``_concatenate()``, ``_header()`` if the defaults don't fit
    """

    # =========================================================================
    # Backend hooks — subclasses MUST override these
    # =========================================================================

    @property
    def _alias(self) -> str:
        """Module alias used in generated code, e.g. ``'np'``, ``'ca'``, ``'jnp'``."""
        raise NotImplementedError("Subclass must define _alias")

    @property
    def _import(self) -> str:
        """Import statement for the generated module, e.g. ``'import numpy as np'``."""
        raise NotImplementedError("Subclass must define _import")

    def _emit_resource_init(
        self, w: _Emitter, resource_map: ResourceMap | None
    ) -> None:
        """Emit static resource functions using a Jinja2 template."""
        resources = resource_template_context(resource_map, backend_name=self.name)
        src = render(
            "resource_init.jinja2",
            backend_type=self._resource_init_backend_type,
            backend_module=self._resource_init_backend_module,
            local_alias=self._alias,
            resources=resources,
        )
        w(src)
        w("")

    @property
    def _resource_init_backend_type(self) -> str:
        """Backend type for resource_init template.

        One of ``"numpy"``, ``"casadi"``, or ``"jax"``.
        """
        return self.name

    @property
    def _resource_init_backend_module(self) -> str:
        """Full Python module used inside the resource init function.

        e.g. ``"numpy"`` for NumPy, ``"casadi"`` for CasADi, ``"jax.numpy"`` for JAX.
        """
        if self.name == "casadi":
            return "casadi"
        return "numpy"  # NumPy and JAX use numpy/jax.numpy

    @property
    def _resource_init_local_alias(self) -> str:
        """Local import alias used inside the resource init function.

        e.g. ``"_np"`` for NumPy, ``"_ca"`` for CasADi, ``"_jnp"`` for JAX.
        """
        if self.name == "casadi":
            return "_ca"
        return "_np"  # NumPy and JAX share the same structure

    def _literal_py(self, value: object) -> str:
        """Convert a Python value to a backend-specific literal expression.

        MUST be overridden by subclasses.  Called for param defaults and
        literal nodes in expressions.  Example return values:

        * NumPy:  ``np.array([1.0])``
        * CasADi: ``ca.SX(1.0)``
        * JAX:    ``jnp.array([1.0])``
        """
        raise NotImplementedError(f"Backend '{self.name}' must implement _literal_py()")

    # =========================================================================
    # Backend hooks — subclasses MAY override these (sensible defaults)
    # =========================================================================

    def _header(self) -> str:
        """Header docstring for the generated module."""
        return f'"""Auto-generated by FlyRuler CodeGen ({self.name} backend)."""'

    def _emit_extra_imports(self, w: _Emitter) -> None:
        """Emit additional imports beyond the primary backend import.

        Subclasses override this to add imports like ``import jax.lax``.
        Default: no extra imports.
        """

    # =========================================================================
    # Backend function-name hooks — subclasses MAY override for API differences
    # =========================================================================

    @property
    def _norm_fn(self) -> str:
        """Norm function name, e.g. ``"linalg.norm"`` (NumPy/JAX).

        CasADi overrides to ``"norm_2"``.
        """
        return "linalg.norm"

    @property
    def _array_fn(self) -> str:
        """Array-creation function, e.g. ``"array"`` (NumPy/JAX).

        CasADi overrides to ``"vertcat"``.
        """
        return "array"

    def _array_from_scalars(self, items: list[str]) -> str:
        """Emit a backend vector expression from scalar expressions."""
        return f"{self._alias}.{self._array_fn}([{', '.join(items)}])"

    @property
    def _concat_fn(self) -> str:
        """Concatenation function, e.g. ``"concatenate"``.

        CasADi overrides to ``"vertcat"``.
        """
        return "concatenate"

    @property
    def _where_fn(self) -> str:
        """Conditional function, e.g. ``"where"`` (NumPy/JAX).

        CasADi overrides to ``"if_else"``.
        """
        return "where"

    @property
    def _cross_fn(self) -> str:
        """Cross-product function, ``"cross"`` on all backends."""
        return "cross"

    @property
    def _sin_fn(self) -> str:
        return "sin"

    @property
    def _cos_fn(self) -> str:
        return "cos"

    def _zeros(self, shape: str) -> str:
        """Emit a zeros-creation expression, e.g. ``'np.zeros((3,))'``."""
        return f"{self._alias}.zeros({shape})"

    def _asarray(self, expr: str) -> str:
        """Emit an array-conversion expression, e.g. ``'np.asarray(data[\\'x\\'])'``."""
        return f"{self._alias}.asarray({expr})"

    def _asarray_reshape_minus_one(self, expr: str) -> str:
        """Emit ``.reshape(-1)`` on an asarray expression."""
        return f"{self._alias}.asarray({expr}).reshape(-1)"

    def _flatten_known_size(self, expr: str, size: int) -> str:
        """Emit a flat-vector expression when the flattened size is known."""
        return self._asarray_reshape_minus_one(expr)

    def _concatenate(self, parts: str, axis: int = 0) -> str:
        """Emit a concatenation expression, e.g. ``'np.concatenate(parts, axis=0)'``."""
        return f"{self._alias}.concatenate({parts}, axis={axis})"

    def _ones(self, shape: str) -> str:
        """Emit a ones-creation expression, e.g. ``'np.ones((3,))'``."""
        return f"{self._alias}.ones({shape})"

    def _vector(self, expr: str) -> str:
        """Emit a vector-creation expression (1-D array).

        e.g. ``'np.asarray(data).flatten()'`` or ``'ca.vertcat(*data)'``.
        """
        return f"{self._alias}.asarray({expr}).flatten()"

    def _matrix(self, expr: str) -> str:
        """Emit a matrix-creation expression (2-D array).

        e.g. ``'np.asarray(data)'`` or ``'ca.vertcat(*[...])'``.
        """
        return f"{self._alias}.asarray({expr})"

    def _scalar(self, value: str) -> str:
        """Emit a scalar-creation expression.

        Returns a bare Python literal (e.g. ``"1.0"``) instead of
        ``np.array([1.0])`` — 0-d values stack into 1-D rows correctly.
        """
        return value

    def _flatten(self, expr: str) -> str:
        """Emit a flatten expression, e.g. ``'np.asarray(x).flatten()'``."""
        return f"{self._alias}.asarray({expr}).flatten()"

    def _reshape(self, expr: str, shape: str) -> str:
        """Emit a reshape expression.

        e.g. ``'np.reshape(x, (2, 3))'`` or ``'ca.reshape(x, 2, 3)'``.
        """
        return f"{self._alias}.reshape({expr}, {shape})"

    # =========================================================================
    # Template method: generate() & generate_source()
    # =========================================================================

    def generate_source(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
        output_dir: str | None = None,
    ) -> str:
        """Generate the complete Python source code (no exec).

        Returns the source text only — useful for tests that inspect
        generated code without needing the target library installed.

        If *output_dir* is provided, the source is also written to
        ``<output_dir>/<plan_name>_<backend>.py`` for user inspection.
        """

        if so3_integrator not in ("rkmk", "projected"):
            raise ValueError(
                f"so3_integrator must be 'rkmk' or 'projected', got {so3_integrator!r}."
            )

        resource_map = (
            resource_map_from_plan(plan) if resource_map is None else dict(resource_map)
        )

        contexts: list[PyBlockContext] = plan.contexts
        layout = plan.layout
        routing = plan.routing
        if layout is None or routing is None:
            raise RuntimeError("Compiled plan missing layout or routing metadata")

        # ---- resolve manifold indices ----
        manifold_raw = layout.manifold_indices_plan if layout else {}
        euclidean_slices: list[tuple[int, int, int, int]] = list(
            manifold_raw.get("Euclidean", ())
        )
        so3_slices: list[tuple[int, int, int, int]] = list(manifold_raw.get("SO3", ()))
        has_so3 = bool(so3_slices)
        # Sort slices by state_start for deterministic iteration
        euclidean_slices.sort(key=lambda x: x[0])
        so3_slices.sort(key=lambda x: x[0])

        plan_name = getattr(plan, "name", None) or "generated"
        asset_filename = f"{plan_name}_{self.name}_assets.npz"
        payload_arrays = collect_payload_arrays(plan.param_defaults)
        payload_arrays.update(collect_payload_arrays(resource_map))

        lines: list[str] = []
        w = lines.append

        # ---- header & imports ----
        w(self._header())
        w(self._import)
        self._emit_extra_imports(w)
        w("")
        self._emit_payload_loader(w, asset_filename if payload_arrays else None)

        # ---- dimensions ----
        dims = layout.dimensions
        # n_continuous_states from Rust counts quaternion elements (4).
        # For SO3, total_x includes quaternion dims + euclidean dims.
        # The tangent dimension is the geometric total that discrete_fn
        # works with (3 per SO3 state + euclidean dims).
        tangents_plan_ref = plan.continuous_tangents_plan
        if tangents_plan_ref is not None:
            n_total_tangent = tangents_plan_ref.total_size
        else:
            n_total_tangent = dims.n_continuous_states
        w(f"_N_X = {dims.n_continuous_states}")
        w(f"_N_XDOT = {n_total_tangent}")
        w(f"_N_XD = {dims.n_discrete_states}")
        w(f"_N_U = {dims.n_inputs}")
        w(f"_N_P = {dims.n_parameters}")
        w(f"_N_Y = {dims.n_outputs}")
        w(f"_DT = {dt!r}")
        w("")

        # ---- param defaults ----
        param_defaults = plan.param_defaults
        w("_PARAM_DEFAULTS = {")
        for path, val in sorted(param_defaults.items()):
            expr = payload_expr(val, alias=self._alias, literal_fn=self._literal_py)
            w(f"    {path!r}: {expr},")
        w("}")
        w("")

        self._emit_default_p(w, layout)

        # ---- resource init ----
        self._emit_resource_init(w, resource_map)

        # ---- output routing map ----
        self._emit_output_routing(w, layout, routing)

        # ---- unpack / pack helpers ----
        self._emit_unpack_pack(w, plan)

        # ---- block-level functions ----
        for ctx in contexts:
            self._emit_block_functions(w, plan, ctx)

        # ---- SO3 helpers (only when needed) ----
        if has_so3:
            total_nx = dims.n_continuous_states
            self._emit_so3_helpers(
                w, so3_slices, total_nx, so3_integrator=so3_integrator
            )

        # ---- system-level functions ----
        w("")
        self._emit_continuous_fn(w, plan, contexts, layout)

        w("")
        self._emit_discrete_fn(
            w,
            integrator=integrator,
            so3_slices=so3_slices,
            so3_integrator=so3_integrator,
        )

        source_text = "\n".join(lines)

        # Optionally write generated source to disk for user inspection
        if output_dir:
            import os

            os.makedirs(output_dir, exist_ok=True)
            filename = f"{plan_name}_{self.name}_flyruler.py"
            filepath = os.path.join(output_dir, filename)
            if payload_arrays:
                write_payload_npz(
                    os.path.join(output_dir, asset_filename), payload_arrays
                )
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(source_text)

        return source_text

    def generate(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
        output_dir: str | None = None,
    ) -> GeneratedModule[object]:
        """Generate a complete Python module from *plan*.

        This is the template method — it calls all ``_emit_*`` hooks in
        the canonical order, and then exec's the generated source to
        extract callables.  Subclasses normally don't need to override it.

        If *output_dir* is provided, the generated source is written to
        ``<output_dir>/<plan_name>_<backend>.py``.
        """
        source_code = self.generate_source(
            plan,
            resource_map,
            dt=dt,
            integrator=integrator,
            so3_integrator=so3_integrator,
            output_dir=output_dir,
        )

        # Execute the generated code to extract callables.
        resource_map = (
            resource_map_from_plan(plan) if resource_map is None else dict(resource_map)
        )
        payload_arrays = collect_payload_arrays(plan.param_defaults)
        payload_arrays.update(collect_payload_arrays(resource_map))
        namespace: dict[str, object] = {"_EXTERNAL_PAYLOADS": payload_arrays}
        compile(source_code, "<generated_fly_ruler>", "exec")
        exec(source_code, namespace)

        continuous_fn = namespace.get("continuous_fn")
        if continuous_fn is None:
            raise RuntimeError("Generated code did not define continuous_fn")

        layout = plan.layout
        if layout is None:
            raise RuntimeError("Compiled plan missing layout metadata")

        dims = layout.dimensions
        tangents_plan = plan.continuous_tangents_plan
        n_xdot = tangents_plan.total_size if tangents_plan else 0

        discrete_states_plan = plan.discrete_states_plan
        n_xd = discrete_states_plan.total_size if discrete_states_plan else 0

        return GeneratedModule(
            source_code=source_code,
            continuous_fn=cast(StepFn[object], continuous_fn),
            discrete_fn=cast(DiscreteFn[object], namespace.get("discrete_fn")),
            constrain_fn=cast(ConstrainFn[object], namespace.get("constrain_fn")),
            default_p_fn=cast(DefaultPFn[object], namespace.get("default_p")),
            n_x=dims.n_continuous_states,
            n_xdot=n_xdot,
            n_xd=n_xd,
            n_p=dims.n_parameters,
            n_u=dims.n_inputs,
            n_y=dims.n_outputs,
        )

    # =========================================================================
    # Structural emitters (shared across all backends)
    # =========================================================================

    def _emit_payload_loader(self, w: _Emitter, asset_filename: str | None) -> None:
        """Emit helper used by generated modules for external payload arrays."""
        w(f"_ASSET_FILENAME = {asset_filename!r}")
        w("_EXTERNAL_PAYLOADS = globals().get('_EXTERNAL_PAYLOADS', {})")
        if asset_filename is None:
            w("def _load_payload_array(asset_key):")
            w(
                "    raise RuntimeError("
                "f'Payload asset {asset_key!r} is not embedded "
                "and no asset file is configured.'"
                ")"
            )
            w("")
            return
        w("def _load_payload_array(asset_key):")
        w("    if asset_key in _EXTERNAL_PAYLOADS:")
        w("        return _EXTERNAL_PAYLOADS[asset_key]")
        w("    import numpy as _np")
        w("    from pathlib import Path as _Path")
        w("    base = _Path(globals().get('__file__', '.')).resolve().parent")
        w("    asset_path = base / _ASSET_FILENAME")
        w("    with _np.load(asset_path, allow_pickle=False) as _payload_file:")
        w("        return _payload_file[asset_key]")
        w("")

    def _emit_output_routing(
        self, w: _Emitter, layout: PyVectorLayout, routing: PyRouting
    ) -> None:
        """Emit output routing map for y_flat assembly."""
        w("# Output routing: sink_path -> source_path")
        w("_OUTPUT_ROUTES = [")
        for signal_path, start, size, _shape in sorted(
            layout.outputs, key=lambda x: x[1]
        ):
            src = routing.get_source(signal_path)
            w(f"    ({signal_path!r}, {src!r}, {start}, {size}),")
        w("]")
        w("")

    def _emit_default_p(self, w: _Emitter, layout: PyVectorLayout) -> None:
        """Emit a generated helper that materializes default parameters."""
        w("def default_p():")
        if not layout.parameters:
            w(f"    return {self._zeros('(0,)')}")
            w("")
            return

        w("    parts = []")
        for path, _start, size, _shape in sorted(layout.parameters, key=lambda x: x[1]):
            expr = f"_PARAM_DEFAULTS.get({path!r}, {self._zeros(f'({size},)')})"
            w(f"    parts.append({self._asarray_reshape_minus_one(expr)})")
        w(f"    return {self._concatenate('parts')}")
        w("")

    def _emit_unpack_pack(self, w: _Emitter, plan: PyCompiledPlan) -> None:
        """Generate unpack/pack helpers using the ``unpack_pack.jinja2`` template."""
        layout = plan.layout
        if layout is None:
            return

        def _build_unpack_items(mapping: Any) -> list[_TemplateItem]:
            """Build template context for unpack items.

            Returns [{path, start, size, needs_reshape, reshape_expr}].
            """
            items: list[_TemplateItem] = []
            for path, start, size, shape in sorted(mapping, key=lambda x: x[1]):
                if shape and (len(shape) > 1 or (len(shape) == 1 and shape[0] > 1)):
                    flat_slice = f"flat[{start}:{start + size}]"
                    reshape_expr = self._reshape(flat_slice, repr(tuple(shape)))
                    items.append(
                        {
                            "path": repr(path),
                            "start": start,
                            "size": size,
                            "needs_reshape": True,
                            "reshape_expr": reshape_expr,
                        }
                    )
                else:
                    items.append(
                        {
                            "path": repr(path),
                            "start": start,
                            "size": size,
                            "needs_reshape": False,
                            "reshape_expr": "",
                        }
                    )
            return items

        def _build_pack_items(mapping: Any) -> list[_TemplateItem]:
            """Build template context for pack items.

            Returns [{path, start, size, flatten_expr, zeros_expr}].
            """
            items: list[_TemplateItem] = []
            for path, start, size, _shape in sorted(mapping, key=lambda x: x[1]):
                flatten_expr = self._asarray_reshape_minus_one(f"data[{path!r}]")
                zeros_expr = self._zeros(f"({size},)")
                items.append(
                    {
                        "path": repr(path),
                        "start": start,
                        "size": size,
                        "flatten_expr": flatten_expr,
                        "zeros_expr": zeros_expr,
                    }
                )
            return items

        # Unpack categories
        unpack_categories = [
            ("x", _build_unpack_items(layout.continuous_states)),
            ("xdot", _build_unpack_items(layout.continuous_tangents)),
            ("xd", _build_unpack_items(layout.discrete_states)),
            ("u", _build_unpack_items(layout.inputs)),
            ("p", _build_unpack_items(layout.parameters)),
        ]

        # Pack categories
        pack_categories = [
            ("xdot", _build_pack_items(layout.continuous_tangents)),
            ("xd", _build_pack_items(layout.discrete_states)),
        ]

        # Output pack
        output_items = _build_pack_items(layout.outputs)

        # Effects pack
        effect_layout = plan.effect_layout
        _eff = sorted(effect_layout, key=lambda x: x[1]) if effect_layout else []
        effect_items = _build_pack_items(_eff) if _eff else []

        src = render(
            "unpack_pack.jinja2",
            unpack_categories=unpack_categories,
            pack_categories=pack_categories,
            output_items=output_items,
            effect_items=effect_items,
            zeros0=self._zeros("(0,)"),
            concat_parts=self._concatenate("parts"),
            # Pack categories have all entries always present in data.
            # Unlike _pack_y (output routing) where a signal may not be exported.
            always_present=True,
        )
        w(src.rstrip())
        w("")
        w("")

    def _emit_block_functions(
        self,
        w: _Emitter,
        plan: PyCompiledPlan,
        ctx: PyBlockContext,
    ) -> None:
        """Generate phase1 and phase2 functions for a single block.

        Uses the ``block_functions.jinja2`` template.
        """
        block_path = ctx.block_path
        safe_name = sanitize_identifier(block_path)

        block_prog = plan.block_program(block_path)
        if block_prog is None:
            return

        # Build var_env: name -> dict-access expression
        var_env: dict[str, str] = {}
        state_slices = getattr(ctx, "state_slice_paths", None) or [
            (f"{block_path}::{name}", start, size, shape)
            for name, start, size, shape in ctx.state_slices
        ]
        dstate_slices = getattr(ctx, "discrete_state_slice_paths", None) or [
            (f"{block_path}::{name}", start, size, shape)
            for name, start, size, shape in ctx.discrete_state_slices
        ]
        param_slices = getattr(ctx, "param_slice_paths", None) or [
            (f"{block_path}::{name}", start, size, shape)
            for name, start, size, shape in ctx.param_slices
        ]
        for state_path, _start, _size, _shape in state_slices:
            var_env[state_path] = f"x[{state_path!r}]"
        for dstate_path, _start, _size, _shape in dstate_slices:
            var_env[dstate_path] = f"xd[{dstate_path!r}]"
        for param_path, _start, _size, _shape in param_slices:
            var_env[param_path] = f"p[{param_path!r}]"
        for port_name, _source_path in ctx.input_routes:
            var_env[port_name] = f"u[{port_name!r}]"
        var_env["t"] = "t"

        def _lower_entries(
            entries: Sequence[Any] | None = None,
            source_dict: dict[str, Any] | None = None,
        ) -> list[_TemplateItem]:
            """Lower expression entries, skipping KeyError silently.

            Returns list of {name, code} where *name* is already Python-repr'd.
            """
            result: list[_TemplateItem] = []
            if source_dict is not None:
                items = sorted(source_dict.items())
                for out_name, expr_node in items:
                    try:
                        code = self.lower_expr(expr_node, var_env)
                        result.append({"name": repr(out_name), "code": code})
                    except KeyError:
                        pass
            elif entries is not None:
                for entry in entries:
                    try:
                        code = self.lower_expr(entry.expr, var_env)
                        result.append({"name": repr(entry.name), "code": code})
                    except KeyError:
                        pass
            return result

        state_outputs = getattr(block_prog, "state_outputs", {}) or {}
        input_outputs = getattr(block_prog, "input_outputs", {}) or {}
        dynamics = getattr(block_prog, "dynamics_entries", None) or []
        next_step = getattr(block_prog, "next_step_entries", None) or []
        constraints = getattr(block_prog, "constraint_entries", None) or []
        effects = getattr(block_prog, "effects", {}) or {}

        has_phase2 = bool(
            input_outputs or dynamics or next_step or constraints or effects
        )

        src = render(
            "block_functions.jinja2",
            block_path=block_path,
            safe_name=safe_name,
            state_outputs=_lower_entries(source_dict=state_outputs),
            has_phase2=has_phase2,
            input_outputs=_lower_entries(source_dict=input_outputs),
            dynamics=_lower_entries(entries=dynamics),
            next_step=_lower_entries(entries=next_step),
            constraints=_lower_entries(entries=constraints),
            effects=_lower_entries(source_dict=effects),
        )
        w(src.rstrip())
        w("")
        w("")

    def _emit_continuous_fn(
        self,
        w: _Emitter,
        plan: PyCompiledPlan,
        contexts: list[PyBlockContext],
        layout: PyVectorLayout,
    ) -> None:
        """Emit the system-level continuous_fn AND constrain_fn.

        Both use ``system_functions.jinja2`` — a single template that emits
        both functions to avoid splitting tightly-coupled context-building.
        """
        routing = plan.routing
        if routing is None:
            raise RuntimeError("Compiled plan missing routing metadata")

        output_routes = list(layout.outputs) if layout else []
        output_route_items = []
        for signal_path, _start, size, _shape in sorted(
            output_routes, key=lambda x: x[1]
        ):
            src_path = routing.get_source(signal_path)
            output_route_items.append(
                {
                    "sink": repr(signal_path),
                    "src": repr(src_path),
                    "start": _start,
                    "size": size,
                    "flatten_expr": self._flatten_known_size(
                        f"signal_bus[{src_path!r}]", size
                    ),
                }
            )

        def _local(path: str) -> str:
            return path.rsplit("::", 1)[-1] if "::" in path else path

        # Phase 0: system inputs
        system_inputs: list[_TemplateItem] = []
        for signal_path, _start, size, _shape in sorted(
            layout.inputs, key=lambda x: x[1]
        ):
            system_inputs.append(
                {
                    "path": repr(signal_path),
                    "local": repr(_local(signal_path)),
                    "zeros": self._zeros(f"({size},)"),
                }
            )

        # Phase 1 blocks
        phase1_blocks: list[dict[str, Any]] = []
        for ctx in contexts:
            phase1_blk: dict[str, Any] = {
                "safe_name": sanitize_identifier(ctx.block_path),
                "state_outputs": [],
            }
            for port_name, output_path in ctx.output_ports:
                if ctx.output_sources.get(port_name) == "state":
                    phase1_blk["state_outputs"].append(
                        {
                            "port": repr(port_name),
                            "output_path": repr(output_path),
                        }
                    )
            if phase1_blk["state_outputs"]:
                phase1_blocks.append(phase1_blk)

        # Phase 2 blocks
        phase2_blocks: list[dict[str, Any]] = []
        constrain_blocks: list[dict[str, Any]] = []
        input_layout_map: dict[str, tuple[int, int, Sequence[int]]] = {}
        for signal_path, start, size, shape in layout.inputs:
            input_layout_map[signal_path] = (start, size, shape)

        for ctx in contexts:
            block_path = ctx.block_path
            safe_name = sanitize_identifier(block_path)
            blk: dict[str, Any] = {
                "block_path": block_path,
                "safe_name": safe_name,
                "input_routes": [],
                "input_outputs": [],
                "state_ports": [],
                "dstate_ports": [],
                "effects": [],
            }
            for port_name, source_path in ctx.input_routes:
                # Resolve correct default-zeros size from the input layout
                src_info = input_layout_map.get(source_path)
                src_size = src_info[1] if src_info else 1
                blk["input_routes"].append(
                    {
                        "port": repr(port_name),
                        "source_path": repr(source_path),
                        "zeros": self._zeros(f"({src_size},)"),
                    }
                )
            for port_name, output_path in ctx.output_ports:
                if ctx.output_sources.get(port_name) == "input":
                    blk["input_outputs"].append(
                        {
                            "port": repr(port_name),
                            "output_path": repr(output_path),
                        }
                    )
            for state_name, state_path in ctx.state_port_paths:
                blk["state_ports"].append(
                    {
                        "port": repr(state_name),
                        "state_path": repr(state_path),
                    }
                )
            for dstate_name, dstate_path in ctx.dstate_port_paths:
                blk["dstate_ports"].append(
                    {
                        "port": repr(dstate_name),
                        "dstate_path": repr(dstate_path),
                    }
                )
            block_effects = getattr(plan.block_program(block_path), "effects", {}) or {}
            for effect_name in block_effects:
                blk["effects"].append(
                    {
                        "name": repr(effect_name),
                        "eff_path": repr(f"{block_path}::{effect_name}"),
                    }
                )
            phase2_blocks.append(blk)

            # Constrain block — build from same ctx, check constraints
            cblk: dict[str, Any] = {
                "block_path": block_path,
                "safe_name": safe_name,
                "input_routes": [],
                "state_ports": [],
            }
            for port_name, source_path in ctx.input_routes:
                if source_path in input_layout_map:
                    src_size = input_layout_map[source_path][1]
                    cblk["input_routes"].append(
                        {
                            "port": repr(port_name),
                            "source_path": repr(source_path),
                            "zeros": self._zeros(f"({src_size},)"),
                        }
                    )
            block_prog = plan.block_program(block_path)
            constraints = getattr(block_prog, "constraint_entries", None) or []
            cblk["has_constraints"] = bool(constraints)
            for state_name, state_path in ctx.state_port_paths:
                cblk["state_ports"].append(
                    {
                        "port": repr(f"_constrain::{state_name}"),
                        "state_path": repr(state_path),
                    }
                )
            constrain_blocks.append(cblk)

        # Continuous states for constrain assembly
        continuous_states: list[_TemplateItem] = []
        constrain_parts: list[str] = []
        for path, start, size, _shape in sorted(
            layout.continuous_states, key=lambda x: x[1]
        ):
            constrain_parts.append(
                self._asarray_reshape_minus_one(
                    f"constrained_bus.get({path!r}, x_flat[{start}:{start + size}])"
                )
            )
            continuous_states.append(
                {
                    "path": repr(path),
                    "start": start,
                    "size": size,
                }
            )
        constrain_concat_expr = (
            self._concatenate(f"[{', '.join(constrain_parts)}]")
            if constrain_parts
            else self._zeros("(0,)")
        )

        src = render(
            "system_functions.jinja2",
            system_inputs=system_inputs,
            phase1_blocks=phase1_blocks,
            phase2_blocks=phase2_blocks,
            constrain_blocks=constrain_blocks,
            continuous_states=continuous_states,
            output_routes=output_route_items,
            zeros_fn=self._zeros("(size,)"),
            zeros0_fn=self._zeros("(0,)"),
            cat_fn=self._concatenate("y_parts"),
            const_cat_fn=constrain_concat_expr,
        )
        w(src.rstrip())
        w("")
        w("")

        w("")

    # =========================================================================
    # discrete_fn emitter
    # =========================================================================

    def _emit_discrete_fn(
        self,
        w: _Emitter,
        integrator: str = "euler",
        so3_slices: list[tuple[int, int, int, int]] | None = None,
        so3_integrator: SO3Integrator = "rkmk",
    ) -> None:
        """Emit discrete_fn with an inlined Butcher-tableau integrator.

        SO3 states use the selected geometric strategy instead of raw
        element-wise addition between quaternion storage and tangent vectors.
        """
        from ..integrator.tableau import get_tableau

        tableau = get_tableau(integrator)
        if tableau is None:
            raise ValueError(
                f"Unknown integrator '{integrator}'. "
                f"Available: euler, midpoint, heun, rk4, bogacki-shampine, "
                f"dormand-prince_5, dormand-prince_8"
            )

        so3 = so3_slices or []

        # Build template context: stages
        stages = []
        for i, c_i in enumerate(tableau.c):
            active = tableau.active_weights[i]
            if active:
                deps = [j for j, _ in active]
                stages.append(
                    {
                        "index": i,
                        "c": c_i,
                        "active_weights": active,
                        "deps": deps,
                    }
                )
            else:
                stages.append(
                    {
                        "index": i,
                        "c": c_i,
                        "active_weights": [],
                        "deps": [],
                    }
                )

        # Build template context: active_b
        active_b = list(tableau.active_b)

        src = render(
            self._discrete_fn_template,
            integrator_name=tableau.name,
            stages=stages,
            active_b=active_b,
            has_so3=bool(so3),
            so3_integrator=so3_integrator,
            alias=self._alias,
            norm_fn=self._norm_fn,
            array_fn=self._array_fn,
            concat_fn=self._concat_fn,
            where_fn=self._where_fn,
            cross_fn=self._cross_fn,
            sin_fn=self._sin_fn,
            cos_fn=self._cos_fn,
        )

        # ---- SO3 RKMK post-processing ----
        # The discrete_fn.jinja2 template + _so3_rkmk_sum helper handle SO3.
        pass

        # Strip trailing whitespace and add blank line
        w(src.rstrip())
        w("")

    # =========================================================================
    # SO3 helpers (inlined into generated module)
    # =========================================================================

    def _emit_so3_helpers(
        self,
        w: _Emitter,
        so3_slices: list[tuple[int, int, int, int]],
        total_nx: int = 0,
        *,
        so3_integrator: SO3Integrator = "rkmk",
    ) -> None:
        """Emit module-level SO3 math helpers using the Jinja2 template.

        Backend API differences (``norm_2`` vs ``linalg.norm``, etc.) are
        resolved via property hooks; all backends share the same template.

        Also emits the selected piecewise SO3 summation helper for flat state
        vectors containing SO3 quaternions.
        """
        # SO3 math helpers (quat_normalize, quat_multiply, exp, dexp_inv)
        quat_multiply_expr = self._array_from_scalars(
            [
                "w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2",
                "w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2",
                "w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2",
                "w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2",
            ]
        )
        so3_exp_expr = self._array_from_scalars(
            [
                f"{self._alias}.{self._cos_fn}(0.5 * theta)",
                "sinc_half * phi[0]",
                "sinc_half * phi[1]",
                "sinc_half * phi[2]",
            ]
        )
        tangent_quat_expr = self._array_from_scalars(
            ["0.0", "phi[0]", "phi[1]", "phi[2]"]
        )
        src = render(
            "so3_helpers.jinja2",
            alias=self._alias,
            norm_fn=self._norm_fn,
            concat_fn=self._concat_fn,
            where_fn=self._where_fn,
            cross_fn=self._cross_fn,
            sin_fn=self._sin_fn,
            cos_fn=self._cos_fn,
            quat_multiply_expr=quat_multiply_expr,
            tangent_quat_expr=tangent_quat_expr,
            so3_exp_expr=so3_exp_expr,
        )
        w(src)

        w("")

        # Build common piecewise segments for SO3-aware x + k*dt helpers.
        if so3_slices:
            sorted_slices = sorted(so3_slices, key=lambda x: x[0])

            # Build segments covering the ENTIRE x vector [0, total_nx).
            # Each segment carries x-range AND k_dt-range (which differs
            # for the euclidean tail: x cursor ≠ k_dt cursor because
            # SO3 consumed 4 x-elements but only 3 k_dt-elements).
            segments = []
            x_cursor = 0
            kdt_cursor = 0
            for i, (ss, se, ts, te) in enumerate(sorted_slices):
                # Euclidean segment before SO3: x and k_dt same offset
                if x_cursor < ss:
                    size = ss - x_cursor
                    segments.append(
                        {
                            "kind": "euclidean",
                            "x_start": x_cursor,
                            "x_end": ss,
                            "kdt_start": kdt_cursor,
                            "kdt_end": kdt_cursor + size,
                        }
                    )
                    kdt_cursor += size
                # SO3 segment: 4 x-elements, 3 k_dt-elements
                segments.append(
                    {
                        "kind": "so3",
                        "index": i,
                        "ss": ss,
                        "se": se,
                        "ts": ts,
                        "te": te,
                    }
                )
                x_cursor = se
                kdt_cursor = te
            # Euclidean tail AFTER the last SO3: x_cursor ≠ kdt_cursor
            if x_cursor < total_nx:
                size = total_nx - x_cursor
                segments.append(
                    {
                        "kind": "euclidean",
                        "x_start": x_cursor,
                        "x_end": total_nx,
                        "kdt_start": kdt_cursor,
                        "kdt_end": kdt_cursor + size,
                    }
                )
            if so3_integrator == "projected":
                projected_src = render(
                    "so3_projected_sum.jinja2",
                    segments=segments,
                    concat_fn=self._concatenate("parts"),
                )
                w(projected_src)
            else:
                rkmk_src = render(
                    "so3_rkmk_sum.jinja2",
                    segments=segments,
                    concat_fn=self._concatenate("parts"),
                )
                w(rkmk_src)
            w("")

    def _emit_so3_apply_exp(
        self,
        w: _Emitter,
        x_var: str,
        eta_var: str,
        so3_slices: list[tuple[int, int, int, int]],
    ) -> None:
        """Emit code that applies Exp(eta) to each SO3 slice of x.

        Uses the ``so3_apply_exp.jinja2`` template with backend hooks
        for concatenation API differences.
        """
        slices = [
            {"index": i, "ss": ss, "se": se, "ts": ts, "te": te}
            for i, (ss, se, ts, te) in enumerate(so3_slices)
        ]
        src = render(
            "so3_apply_exp.jinja2",
            so3_slices=slices,
            x_var=x_var,
            eta_var=eta_var,
            alias=self._alias,
            concat_fn=self._concat_fn,
        )
        w(src)

    def _emit_so3_dexp_inv_correction(
        self,
        w: _Emitter,
        eta_var: str,
        k_var: str,
        so3_slices: list[tuple[int, int, int, int]],
    ) -> None:
        """Emit code that applies dexp^{-1} to each SO3 tangent slice.

        Uses the ``so3_dexp_inv.jinja2`` template with backend hooks
        for concatenation API differences.
        """
        slices = [
            {"index": i, "ss": ss, "se": se, "ts": ts, "te": te}
            for i, (ss, se, ts, te) in enumerate(so3_slices)
        ]
        src = render(
            "so3_dexp_inv.jinja2",
            so3_slices=slices,
            eta_var=eta_var,
            k_var=k_var,
            alias=self._alias,
            concat_fn=self._concat_fn,
        )
        w(src)

    # ------------------------------------------------------------------
    # SO3 RKMK injection — post-process discrete_fn to handle Lie-group
    # ------------------------------------------------------------------

    @staticmethod
    def _inject_so3_rkmk(
        src: str,
        so3_slices: list[tuple[int, int, int, int]],
        active_b: list[tuple[int, float]],
    ) -> str:
        """Post-process the discrete_fn source to add SO3 RKMK integration.

        The ``discrete_fn.jinja2`` template emits ``x_stage = x + ...`` for
        stage updates and ``x_next = x + ...`` for assembly, both element-wise
        on ALL states. For SO3 states the state vector is a quaternion (4 elems)
        while the tangent is 3 elems, causing a broadcast error.

        We replace BOTH the stage updates and the assembly line with RKMK-aware
        code that decomposes x into euclidean + SO3 segments and applies
        ``q_new = q * Exp(phi)`` for each SO3 slice.
        """
        import re

        # ---- helper: build RKMK-aware x + k*dt piecewise replacement ----
        def _build_rkmk_x_plus_kdt(
            x_var: str,
            kdt_var: str,
            n_x: int,
        ) -> str:
            """Return a list of Python source lines that compute
            x_var + kdt_var element-wise for euclidean states and
            x_var * Exp(kdt_var) for SO3 states, concatenating the result.
            Also returns the name of the result variable.
            """
            lines: list[str] = []
            cursor = 0
            segments: list[str] = []
            sorted_so3 = sorted(so3_slices, key=lambda x: x[0])
            for i, (ss, se, ts, te) in enumerate(sorted_so3):
                # euclidean segment before this SO3 slice
                if cursor < ss:
                    segments.append(
                        f"{x_var}[{cursor}:{ss}] + {kdt_var}[{cursor}:{ss}]"
                    )
                # SO3 segment
                lines.append(f"        q_rkmk_{i} = {x_var}[{ss}:{se}]")
                lines.append(f"        phi_rkmk_{i} = {kdt_var}[{ts}:{te}]")
                lines.append(f"        q_new_rkmk_{i} = _so3_quat_normalize(")
                lines.append(
                    f"            _so3_quat_multiply("
                    f"q_rkmk_{i}, _so3_exp(phi_rkmk_{i})))"
                )
                segments.append(f"q_new_rkmk_{i}")
                cursor = se
            # euclidean tail
            if cursor < n_x:
                segments.append(f"{x_var}[{cursor}:{n_x}] + {kdt_var}[{cursor}:{n_x}]")
            # build concatenation
            concat_varargs = ", ".join(segments)
            if len(segments) > 1:
                lines.append(
                    f"        x_rkmk_result = np.concatenate([{concat_varargs}])"
                )
            else:
                lines.append(f"        x_rkmk_result = {segments[0]}")
            return "\n".join(lines)

        # Parse _N_X from the generated source
        m_nx = re.search(r"_N_X\s*=\s*(\d+)", src)
        total_nx = int(m_nx.group(1)) if m_nx else 0
        if total_nx == 0:
            return src  # nothing to do

        # ---- Replace stage update lines ----
        # Pattern: "x_stage = x + k0 * (_DT * a_i0) + k1 * (_DT * a_i1) + ..."
        # Each term is like: k0 * (_DT * 0.5)
        # We need to capture the full sum and replace it.
        #
        # Strategy: for each stage with active_weights, the template emits:
        #   x_stage = x + k0 * (_DT * a_i0) [+ k1 * (_DT * a_i1) ...]
        # We replace with a call that computes k_dt_sum first, then uses our helper.

        # Actually simpler: find each "x_stage = x + ..." line and the
        # following "kNN, _, _, _ = continuous_fn(" and replace.

        # Pattern for stage update:
        #   "        x_stage = x + k0 * (_DT * 0.5)"
        # We replace this with RKMK-aware code.

        def _replace_stage_update(match: re.Match[str]) -> str:
            """Replace one x_stage = x + ... line with RKMK block."""
            kdt_terms = match.group("terms")
            # Parse: "k0 * (_DT * 0.5) + k1 * (_DT * -0.1)" etc.
            # Simplify: build "k0 * (_DT * 0.5) + k1 * (_DT * -0.1)"
            # The template produces exactly this form.
            kdt_expr = kdt_terms  # the full sum expression after "x + "
            # Build: k_dt_sum = k0 * (_DT * 0.5) + ...
            rkmk_code = _build_rkmk_x_plus_kdt("x", "(" + kdt_expr + ")", total_nx)
            # The template line is "        x_stage = x + ..."
            # Replace with k_dt computation + x_stage = x_rkmk_result
            return (
                f"        # Stage RKMK:\n"
                f"        _kdt_sum = {kdt_expr}\n"
                f"{rkmk_code}\n"
                f"        x_stage = x_rkmk_result"
            )

        # Match "x_stage = x + <terms>"
        # where terms = k0 * (_DT * X) [+ k1 * (_DT * Y) ...]
        _STAGE_KDT_RE = (
            r"        x_stage = x \+ (?P<terms>"
            r"k\d+ \* \(_DT \* [^)]+\)"
            r"(?: \+ k\d+ \* \(_DT \* [^)]+\))*)"
        )
        stage_pattern = re.compile(_STAGE_KDT_RE)
        src = stage_pattern.sub(_replace_stage_update, src)

        # ---- Replace assembly line ----
        # Pattern: "        x_next = x + k0 * (_DT * b0) [+ k1 * (_DT * b1) ...]"
        # Same structure as stage update but with different weights.
        def _replace_assembly(match: re.Match[str]) -> str:
            kdt_expr = match.group("terms")
            rkmk_code = _build_rkmk_x_plus_kdt("x", "(" + kdt_expr + ")", total_nx)
            return (
                f"        # Assembly RKMK:\n"
                f"        _kdt_sum = {kdt_expr}\n"
                f"{rkmk_code}\n"
                f"        x_next = x_rkmk_result"
            )

        assembly_pattern = re.compile(
            r"        x_next = x \+ (?P<terms>"
            r"k\d+ \* \(_DT \* [^)]+\)"
            r"(?: \+ k\d+ \* \(_DT \* [^)]+\))*)"
        )
        src = assembly_pattern.sub(_replace_assembly, src)

        return src

    # =========================================================================
    # Template selection hook (default vs JAX scan)
    # =========================================================================

    @property
    def _discrete_fn_template(self) -> str:
        """Jinja2 template name for the discrete function.

        Subclasses can override (e.g. JAX -> ``discrete_fn_scan.jinja2``).
        """
        return "discrete_fn.jinja2"


StructuralCodeGen = PythonModuleCodeGen
