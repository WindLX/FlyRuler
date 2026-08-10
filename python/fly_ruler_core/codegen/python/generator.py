"""Render one compiled Rust plan as an executable Python backend module.

This module owns *structural* code generation: vector unpacking, block phase
functions, system scheduling, manifold integration, and public model entry
points. It deliberately does not know how an individual expression operation
is spelled by NumPy, JAX, or CasADi. That smaller responsibility belongs to
the lowering modules next to this file.

The separation is important when debugging generated code. A wrong block
order or vector slice is a generator/layout problem; a wrong ``solve`` or
``stack`` expression is a lowering problem. Keeping that boundary explicit
prevents backend syntax from leaking through every structural template.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from enum import StrEnum
from math import prod
from typing import TypeVar, cast

from ..._core import (
    PyBlockContext,
    PyBlockExecutionSlice,
    PyCompiledPlan,
    PyJacobianPlan,
    PyManifoldSegment,
    PyVectorLayout,
)
from ...artifacts import (
    ConstrainFn,
    DefaultPFn,
    DiscreteFn,
    GeneratedModule,
    ResourceMap,
    StepFn,
)
from ...basic import SO3Integrator
from ...payloads import PAYLOADS
from ..capabilities import PythonBackendName, validate_backend_capabilities
from .casadi_lowering import CasADiExpressionLowerer
from .numpy_lowering import NumPyLikeExpressionLowerer
from .resources import (
    resource_map_from_plan,
    resource_template_context,
    sanitize_identifier,
)
from .templates import render

# Type alias for the line-emitter callback used by _emit_* methods.
_Emitter = Callable[[str], None]
_TemplateItem = dict[str, object]
_LayoutItem = tuple[str, int, int, list[int]]
ArrayT = TypeVar("ArrayT")


class PythonBackend(StrEnum):
    """Python execution dialect selected for a backend artifact."""

    NUMPY = "numpy"
    CASADI = "casadi"
    JAX = "jax"


class PythonModuleGenerator[ArrayT]:
    """Generate and restore one NumPy, CasADi, or JAX Python module.

    The generator is configured by an explicit enum instead of subclass hooks.
    There are only three supported dialects, so exhaustive branches are easier
    to audit than an inheritance tree whose behavior is distributed across
    several mixins. Expression trees are still delegated to a dedicated
    lowerer because source expressions are the only intentionally string-based
    part of the pipeline. The lowerer also owns structural backend syntax such
    as row-major flattening, zeros, concatenation, and literal construction;
    the generator never injects callbacks back into it.
    """

    def __init__(self, backend: PythonBackend | str) -> None:
        self.backend = PythonBackend(backend)
        self.lowering: CasADiExpressionLowerer | NumPyLikeExpressionLowerer
        if self.backend is PythonBackend.CASADI:
            self.lowering = CasADiExpressionLowerer()
        else:
            alias = "np" if self.backend is PythonBackend.NUMPY else "jnp"
            self.lowering = NumPyLikeExpressionLowerer(alias)

    @property
    def name(self) -> str:
        return self.backend.value

    # =========================================================================
    # Backend compilation
    # =========================================================================

    def _render_source(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
    ) -> str:
        """Generate the complete Python source code (no exec).

        Returns the source text only — useful for tests that inspect
        generated code without needing the target library installed.

        """

        if so3_integrator not in ("rkmk", "projected"):
            raise ValueError(
                f"so3_integrator must be 'rkmk' or 'projected', got {so3_integrator!r}."
            )

        operations = validate_backend_capabilities(
            plan, cast(PythonBackendName, self.name)
        )
        if plan.jacobian_plans and self.backend is PythonBackend.NUMPY:
            from ..errors import BackendCapabilityError

            query = plan.jacobian_plans[0]
            raise BackendCapabilityError(
                backend="numpy",
                operation="system_jacobian",
                path=query.block_path,
                reason=(
                    "system-level Jacobians require automatic differentiation; "
                    "compile with the CasADi or JAX backend"
                ),
            )

        resource_map = (
            resource_map_from_plan(plan) if resource_map is None else dict(resource_map)
        )

        contexts: list[PyBlockContext] = plan.contexts
        layout = plan.layout
        if layout is None:
            raise RuntimeError("Compiled plan missing layout metadata")

        so3_segments = [
            segment
            for segment in layout.manifold_segments_plan
            if segment.manifold == "SO3"
        ]
        so3_segments.sort(key=lambda segment: segment.storage_start)

        payload_arrays = PAYLOADS.collect(plan.param_defaults)
        payload_arrays.update(PAYLOADS.collect(resource_map))

        # The lowerer owns the complete numerical dialect, including imports
        # required by its expressions. The generator only decides whether a
        # structural feature is present and passes typed context to templates.
        imports = self.lowering.imports
        index_helpers = (
            render("numpy_index_helpers.jinja2").rstrip()
            if self.name == "numpy" and operations & {"update_at", "add_at"}
            else ""
        )
        payload_loader = (
            render("payload_loader.jinja2").rstrip() if payload_arrays else ""
        )

        dims = layout.dimensions
        # Storage and tangent dimensions differ for manifold states.
        tangents_plan_ref = plan.continuous_tangents_plan
        if tangents_plan_ref is not None:
            n_total_tangent = tangents_plan_ref.total_size
        else:
            n_total_tangent = dims.n_continuous_states

        parameter_defaults = [
            {
                "path": repr(path),
                "expression": self.lowering.parameter_value(value),
            }
            for path, value in sorted(plan.param_defaults.items())
        ]
        parameter_parts: list[str] = []
        for path, _start, size, _shape in sorted(
            layout.parameters, key=lambda item: item[1]
        ):
            default = (
                f"_PARAM_DEFAULTS.get({path!r}, {self.lowering.zeros(f'({size},)')})"
            )
            parameter_parts.append(self.lowering.flatten_storage(default))

        # Resource interpolation belongs to structural generation: tables come
        # from ArtifactStore payloads and expression nodes only call the
        # generated functions by their stable resource path.
        resources = render(
            "resource_init.jinja2",
            backend_type=self.name,
            backend_module=(
                "casadi" if self.backend is PythonBackend.CASADI else "numpy"
            ),
            local_alias=self.lowering.alias,
            resources=resource_template_context(
                resource_map,
                backend_name=self.name,
                lowering=self.lowering,
            ),
        )

        # Each structural emitter owns one substantial plan phase. Capturing
        # their text separately makes the final module order explicit in the
        # top-level template without introducing one-use wrapper functions.
        unpack_pack_lines: list[str] = []
        self._emit_unpack_pack(unpack_pack_lines.append, plan)

        block_lines: list[str] = []
        jacobian_paths = {query.block_path for query in plan.jacobian_plans}
        for ctx in contexts:
            if ctx.block_path not in jacobian_paths:
                self._emit_block_functions(block_lines.append, plan, ctx)
        for query in plan.jacobian_plans:
            self._emit_jacobian_functions(block_lines.append, plan, query)

        so3_lines: list[str] = []
        if so3_segments:
            query_representations = {
                representation
                for query in plan.jacobian_plans
                for representation in (
                    query.output_representation,
                    query.wrt_representation,
                )
                if representation is not None
            }
            self._emit_so3_helpers(
                so3_lines.append,
                so3_segments,
                dims.n_continuous_states,
                so3_integrator=so3_integrator,
                force_quaternion_exp="Quaternion" in query_representations,
                force_matrix_exp="RotationMatrix" in query_representations,
            )

        system_lines: list[str] = []
        self._emit_continuous_fn(system_lines.append, plan, contexts, layout)

        discrete_lines: list[str] = []
        self._emit_discrete_fn(
            discrete_lines.append,
            integrator=integrator,
            so3_segments=so3_segments,
            so3_integrator=so3_integrator,
        )

        return render(
            "module.py.jinja2",
            backend=self.name,
            imports=imports,
            index_helpers=index_helpers,
            payload_loader=payload_loader,
            n_x=dims.n_continuous_states,
            n_xdot=n_total_tangent,
            n_xd=dims.n_discrete_states,
            n_u=dims.n_inputs,
            n_p=dims.n_parameters,
            n_y=dims.n_outputs,
            n_e=plan.effect_plan.total_size,
            dt=repr(dt),
            parameter_defaults=parameter_defaults,
            parameter_parts=parameter_parts,
            concatenate_parameters=self.lowering.concatenate("parts"),
            empty_parameters=self.lowering.zeros("(0,)"),
            resources=resources.rstrip(),
            unpack_pack="\n".join(unpack_pack_lines).rstrip(),
            block_functions="\n".join(block_lines).rstrip(),
            so3_helpers="\n".join(so3_lines).rstrip(),
            system_functions="\n".join(system_lines).rstrip(),
            discrete_function="\n".join(discrete_lines).rstrip(),
        )

    def compile(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
    ) -> GeneratedModule[ArrayT]:
        """Generate a complete Python module from *plan*.

        Rendering and execution stay separate so ArtifactStore can restore a
        persisted backend without lowering the Rust plan again.

        """
        source_code = self._render_source(
            plan,
            resource_map,
            dt=dt,
            integrator=integrator,
            so3_integrator=so3_integrator,
        )

        return self.restore(plan, source_code, resource_map)

    def restore(
        self,
        plan: PyCompiledPlan,
        source_code: str,
        resource_map: ResourceMap | None = None,
    ) -> GeneratedModule[ArrayT]:
        """Execute a persisted generated source without lowering the plan again."""

        # Execute the generated code to extract callables.
        resource_map = (
            resource_map_from_plan(plan) if resource_map is None else dict(resource_map)
        )
        payload_arrays = PAYLOADS.collect(plan.param_defaults)
        payload_arrays.update(PAYLOADS.collect(resource_map))
        namespace: dict[str, object] = {"_EXTERNAL_PAYLOADS": payload_arrays}
        exec(compile(source_code, "<generated_fly_ruler>", "exec"), namespace)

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
            continuous_fn=cast(StepFn[ArrayT], continuous_fn),
            discrete_fn=cast(DiscreteFn[ArrayT], namespace.get("discrete_fn")),
            constrain_fn=cast(ConstrainFn[ArrayT], namespace.get("constrain_fn")),
            default_p_fn=cast(DefaultPFn[ArrayT], namespace.get("default_p")),
            n_x=dims.n_continuous_states,
            n_xdot=n_xdot,
            n_xd=n_xd,
            n_p=dims.n_parameters,
            n_u=dims.n_inputs,
            n_y=dims.n_outputs,
            n_e=plan.effect_plan.total_size,
        )

    # =========================================================================
    # Structural emitters (shared across all backends)
    # =========================================================================

    def _emit_unpack_pack(self, w: _Emitter, plan: PyCompiledPlan) -> None:
        """Generate unpack/pack helpers using the ``unpack_pack.jinja2`` template."""
        layout = plan.layout
        if layout is None:
            return

        def _build_unpack_items(
            mapping: Iterable[_LayoutItem],
        ) -> list[_TemplateItem]:
            """Build template context for unpack items.

            Returns [{path, start, size, needs_reshape, reshape_expr}].
            """
            items: list[_TemplateItem] = []
            for path, start, size, shape in sorted(mapping, key=lambda x: x[1]):
                if shape and (len(shape) > 1 or (len(shape) == 1 and shape[0] > 1)):
                    flat_slice = f"flat[{start}:{start + size}]"
                    reshape_expr = self.lowering.reshape_storage(
                        flat_slice, repr(tuple(shape))
                    )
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

        def _build_pack_items(mapping: Iterable[_LayoutItem]) -> list[_TemplateItem]:
            """Build template context for pack items.

            Returns [{path, start, size, flatten_expr, zeros_expr}].
            """
            items: list[_TemplateItem] = []
            for path, start, size, _shape in sorted(mapping, key=lambda x: x[1]):
                flatten_expr = self.lowering.flatten_storage(f"data[{path!r}]")
                zeros_expr = self.lowering.zeros(f"({size},)")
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
            ("xd", _build_unpack_items(layout.discrete_states)),
            ("u", _build_unpack_items(layout.inputs)),
            ("p", _build_unpack_items(layout.parameters)),
        ]

        # Pack categories
        pack_categories = [
            ("xdot", _build_pack_items(layout.continuous_tangents)),
            ("xd", _build_pack_items(layout.discrete_states)),
        ]

        # Effects pack
        effect_layout = plan.effect_layout
        _eff = sorted(effect_layout, key=lambda x: x[1]) if effect_layout else []
        effect_items = _build_pack_items(_eff) if _eff else []

        src = render(
            "unpack_pack.jinja2",
            unpack_categories=unpack_categories,
            pack_categories=pack_categories,
            effect_items=effect_items,
            zeros0=self.lowering.zeros("(0,)"),
            concat_parts=self.lowering.concatenate("parts"),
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
        state_slices = ctx.state_slice_paths
        dstate_slices = ctx.discrete_state_slice_paths
        param_slices = ctx.param_slice_paths
        for state_path, _start, _size, _shape in state_slices:
            var_env[state_path] = f"x[{state_path!r}]"
        for dstate_path, _start, _size, _shape in dstate_slices:
            var_env[dstate_path] = f"xd[{dstate_path!r}]"
        for param_path, _start, _size, _shape in param_slices:
            var_env[param_path] = f"p[{param_path!r}]"
        for port_name, _source_path in ctx.input_routes:
            var_env[port_name] = f"u[{port_name!r}]"
        var_env["t"] = "t"

        # The unsuffixed variant is the public continuous kernel. Internal
        # variants retain only roots selected by Rust's dependency analysis.
        # Keeping variant construction here makes the template a transparent
        # rendering layer rather than a second source of execution semantics.
        variants: list[tuple[str, list[PyBlockExecutionSlice]]] = [("", [])]
        for suffix, execution_slices in (
            ("_dynamics", (plan.dynamics_slice,)),
            ("_constraint", (plan.constraint_slice,)),
            ("_final", (plan.transition_slice, plan.observation_slice)),
        ):
            selected = [
                block
                for execution_slice in execution_slices
                for block in execution_slice.blocks
                if block.block_path == block_path
            ]
            if selected:
                variants.append((suffix, selected))

        rendered_variants: list[_TemplateItem] = []
        for suffix, selected in variants:
            state_names = (
                set(block_prog.state_outputs)
                if not selected
                else {name for block in selected for name in block.state_outputs}
            )
            input_names = (
                set(block_prog.input_outputs)
                if not selected
                else {name for block in selected for name in block.input_outputs}
            )
            dynamics_names = (
                {entry.name for entry in block_prog.dynamics_entries}
                if not selected
                else {name for block in selected for name in block.dynamics}
            )
            next_names = (
                {entry.name for entry in block_prog.next_step_entries}
                if not selected
                else {name for block in selected for name in block.next_step}
            )
            constraint_names = (
                {entry.name for entry in block_prog.constraint_entries}
                if not selected
                else {name for block in selected for name in block.constraints}
            )
            effect_names = (
                set(block_prog.effects)
                if not selected
                else {name for block in selected for name in block.effects}
            )
            phase1_program = self.lowering.lower_program(
                [
                    (name, expression)
                    for name, expression in sorted(block_prog.state_outputs.items())
                    if name in state_names
                ],
                var_env,
            )
            phase2_roots = [
                (name, expression)
                for name, expression in sorted(block_prog.input_outputs.items())
                if name in input_names
            ]
            phase2_roots.extend(
                (entry.name, entry.expr)
                for entry in block_prog.dynamics_entries
                if entry.name in dynamics_names
            )
            phase2_roots.extend(
                (f"_constrain::{entry.name}", entry.expr)
                for entry in block_prog.constraint_entries
                if entry.name in constraint_names
            )
            phase2_roots.extend(
                (entry.name, entry.expr)
                for entry in block_prog.next_step_entries
                if entry.name in next_names
            )
            phase2_roots.extend(
                (name, expression)
                for name, expression in sorted(block_prog.effects.items())
                if name in effect_names
            )
            phase2_program = self.lowering.lower_program(phase2_roots, var_env)
            rendered_variants.append(
                {
                    "suffix": suffix,
                    "phase1_program": phase1_program,
                    "phase2_program": phase2_program,
                    "has_phase2": bool(phase2_roots),
                }
            )

        src = render(
            "block_functions.jinja2",
            block_path=block_path,
            safe_name=safe_name,
            variants=rendered_variants,
        )
        w(src.rstrip())
        w("")

    def _emit_jacobian_functions(
        self,
        w: _Emitter,
        plan: PyCompiledPlan,
        query: PyJacobianPlan,
    ) -> None:
        """Emit one system derivative kernel for each required execution slice.

        The Rust compiler has already expanded the target expression across
        Block and subsystem boundaries. Here we only establish an independent
        differentiation variable, lower that expression as one local SSA
        program, and expose the resulting matrix as the synthetic Block output.
        """
        if self.backend is PythonBackend.NUMPY:
            return
        selected_suffixes = [""]
        for suffix, execution_slices in (
            ("_dynamics", (plan.dynamics_slice,)),
            ("_constraint", (plan.constraint_slice,)),
            ("_final", (plan.transition_slice, plan.observation_slice)),
        ):
            if any(
                block.block_path == query.block_path
                for execution_slice in execution_slices
                for block in execution_slice.blocks
            ):
                selected_suffixes.append(suffix)

        wrt_storage_size = prod(query.wrt_shape) if query.wrt_shape else 1
        output_storage_size = prod(query.output_shape) if query.output_shape else 1
        wrt_storage_shape = tuple(query.wrt_shape) if query.wrt_shape else (1,)
        wrt_tangent_size = 3 if query.wrt_manifold == "SO3" else wrt_storage_size
        output_tangent_size = (
            3 if query.output_manifold == "SO3" else output_storage_size
        )
        layout = plan.layout
        if layout is None:
            raise RuntimeError("Compiled plan missing layout metadata")
        state_paths = {path for path, *_rest in layout.continuous_states}
        dstate_paths = {path for path, *_rest in layout.discrete_states}
        parameter_paths = {path for path, *_rest in layout.parameters}
        var_env: dict[str, str] = {}
        for path, local_name in query.leaf_inputs:
            if local_name:
                var_env[path] = f"u[{local_name!r}]"
            elif path in state_paths:
                var_env[path] = f"x[{path!r}]"
            elif path in dstate_paths:
                var_env[path] = f"xd[{path!r}]"
            elif path in parameter_paths:
                var_env[path] = f"p[{path!r}]"
            else:
                raise RuntimeError(
                    f"Jacobian leaf {path!r} has neither a routed input "
                    "nor a vector layout"
                )
        actual_wrt = var_env[query.wrt_path]
        if query.wrt_manifold == "SO3":
            if query.wrt_representation == "Quaternion":
                var_env[query.wrt_path] = (
                    f"_so3_quat_normalize(_so3_quat_multiply({actual_wrt}, "
                    "_so3_quat_exp(_delta)))"
                )
            elif query.wrt_representation == "RotationMatrix":
                var_env[query.wrt_path] = (
                    f"({actual_wrt} @ _so3_matrix_exp(_delta))"
                    if self.backend is PythonBackend.JAX
                    else f"ca.mtimes({actual_wrt}, _so3_matrix_exp(_delta))"
                )
            else:
                raise RuntimeError(
                    f"SO3 query {query.block_path} has no storage representation"
                )
        elif self.backend is PythonBackend.CASADI:
            var_env[query.wrt_path] = self.lowering.reshape_storage(
                "_diff_flat", repr(wrt_storage_shape)
            )
        else:
            var_env[query.wrt_path] = "_wrt"
        program = self.lowering.lower_program([("target", query.expression)], var_env)
        src = render(
            "jacobian_functions.jinja2",
            backend=self.name,
            safe_name=sanitize_identifier(query.block_path),
            block_path=query.block_path,
            suffixes=selected_suffixes,
            assignments=program.assignments,
            target=program.results[0].code,
            actual_wrt=actual_wrt,
            wrt_shape=repr(wrt_storage_shape),
            wrt_storage_size=wrt_storage_size,
            wrt_tangent_size=wrt_tangent_size,
            output_storage_size=output_storage_size,
            output_tangent_size=output_tangent_size,
            output_manifold=query.output_manifold,
            wrt_manifold=query.wrt_manifold,
            output_representation=query.output_representation,
            wrt_representation=query.wrt_representation,
            flatten_target=self.lowering.flatten_storage(program.results[0].code),
            flatten_actual_wrt=self.lowering.flatten_storage(actual_wrt),
            reshape_wrt=self.lowering.reshape_storage(
                "_diff_flat", repr(wrt_storage_shape)
            ),
        )
        w(src.rstrip())
        w("")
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
        for signal_path, _start, size, shape in sorted(
            output_routes, key=lambda x: x[1]
        ):
            src_path = routing.get_source(signal_path)
            source = f"signal_bus[{src_path!r}]"
            flatten_expr = self.lowering.flatten_output(source, size, list(shape))
            output_route_items.append(
                {
                    "sink": repr(signal_path),
                    "src": repr(src_path),
                    "start": _start,
                    "size": size,
                    "flatten_expr": flatten_expr,
                }
            )

        # Phase 0: system inputs
        system_inputs: list[_TemplateItem] = []
        for signal_path, _start, size, _shape in sorted(
            layout.inputs, key=lambda x: x[1]
        ):
            system_inputs.append(
                {
                    "path": repr(signal_path),
                    "local": repr(signal_path.rsplit("::", 1)[-1]),
                    "zeros": self.lowering.zeros(f"({size},)"),
                }
            )

        # Phase 1 blocks
        phase1_blocks: list[_TemplateItem] = []
        for ctx in contexts:
            state_output_items: list[_TemplateItem] = []
            for port_name, output_path in ctx.output_ports:
                if ctx.output_sources.get(port_name) == "state":
                    state_output_items.append(
                        {
                            "port": repr(port_name),
                            "output_path": repr(output_path),
                        }
                    )
            if state_output_items:
                phase1_blocks.append(
                    {
                        "safe_name": sanitize_identifier(ctx.block_path),
                        "state_outputs": state_output_items,
                    }
                )

        # Internal slices use the same schedule but expose only the selected
        # output roots. These maps are path-keyed because Rust has already
        # resolved subsystem proxies and dependency closure.
        dynamics_by_path = {
            block.block_path: block for block in plan.dynamics_slice.blocks
        }
        constraint_by_path = {
            block.block_path: block for block in plan.constraint_slice.blocks
        }
        transition_by_path = {
            block.block_path: block for block in plan.transition_slice.blocks
        }
        observation_by_path = {
            block.block_path: block for block in plan.observation_slice.blocks
        }
        dynamics_phase1_blocks: list[_TemplateItem] = []
        constraint_phase1_blocks: list[_TemplateItem] = []
        final_phase1_blocks: list[_TemplateItem] = []
        for ctx in contexts:
            for selected_blocks, target in (
                ([dynamics_by_path.get(ctx.block_path)], dynamics_phase1_blocks),
                ([constraint_by_path.get(ctx.block_path)], constraint_phase1_blocks),
                (
                    [
                        transition_by_path.get(ctx.block_path),
                        observation_by_path.get(ctx.block_path),
                    ],
                    final_phase1_blocks,
                ),
            ):
                selected_names = {
                    name
                    for selected in selected_blocks
                    if selected is not None
                    for name in selected.state_outputs
                }
                if not selected_names:
                    continue
                target.append(
                    {
                        "safe_name": sanitize_identifier(ctx.block_path),
                        "state_outputs": [
                            {"port": repr(name), "output_path": repr(path)}
                            for name, path in ctx.output_ports
                            if name in selected_names
                        ],
                    }
                )

        # Phase 2 blocks
        phase2_blocks: list[_TemplateItem] = []
        dynamics_blocks: list[_TemplateItem] = []
        constrain_blocks: list[_TemplateItem] = []
        final_blocks: list[_TemplateItem] = []
        input_layout_map: dict[str, tuple[int, int, Sequence[int]]] = {}
        for signal_path, start, size, shape in layout.inputs:
            input_layout_map[signal_path] = (start, size, shape)

        for ctx in contexts:
            block_path = ctx.block_path
            safe_name = sanitize_identifier(block_path)
            input_route_items: list[_TemplateItem] = []
            for port_name, source_path in ctx.input_routes:
                src_info = input_layout_map.get(source_path)
                src_size = src_info[1] if src_info else 1
                input_route_items.append(
                    {
                        "port": repr(port_name),
                        "source_path": repr(source_path),
                        "zeros": self.lowering.zeros(f"({src_size},)"),
                    }
                )
            input_output_items: list[_TemplateItem] = []
            input_output_names: list[str] = []
            for port_name, output_path in ctx.output_ports:
                if ctx.output_sources.get(port_name) == "input":
                    input_output_names.append(port_name)
                    input_output_items.append(
                        {
                            "port": repr(port_name),
                            "output_path": repr(output_path),
                        }
                    )
            state_port_items = [
                {
                    "port": repr(state_name),
                    "state_path": repr(state_path),
                }
                for state_name, state_path in ctx.state_port_paths
            ]
            dstate_port_items = [
                {
                    "port": repr(dstate_name),
                    "dstate_path": repr(dstate_path),
                }
                for dstate_name, dstate_path in ctx.dstate_port_paths
            ]
            block_program = plan.block_program(block_path)
            if block_program is None:
                raise RuntimeError(
                    f"Compiled plan is missing block program: {block_path}"
                )
            effect_named_items = [
                (
                    effect_name,
                    {
                        "name": repr(effect_name),
                        "eff_path": repr(
                            block_program.effect_output_paths[effect_name]
                        ),
                    },
                )
                for effect_name in block_program.effects
            ]
            effect_items = [item for _name, item in effect_named_items]
            dynamics = block_program.dynamics_entries
            next_step = block_program.next_step_entries
            if input_output_items or dynamics or next_step or effect_items:
                phase2_blocks.append(
                    {
                        "block_path": block_path,
                        "safe_name": safe_name,
                        "input_routes": input_route_items,
                        "input_outputs": input_output_items,
                        "state_ports": state_port_items,
                        "dstate_ports": dstate_port_items,
                        "effects": effect_items,
                    }
                )

            selected_dynamics = dynamics_by_path.get(block_path)
            if selected_dynamics is not None and (
                selected_dynamics.input_outputs or selected_dynamics.dynamics
            ):
                selected_outputs = set(selected_dynamics.input_outputs)
                selected_states = set(selected_dynamics.dynamics)
                dynamics_blocks.append(
                    {
                        "block_path": block_path,
                        "safe_name": safe_name,
                        "input_routes": input_route_items,
                        "input_outputs": [
                            item
                            for name, item in zip(
                                input_output_names, input_output_items, strict=True
                            )
                            if name in selected_outputs
                        ],
                        "state_ports": [
                            item
                            for item, (name, _path) in zip(
                                state_port_items, ctx.state_port_paths, strict=True
                            )
                            if name in selected_states
                        ],
                    }
                )

            selected_constraint = constraint_by_path.get(block_path)
            if selected_constraint is not None and (
                selected_constraint.input_outputs or selected_constraint.constraints
            ):
                selected_outputs = set(selected_constraint.input_outputs)
                constrained_names = set(selected_constraint.constraints)
                constrain_blocks.append(
                    {
                        "block_path": block_path,
                        "safe_name": safe_name,
                        # Constraint evaluation replays every input-dependent
                        # output producer in schedule order. Reusing the full
                        # routes here is essential for sources inside nested
                        # subsystems; they are not entries in the root u layout.
                        "input_routes": input_route_items,
                        "input_outputs": [
                            item
                            for name, item in zip(
                                input_output_names, input_output_items, strict=True
                            )
                            if name in selected_outputs
                        ],
                        "state_ports": [
                            {
                                "port": repr(f"_constrain::{state_name}"),
                                "state_path": repr(state_path),
                            }
                            for state_name, state_path in ctx.state_port_paths
                            if state_name in constrained_names
                        ],
                        "has_constraints": bool(constrained_names),
                    }
                )

            selected_final = [
                selected
                for selected in (
                    transition_by_path.get(block_path),
                    observation_by_path.get(block_path),
                )
                if selected is not None
            ]
            final_outputs = {
                name for selected in selected_final for name in selected.input_outputs
            }
            final_next = {
                name for selected in selected_final for name in selected.next_step
            }
            final_effects = {
                name for selected in selected_final for name in selected.effects
            }
            if final_outputs or final_next or final_effects:
                final_blocks.append(
                    {
                        "block_path": block_path,
                        "safe_name": safe_name,
                        "input_routes": input_route_items,
                        "input_outputs": [
                            item
                            for name, item in zip(
                                input_output_names, input_output_items, strict=True
                            )
                            if name in final_outputs
                        ],
                        "dstate_ports": [
                            item
                            for item, (name, _path) in zip(
                                dstate_port_items,
                                ctx.dstate_port_paths,
                                strict=True,
                            )
                            if name in final_next
                        ],
                        "effects": [
                            item
                            for name, item in effect_named_items
                            if name in final_effects
                        ],
                    }
                )

        # Continuous states for constrain assembly
        continuous_states: list[_TemplateItem] = []
        constrain_parts: list[str] = []
        for path, start, size, _shape in sorted(
            layout.continuous_states, key=lambda x: x[1]
        ):
            constrain_parts.append(
                self.lowering.flatten_storage(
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
            self.lowering.concatenate(f"[{', '.join(constrain_parts)}]")
            if constrain_parts
            else self.lowering.zeros("(0,)")
        )

        src = render(
            "system_functions.jinja2",
            system_inputs=system_inputs,
            phase1_blocks=phase1_blocks,
            dynamics_phase1_blocks=dynamics_phase1_blocks,
            constraint_phase1_blocks=constraint_phase1_blocks,
            final_phase1_blocks=final_phase1_blocks,
            phase2_blocks=phase2_blocks,
            dynamics_blocks=dynamics_blocks,
            constrain_blocks=constrain_blocks,
            final_blocks=final_blocks,
            continuous_states=continuous_states,
            output_routes=output_route_items,
            zeros_fn=self.lowering.zeros("(size,)"),
            zeros0_fn=self.lowering.zeros("(0,)"),
            cat_fn=self.lowering.concatenate("y_parts"),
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
        so3_segments: list[PyManifoldSegment] | None = None,
        so3_integrator: SO3Integrator = "rkmk",
    ) -> None:
        """Emit discrete_fn with an inlined Butcher-tableau integrator.

        SO3 states use the selected geometric strategy instead of raw
        element-wise addition between quaternion storage and tangent vectors.
        """
        from ...integrator.tableau import get_tableau

        tableau = get_tableau(integrator)
        if tableau is None:
            raise ValueError(
                f"Unknown integrator '{integrator}'. "
                f"Available: euler, midpoint, heun, rk4, bogacki-shampine, "
                f"dormand-prince_5, dormand-prince_8"
            )

        so3 = so3_segments or []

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
            "discrete_fn.jinja2",
            integrator_name=tableau.name,
            stages=stages,
            active_b=active_b,
            has_so3=bool(so3),
            so3_integrator=so3_integrator,
            alias=self.lowering.alias,
            norm_fn=self.lowering.norm_function,
            array_fn=self.lowering.array_function,
            concat_fn=self.lowering.concatenate_function,
            where_fn=self.lowering.where_function,
            cross_fn="cross",
            sin_fn="sin",
            cos_fn="cos",
        )

        # Strip trailing whitespace and add blank line
        w(src.rstrip())
        w("")

    # =========================================================================
    # SO3 helpers (inlined into generated module)
    # =========================================================================

    def _emit_so3_helpers(
        self,
        w: _Emitter,
        so3_segments: list[PyManifoldSegment],
        total_nx: int = 0,
        *,
        so3_integrator: SO3Integrator = "rkmk",
        force_quaternion_exp: bool = False,
        force_matrix_exp: bool = False,
    ) -> None:
        """Emit module-level SO3 math helpers using the Jinja2 template.

        Backend API differences (``norm_2`` vs ``linalg.norm``, row-major
        reshape, and symbolic conditionals) come from the selected lowerer.

        Also emits the selected piecewise SO3 summation helper for flat state
        vectors containing quaternion or rotation-matrix storage.
        """
        # SO3 math helpers (quat_normalize, quat_multiply, exp, dexp_inv)
        quat_multiply_expr = self.lowering.array_from_scalars(
            [
                "w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2",
                "w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2",
                "w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2",
                "w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2",
            ]
        )
        so3_exp_expr = self.lowering.array_from_scalars(
            [
                "cos_half",
                "sinc_half * phi[0]",
                "sinc_half * phi[1]",
                "sinc_half * phi[2]",
            ]
        )
        tangent_quat_expr = self.lowering.array_from_scalars(
            ["0.0", "phi[0]", "phi[1]", "phi[2]"]
        )
        has_quaternion = any(
            segment.representation == "Quaternion" for segment in so3_segments
        )
        has_rotation_matrix = any(
            segment.representation == "RotationMatrix" for segment in so3_segments
        )
        skew_expr = self.lowering.reshape_storage(
            self.lowering.array_from_scalars(
                [
                    "0.0",
                    "-phi[2]",
                    "phi[1]",
                    "phi[2]",
                    "0.0",
                    "-phi[0]",
                    "-phi[1]",
                    "phi[0]",
                    "0.0",
                ]
            ),
            "(3, 3)",
        )
        matrix_identity_expr = self.lowering.literal(
            [
                [1.0, 0.0, 0.0],
                [0.0, 1.0, 0.0],
                [0.0, 0.0, 1.0],
            ]
        )
        matrix_columns_expr = self.lowering.concatenate(
            "["
            + ", ".join(
                self.lowering.reshape_storage(column, "(3, 1)")
                for column in ("c0", "c1", "c2")
            )
            + "]",
            axis=1,
        )
        src = render(
            "so3_helpers.jinja2",
            alias=self.lowering.alias,
            norm_fn=self.lowering.norm_function,
            where_fn=self.lowering.where_function,
            cross_fn="cross",
            sin_fn="sin",
            cos_fn="cos",
            quat_multiply_expr=quat_multiply_expr,
            tangent_quat_expr=tangent_quat_expr,
            so3_exp_expr=so3_exp_expr,
            skew_expr=skew_expr,
            matrix_identity_expr=matrix_identity_expr,
            matrix_columns_expr=matrix_columns_expr,
            has_quaternion=has_quaternion,
            has_rotation_matrix=has_rotation_matrix,
            emit_quaternion_tangent=has_quaternion and so3_integrator == "projected",
            emit_quaternion_exp=(has_quaternion and so3_integrator == "rkmk")
            or force_quaternion_exp,
            emit_matrix_exp=(has_rotation_matrix and so3_integrator == "rkmk")
            or force_matrix_exp,
            emit_matrix_projection=has_rotation_matrix
            and so3_integrator == "projected",
            emit_skew=force_quaternion_exp,
        )
        w(src)

        w("")

        # Build common piecewise segments for SO3-aware x + k*dt helpers.
        if so3_segments:
            sorted_segments = sorted(
                so3_segments, key=lambda segment: segment.storage_start
            )

            # Build segments covering the ENTIRE x vector [0, total_nx).
            # Each segment carries x-range AND k_dt-range (which differs
            # for the euclidean tail: x cursor ≠ k_dt cursor because
            # SO3 storage consumes 4 or 9 x-elements but 3 tangent elements).
            segments = []
            x_cursor = 0
            kdt_cursor = 0
            for i, segment in enumerate(sorted_segments):
                ss = segment.storage_start
                se = segment.storage_end
                ts = segment.tangent_start
                te = segment.tangent_end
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
                # SO3 segment: representation-specific storage, 3 tangent elements
                segments.append(
                    {
                        "kind": "so3",
                        "index": i,
                        "ss": ss,
                        "se": se,
                        "ts": ts,
                        "te": te,
                        "representation": segment.representation,
                        "matrix_reshape_expr": self.lowering.reshape_storage(
                            f"x[{ss}:{se}]", "(3, 3)"
                        ),
                        "matrix_flatten_expr": self.lowering.flatten_storage(
                            f"R_new_{i}"
                        ),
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
                    concat_fn=self.lowering.concatenate("parts"),
                )
                w(projected_src)
            else:
                rkmk_src = render(
                    "so3_rkmk_sum.jinja2",
                    segments=segments,
                    concat_fn=self.lowering.concatenate("parts"),
                )
                w(rkmk_src)
            w("")
