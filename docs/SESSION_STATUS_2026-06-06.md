# Session Status Report — 2026-06-06 (UPDATE: 2026-06-06 — B2/B3 Fixed)

## Summary

This session fixed the remaining 2 open bugs (B2 + B3-remaining). Root cause: `substitute_signal_refs()` in `src/compiler/lower.rs` did not recurse into wrapped expression trees when the wrapper's `path=""` didn't match any ref_map key.

## What was accomplished

### 1. Root Cause Analysis
- Discovered that B2 (auto_expr_block) and B3-remaining (subsystem expr routing) share the exact same root cause
- `ExprNode::Signal { path: "", signal_kind: Expr, expr: Some(inner) }` wrappers were not recursed into by `substitute_signal_refs()` — `ref_map.get("")` always returns `None`, trigger `else { node.clone() }` which skipped the inner tree
- Result: signal paths in output_exprs were never substituted → `output_source()` couldn't match → wrong classification as `state` → runtime failure

### 2. Fix Applied
**File**: `src/compiler/lower.rs`
- Changed `else { node.clone() }` to explicit `ExprNode::Signal { ..., expr: recursively_substituted }` construction
- Added `name` and `signal_kind` bindings in match pattern
- ~15 lines changed

### 3. Python Lint Fixes
- Added `PySignalMapping` to `TYPE_CHECKING` imports in `compiler.py`
- Added `dump_system`, `dump_system_to_file` to `__all__` in `__init__.py`
- Fixed E501 (line too long) in test_api_compliance.py
- Fixed E741 (ambiguous variable `l`) in test_api_compliance.py
- Fixed B006 (mutable default arg) in test_runtime_programs.py
- Fixed F841 (unused variable) in test_api_compliance.py

### 4. Docs Updated
- `docs/ROADMAP.md`: Phase K → 69/69, Phase L → Completed
- `docs/API_SEMANTICS_AUDIT.md`: §11 updated with fix details for all 3 bugs
- `docs/BUG_TRACKER.md`: All bugs marked Fixed

## Final Test Results

```
Python: 94 passed, 0 failed (was: 88 passed, 5 xfailed, 1 xpassed)
Rust:   179 passed, 0 failed
```

## Remaining Issues

- Rust clippy warnings (dead_code, unneeded_struct_pattern, etc.) — pre-existing, not from this fix
- These are intentionally left for a future cleanup session

---

# Session Status Report — 2026-06-05 (original content below)

## Summary

This session created a TDD compliance test suite and fixed 2 of 3 identified bugs. The 3rd bug (auto_expr_block routing) and the remaining subsystem runtime issues need further debugging.

## What was accomplished

### 1. Bug Fix: Bare-int dim normalization
**File**: `python/fly_ruler_core/core/api/declarations.py`
`fr.input()`, `fr.state()`, `fr.dstate()` now normalize bare `int` dim (e.g., `fr.input("u", 3)`) to tuples via `_normalize_dim` before passing to Rust FFI, matching the behavior that `fr.param()` and `fr.output()` already had.

### 2. Created TDD Test Suite
**File**: `python/tests/test_api_compliance.py` (NEW, ~1900 lines)
69 tests in 9 categories covering the full IDEAL_API_DESIGN surface. Also includes a comprehensive `_NumpyMiniBackend` implementing the full `MathBackend` protocol (~55 methods).

### 3. Bug Fix: `fr.math.norm()` runtime error (Bug B1)
**Root cause**: `_NumpyMiniBackend` was missing `norm` and many other `MathBackend` protocol methods.
**Fix**: Added all ~55 `MathBackend` abstract methods to `_NumpyMiniBackend` in `test_api_compliance.py`.
**Result**: 3 previously-xfail tests now pass.

### 4. Partial Fix: Subsystem compilation (Bug B3)
**7 changes across 5 Rust files**:

| File | Change |
|------|--------|
| `src/ffi/builder.rs` | (a) `end_subsystem()` now exposes `system_inputs` in `PySubsystemHandle` ports (alongside `system_outputs`) |
| `src/ffi/builder.rs` | (b) `fr_connect` now accepts `system_input` as valid connection destination (not just `input`) |
| `src/ffi/builder.rs` | (c) `register_synthetic_block()` now uses current scope_path instead of hardcoded `ROOT_NAME`, rewrites all internal port/connection/expr paths, and returns the new key for callers to use |
| `src/compiler/materialize.rs` | (d) `materialize_system()`: fixed path doubling — uses `block_local_name()` for `add_block`, passes full-path key directly as `block_path` |
| `src/ir/system.rs` | (e) `collect_blocks()`: fixed else-branch path doubling — `local_key` is already full path |
| `src/compiler/check.rs` | (f) `validate()` now uses `ir.all_system_inputs()` and `ir.all_system_outputs()` (recursive) for the flat IR used in checking |
| `src/ffi/utils.rs` | (g) `system_ir_to_schema_dict()` now serializes nested subsystems |
| `src/compiler/lower.rs` | (h) `substitute_signal_refs` visibility changed to `pub(crate)` |
| `src/ir/system.rs` | (i) Added `all_system_inputs()` and `all_system_outputs()` recursive collection methods |

**Result**: `test_basic_subsystem_instantiation` now passes (builds and validates successfully). But 2 runtime tests (`test_connect_to_from_subsystem`, `test_nested_export_propagation`) still fail because the Expr block inside the subsystem produces empty output (Phase 1 / Phase 2 signal_bus routing issue).

### 5. NOT YET Fixed: auto_expr_block routing (Bug B2)
3 tests remain xfailed: `test_rshift_with_expression`, `test_connect_expression_to_port`, `test_export_expression`.
The auto_expr_block is correctly created at compile time, but at runtime the synthetic block's output path (`"Root._expr_connect_1::out"`) is not found in `signal_bus` during Phase 2 input resolution. Needs deeper debugging of the `compiler.py` `_generate_continuous_function` two-phase execution loop.

### 6. Documentation Updates
| File | Change |
|------|--------|
| `docs/ROADMAP.md` | Added Phase K (API compliance test suite) and Phase L (bug fixes) |
| `docs/API_SEMANTICS_AUDIT.md` | Added §11 documenting 3 TDD-discovered bugs |
| `docs/BUG_TRACKER.md` | NEW — bug tracking table |

## Final Test Results

```
94 tests total:
  88 passed
   5 xfailed (known bugs B2 + B3 runtime)
   1 xpassed (test_basic_subsystem_instantiation — partially fixed)
   0 failures

Rust: 179 passed, 0 failed
```

## Remaining XFAIL Tests (5)

| Test | Bug | What's needed |
|------|-----|---------------|
| `test_rshift_with_expression` | B2 | Debug auto_expr_block Phase 2 signal_bus injection |
| `test_connect_expression_to_port` | B2 | Same |
| `test_export_expression` | B2 | Same |
| `test_connect_to_from_subsystem` | B3-remaining | Expression block inside subsystem produces empty y_flat |
| `test_nested_export_propagation` | B3-remaining | Same |

## Key Observations for Next Session

1. **B3 subsystem expression blocks**: The compilation succeeds (validate + materialize + schedule pass), but the runtime `y_flat` is empty. The `contexts` list contains `Root.inner._expr_cmd_1` with `output_sources={'out': 'state'}` and `input_routes=[('in0', 'Root::ref')]`. The `block_programs` has the correct key `Root.inner._expr_cmd_1`. The output is classified as `state` source (not `input`), which means it should be evaluated in Phase 1. But Phase 1 evaluation of the Expr block's `eval_outputs` may be producing no result because the input signal `Root::ref` is not available yet in `signal_bus` during Phase 1 (it's injected in Phase 0 but Phase 1 only evaluates state-dependent outputs... while the Expr block's output is classified as "state" source because it has no input dependencies?).

2. **B2 auto_expr_block**: Similar issue — the synthetic block is correctly created and scheduled, but its output never lands in `signal_bus`. The fix likely involves ensuring Phase 2 correctly evaluates the Expr block AND writes its output to `signal_bus`.

3. **The `_NumpyMiniBackend` in `test_api_compliance.py`** is now a full implementation. Other test files may benefit from reusing it instead of their own incomplete backends.

## Files Modified/Created This Session

```
Modified:
  python/fly_ruler_core/core/api/declarations.py      (bare-int dim normalization)
  python/tests/test_api_compliance.py                  (extensive: backend + tests + xfail markers)
  docs/ROADMAP.md                                      (Phase K, Phase L entries)
  docs/API_SEMANTICS_AUDIT.md                          (§11 TDD bugs)
  src/ffi/builder.rs                                   (7 changes for subsystem + connect + register_synthetic_block)
  src/compiler/materialize.rs                          (path doubling fix + build_block_programs rewrite)
  src/ir/system.rs                                     (collect_blocks fix + recursive port methods)
  src/compiler/check.rs                                (recursive system_inputs/outputs)
  src/ffi/utils.rs                                     (subsystem serialization)
  src/compiler/lower.rs                                (pub(crate) substitute_signal_refs)

Created:
  python/tests/test_api_compliance.py                  (69 tests, ~1900 lines)
  docs/BUG_TRACKER.md
