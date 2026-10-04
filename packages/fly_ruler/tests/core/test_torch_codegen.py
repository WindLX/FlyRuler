"""PyTorch 后端代码生成的结构与数值测试。

结构检查只读生成源码，未安装 torch 时仍可运行；数值检查在真实张量上执行生成
模块，并按 CPU/CUDA 与 float32/float64 参数化，覆盖标量连续/离散流、RK4、
RKMK、资源插值、系统 Jacobian 的外层求导与批量 torch.func.vmap。标量输出
始终保留为配置精度与设备上的张量。

Note:
    运行方式：just test-python-one tests/core/test_torch_codegen.py。
"""

from __future__ import annotations

import re
from typing import Any

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.codegen.python.generator import (
    _PythonBackend,
    _PythonModuleGenerator,
)
from fly_ruler_core.runtime.model import ModelDescription

# =============================================================================
# Helpers
# =============================================================================


def _torch():
    """返回 torch 模块，未安装 torch extra 时跳过当前测试。"""
    return pytest.importorskip("torch", reason="torch extra is required")


@pytest.fixture(params=["float32", "float64"])
def dtype(request: pytest.FixtureRequest) -> str:
    """参数化计算精度。"""
    return request.param


@pytest.fixture(params=["cpu", "cuda"])
def device(request: pytest.FixtureRequest) -> str:
    """参数化设备；没有可用 CUDA 时跳过 cuda 组合。"""
    name = request.param
    if name == "cuda":
        torch = _torch()
        if not torch.cuda.is_available():
            pytest.skip("CUDA is not available")
    return name


def _torch_dtype(name: str) -> Any:
    """把精度名映射为 torch.dtype。"""
    torch = _torch()
    return torch.float32 if name == "float32" else torch.float64


def _tensor(values: object, device: str, dtype: str):
    """在给定设备与精度上构造张量。"""
    return _torch().tensor(values, dtype=_torch_dtype(dtype), device=device)


def _zeros(shape: tuple[int, ...] | int, device: str, dtype: str):
    """在给定设备与精度上构造零张量。"""
    return _torch().zeros(shape, dtype=_torch_dtype(dtype), device=device)


def _tol(dtype: str) -> dict[str, float]:
    """float32 与 float64 的比较容差。"""
    if dtype == "float32":
        return {"rtol": 1e-4, "atol": 1e-5}
    return {"rtol": 1e-10, "atol": 1e-12}


def _compile(
    builder: fr.PyIrBuilder,
    *,
    device: str = "cpu",
    dtype: str = "float32",
    **compile_options: Any,
):
    """用 Torch CodeGen 编译并恢复生成模块。"""
    plan = PyCompiler.compile_from_builder(builder)
    description = ModelDescription.from_plan(plan, name=builder.name)
    generator = _PythonModuleGenerator(_PythonBackend.TORCH, device=device, dtype=dtype)
    return plan, generator.compile(plan, description, **compile_options)


def _render(
    builder: fr.PyIrBuilder,
    *,
    device: str = "cpu",
    dtype: str = "float32",
    **render_options: Any,
) -> str:
    """只渲染 Torch 源码文本，用于结构检查。"""
    plan = PyCompiler.compile_from_builder(builder)
    description = ModelDescription.from_plan(plan, name=builder.name)
    generator = _PythonModuleGenerator(_PythonBackend.TORCH, device=device, dtype=dtype)
    return generator._render_source(plan, description, **render_options)


def _scalar_plant() -> fr.PyIrBuilder:
    """一阶线性标量系统：x' = -x，输出 y = x。"""

    @fr.block
    def Plant() -> None:
        x = fr.state("x", 1)
        fr.dynamics({x: -x})
        fr.output("y", x)

    @fr.system
    def S() -> None:
        plant = Plant("plant")
        fr.export(y=plant.y)

    return S.build("S")


def _so3_plant() -> fr.PyIrBuilder:
    """四元数姿态系统：q' = omega，输出本体四元数。"""

    @fr.block
    def Plant() -> None:
        q = fr.state("q", (4,), manifold="SO3")
        omega = fr.input("omega", 3)
        fr.dynamics({q: omega})
        fr.output("q_out", q)

    @fr.system
    def S() -> None:
        omega = fr.input("omega", 3)
        plant = Plant("plant")
        omega >> plant.omega
        fr.export(q_out=plant.q_out)

    return S.build("S")


def _pow_plant() -> fr.PyIrBuilder:
    """单输入幂系统：y = u ** 2，用于确认 torch.pow 命名。"""

    @fr.block
    def Plant() -> None:
        u = fr.input("u", 1)
        fr.output("y", u**2)

    @fr.system
    def S() -> None:
        u = fr.input("u", 1)
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    return S.build("S")


def _scatter_plant() -> fr.PyIrBuilder:
    """重复索引散布系统，用于锁定 add_at 与 update_at 的 NumPy 语义。"""

    @fr.block
    def Scatter() -> None:
        vector = fr.input("vector", 3)
        fr.output("add", fr.math.add_at(vector, [0, 0, 1], [1.0, 2.0, 3.0]))
        fr.output("update", fr.math.update_at(vector, [0, 0, 1], [1.0, 2.0, 3.0]))

    @fr.system
    def S() -> None:
        vector = fr.input("vector", 3)
        scatter = Scatter("sc")
        vector >> scatter.vector
        fr.export(add=scatter.add, update=scatter.update)

    return S.build("S")


def _broadcast_update_plant() -> fr.PyIrBuilder:
    """标量广播到多个索引的 update_at 系统。"""

    @fr.block
    def Broadcast() -> None:
        vector = fr.input("vector", 3)
        fr.output("spread", fr.math.update_at(vector, [0, 2], 9.0))
        fr.output("dup", fr.math.update_at(vector, [0, 0, 1], 7.0))

    @fr.system
    def S() -> None:
        vector = fr.input("vector", 3)
        broadcast = Broadcast("broadcast")
        vector >> broadcast.vector
        fr.export(spread=broadcast.spread, dup=broadcast.dup)

    return S.build("S")


def _matrix_update_plant() -> fr.PyIrBuilder:
    """按首轴行索引更新矩阵的 update_at 系统。"""

    @fr.block
    def Rows() -> None:
        matrix = fr.input("matrix", (2, 3))
        fr.output("rows", fr.math.update_at(matrix, [0], [[10.0, 11.0, 12.0]]))
        fr.output("dup", fr.math.update_at(matrix, [0, 0], 5.0))

    @fr.system
    def S() -> None:
        matrix = fr.input("matrix", (2, 3))
        rows = Rows("rows")
        matrix >> rows.matrix
        fr.export(rows=rows.rows, dup=rows.dup)

    return S.build("S")


def _quat_multiply(q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
    """标量在前的 Hamilton 积，独立于生成代码。"""
    w1, x1, y1, z1 = q1
    w2, x2, y2, z2 = q2
    return np.array(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ]
    )


def _quat_exp(phi: np.ndarray) -> np.ndarray:
    """旋转向量到单位四元数的指数映射。"""
    theta = float(np.linalg.norm(phi))
    if theta < 1e-15:
        return np.array([1.0, 0.0, 0.0, 0.0])
    return np.concatenate([[np.cos(0.5 * theta)], np.sin(0.5 * theta) * (phi / theta)])


# =============================================================================
# Source structure inspection (no torch required)
# =============================================================================


class TestTorchSourceStructure:
    """生成源码应携带 Torch 方言标记、模块常量与辅助函数。"""

    @pytest.fixture()
    def empty(self) -> fr.PyIrBuilder:
        @fr.system
        def Empty() -> None:
            pass

        return Empty.build("Empty")

    def test_imports_torch_and_marks_backend(self, empty: fr.PyIrBuilder) -> None:
        src = _render(empty)
        assert "import torch" in src
        assert "FlyRuler CodeGen (torch backend)" in src

    def test_module_local_device_and_dtype_default(self, empty: fr.PyIrBuilder) -> None:
        src = _render(empty)
        assert "_TORCH_DEVICE = torch.device('cpu')" in src
        assert "_TORCH_DTYPE = torch.float32" in src

    def test_device_and_dtype_options_are_recorded(self, empty: fr.PyIrBuilder) -> None:
        src = _render(empty, device="cuda:0", dtype="float64")
        assert "_TORCH_DEVICE = torch.device('cuda:0')" in src
        assert "_TORCH_DTYPE = torch.float64" in src

    def test_unknown_dtype_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="float32"):
            _PythonModuleGenerator(_PythonBackend.TORCH, dtype="float16")

    def test_helper_and_nonzero_flow_functions_are_emitted(
        self, empty: fr.PyIrBuilder
    ) -> None:
        src = _render(empty)
        assert "def _flow_nonzero(" in src
        assert "def _flow_nonzero_fn(" not in src
        assert "def _torch_tensor(" in src
        assert "def _torch_stack(" in src

    def test_generated_source_is_valid_python(self, empty: fr.PyIrBuilder) -> None:
        compile(_render(empty), "<torch-test>", "exec")

    def test_torch_source_does_not_leak_numpy_calls(self) -> None:
        src = _render(_scalar_plant())
        assert "import numpy" not in src
        assert not re.search(r"\bnp\.", src)
        assert "torch.zeros" in src

    def test_flow_nonzero_handle_is_exported(self) -> None:
        _, program = _compile(_scalar_plant())
        assert program.flow_nonzero_fn is not None
        assert callable(program.flow_nonzero_fn)

    def test_pow_uses_torch_pow(self) -> None:
        src = _render(_pow_plant())
        assert "torch.pow" in src
        assert "torch.power" not in src


# =============================================================================
# Numerical execution (requires torch)
# =============================================================================


class TestTorchNumericExecution:
    """标量连续流、RK4 与零时长分流应在真实张量上正确执行。"""

    def test_continuous_fn_and_rk4_step(self, device: str, dtype: str) -> None:
        _, program = _compile(
            _scalar_plant(), device=device, dtype=dtype, integrator="rk4", dt=0.1
        )
        functions = program.runtime_functions
        x0 = _tensor([1.0], device, dtype)
        empty = _zeros((0,), device, dtype)

        xdot, _, y, _ = functions.continuous_fn(0.0, x0, empty, empty, empty)
        np.testing.assert_allclose(xdot.detach().cpu().numpy(), [-1.0], **_tol(dtype))
        np.testing.assert_allclose(y.detach().cpu().numpy(), [1.0], **_tol(dtype))

        x_next, *_rest = functions.discrete_fn(0.0, x0, empty, empty, empty)
        expected = 1.0 - 0.1 + 0.1**2 / 2 - 0.1**3 / 6 + 0.1**4 / 24
        np.testing.assert_allclose(
            x_next.detach().cpu().numpy(), [expected], **_tol(dtype)
        )

    def test_scalar_outputs_stay_configured_tensors(
        self, device: str, dtype: str
    ) -> None:
        torch = _torch()
        _, program = _compile(_scalar_plant(), device=device, dtype=dtype)
        empty = _zeros((0,), device, dtype)
        xdot, _, y, _ = program.runtime_functions.continuous_fn(
            0.0, _tensor([1.0], device, dtype), empty, empty, empty
        )
        for value in (xdot, y):
            assert isinstance(value, torch.Tensor)
            assert value.dtype == _torch_dtype(dtype)
            assert value.device.type == torch.device(device).type
            assert tuple(value.shape) == (1,)

    def test_flow_zero_duration_is_strict_identity(
        self, device: str, dtype: str
    ) -> None:
        _, program = _compile(
            _scalar_plant(), device=device, dtype=dtype, integrator="rk4"
        )
        x0 = _tensor([2.0], device, dtype)
        empty = _zeros((0,), device, dtype)
        flowed = program.runtime_functions.flow_fn(0.0, x0, empty, empty, empty, 0.0)
        assert flowed is x0

    def test_numpy_host_inputs_are_normalized(self, device: str, dtype: str) -> None:
        torch = _torch()
        _, program = _compile(
            _scalar_plant(), device=device, dtype=dtype, integrator="rk4"
        )
        functions = program.runtime_functions
        host_empty = np.zeros(0)

        xdot, _, y, _ = functions.continuous_fn(
            0.0, np.array([1.0]), host_empty, host_empty, host_empty
        )
        for value in (xdot, y):
            assert isinstance(value, torch.Tensor)
            assert value.dtype == _torch_dtype(dtype)
        np.testing.assert_allclose(xdot.detach().cpu().numpy(), [-1.0], **_tol(dtype))

        duration = 0.05
        flowed = functions.flow_fn(
            0.0, np.array([1.0]), host_empty, host_empty, host_empty, duration
        )
        assert isinstance(flowed, torch.Tensor)
        expected = 1.0 - duration + duration**2 / 2 - duration**3 / 6 + duration**4 / 24
        np.testing.assert_allclose(
            flowed.detach().cpu().numpy(), [expected], **_tol(dtype)
        )

    def test_pow_evaluates(self, device: str, dtype: str) -> None:
        _, program = _compile(_pow_plant(), device=device, dtype=dtype)
        empty = _zeros((0,), device, dtype)
        y = program.runtime_functions.continuous_fn(
            0.0, empty, empty, _tensor([3.0], device, dtype), empty
        )[2]
        np.testing.assert_allclose(y.detach().cpu().numpy(), [9.0], **_tol(dtype))

    def test_batch_vmap_matches_scalar_nonzero_flow(
        self, device: str, dtype: str
    ) -> None:
        torch = _torch()
        _, program = _compile(
            _scalar_plant(), device=device, dtype=dtype, integrator="rk4"
        )
        flow_nonzero = program.flow_nonzero_fn
        assert flow_nonzero is not None

        batch_size = 4
        torch_dtype = _torch_dtype(dtype)
        t0 = torch.arange(batch_size, dtype=torch_dtype, device=device) * 0.1
        x0 = _tensor(np.linspace(0.5, 2.0, batch_size), device, dtype).reshape(
            batch_size, 1
        )
        duration = torch.full((batch_size,), 0.05, dtype=torch_dtype, device=device)
        empty = _zeros((batch_size, 0), device, dtype)

        batched = torch.func.vmap(flow_nonzero)(t0, x0, empty, empty, empty, duration)
        expected = torch.stack(
            [
                flow_nonzero(
                    t0[index],
                    x0[index],
                    _zeros((0,), device, dtype),
                    _zeros((0,), device, dtype),
                    _zeros((0,), device, dtype),
                    duration[index],
                )
                for index in range(batch_size)
            ]
        )
        np.testing.assert_allclose(
            batched.detach().cpu().numpy(),
            expected.detach().cpu().numpy(),
            **_tol(dtype),
        )

    def test_so3_rkmk_flow_matches_quaternion_exponential(
        self, device: str, dtype: str
    ) -> None:
        torch = _torch()
        _, program = _compile(
            _so3_plant(), device=device, dtype=dtype, integrator="rk4"
        )
        functions = program.runtime_functions
        q0 = np.array([np.cos(0.3), 0.0, np.sin(0.3), 0.0])
        omega = np.array([0.0, 0.0, 0.8])
        duration = 0.05

        flowed = functions.flow_fn(
            0.0,
            _tensor(q0, device, dtype),
            _zeros((0,), device, dtype),
            _tensor(omega, device, dtype),
            _zeros((0,), device, dtype),
            duration,
        )
        expected = _quat_multiply(q0, _quat_exp(omega * duration))
        np.testing.assert_allclose(
            flowed.detach().cpu().numpy(), expected, **_tol(dtype)
        )
        assert abs(float(torch.linalg.norm(flowed)) - 1.0) < 1e-4

    def test_so3_discrete_rk4_keeps_unit_norm(self, device: str, dtype: str) -> None:
        torch = _torch()
        _, program = _compile(
            _so3_plant(), device=device, dtype=dtype, integrator="rk4", dt=0.05
        )
        functions = program.runtime_functions
        state = _tensor([1.0, 0.0, 0.0, 0.0], device, dtype)
        empty = _zeros((0,), device, dtype)
        omega = _tensor([0.0, 0.0, 0.5], device, dtype)
        tolerance = 1e-4 if dtype == "float32" else 1e-9
        for _step in range(4):
            state, _, _, _ = functions.discrete_fn(0.0, state, empty, omega, empty)
            assert abs(float(torch.linalg.norm(state)) - 1.0) < tolerance


class TestTorchJacobian:
    """系统 Jacobian 用 torch.func.jacrev 生成，并允许外层再次求导。"""

    @staticmethod
    def _query_system() -> fr.PyIrBuilder:
        @fr.block
        def QuadraticPlant() -> None:
            command = fr.input("command", (2,))
            fr.output("response", command * command)

        @fr.system
        def S() -> None:
            command = fr.input("command", (2,))
            plant = QuadraticPlant("plant")
            command >> plant.command
            effectiveness = fr.jacobian(
                output=plant.response,
                wrt=plant.command,
                name="effectiveness",
            )
            fr.export(effectiveness=effectiveness)

        return S.build("S")

    def test_jacobian_values(self, device: str, dtype: str) -> None:
        _, program = _compile(self._query_system(), device=device, dtype=dtype)
        empty = _zeros((0,), device, dtype)
        command = _tensor([2.0, 3.0], device, dtype)
        y = program.runtime_functions.continuous_fn(0.0, empty, empty, command, empty)[
            2
        ]
        np.testing.assert_allclose(
            y.detach().cpu().numpy(),
            np.diag([4.0, 6.0]).reshape(-1),
            **_tol(dtype),
        )

    def test_jacobian_supports_outer_gradient(self, device: str, dtype: str) -> None:
        _, program = _compile(self._query_system(), device=device, dtype=dtype)
        empty = _zeros((0,), device, dtype)
        command = _tensor([2.0, 3.0], device, dtype).requires_grad_(True)
        y = program.runtime_functions.continuous_fn(0.0, empty, empty, command, empty)[
            2
        ]
        assert y.requires_grad
        y.sum().backward()
        np.testing.assert_allclose(
            command.grad.detach().cpu().numpy(), [2.0, 2.0], **_tol(dtype)
        )

    def test_second_order_through_generated_jacobian(
        self, device: str, dtype: str
    ) -> None:
        torch = _torch()
        _, program = _compile(self._query_system(), device=device, dtype=dtype)
        continuous_fn = program.runtime_functions.continuous_fn
        empty = _zeros((0,), device, dtype)

        def jacobian_sum(command):
            return continuous_fn(0.0, empty, empty, command, empty)[2].sum()

        point = _tensor([2.0, 3.0], device, dtype)
        first = torch.func.jacrev(jacobian_sum)(point)
        second = torch.func.jacrev(torch.func.jacrev(jacobian_sum))(point)
        np.testing.assert_allclose(
            first.detach().cpu().numpy(), [2.0, 2.0], **_tol(dtype)
        )
        assert tuple(second.shape) == (2, 2)
        np.testing.assert_allclose(
            second.detach().cpu().numpy(), np.zeros((2, 2)), **_tol(dtype)
        )


class TestTorchResources:
    """资源插值在 Torch 方言下应与 NumPy 语义一致并可反向传播。"""

    @staticmethod
    def _lookup_system() -> fr.PyIrBuilder:
        @fr.block
        def Lookup() -> None:
            alpha = fr.input("alpha", (1,))
            table = fr.resource.interpolator(
                name="cl",
                grid_points=[np.array([0.0, 1.0, 2.0])],
                values=np.array([10.0, 20.0, 30.0]),
            )
            fr.output("cl", table(alpha))

        @fr.system
        def S() -> None:
            alpha = fr.input("alpha", (1,))
            lookup = Lookup("lookup")
            alpha >> lookup.alpha
            fr.export(cl=lookup.cl)

        return S.build("S")

    def test_interpolator_value_and_gradient(self, device: str, dtype: str) -> None:
        _, program = _compile(self._lookup_system(), device=device, dtype=dtype)
        empty = _zeros((0,), device, dtype)
        alpha = _tensor([0.5], device, dtype).requires_grad_(True)
        y = program.runtime_functions.continuous_fn(0.0, empty, empty, alpha, empty)[2]
        np.testing.assert_allclose(y.detach().cpu().numpy(), [15.0], **_tol(dtype))
        assert tuple(y.shape) == (1,)
        y.sum().backward()
        np.testing.assert_allclose(
            alpha.grad.detach().cpu().numpy(), [10.0], **_tol(dtype)
        )


class TestTorchScatterOps:
    """重复索引的 add_at/update_at 必须匹配 NumPy，并支持 vmap 与反向传播。"""

    def test_repeated_indices_match_numpy(self, device: str, dtype: str) -> None:
        _, program = _compile(_scatter_plant(), device=device, dtype=dtype)
        empty = _zeros((0,), device, dtype)
        vector = _tensor([3.0, -1.0, 2.0], device, dtype).requires_grad_(True)
        y = program.runtime_functions.continuous_fn(0.0, empty, empty, vector, empty)[2]
        flat = y.detach().cpu().numpy()
        host = np.array([3.0, -1.0, 2.0])
        expected_add = host.copy()
        np.add.at(expected_add, [0, 0, 1], [1.0, 2.0, 3.0])
        expected_update = host.copy()
        expected_update[[0, 0, 1]] = [1.0, 2.0, 3.0]
        np.testing.assert_allclose(flat[:3], expected_add, **_tol(dtype))
        np.testing.assert_allclose(flat[3:], expected_update, **_tol(dtype))
        # 标量路径的重复索引反向传播同样只保留最后一次写入的梯度。
        y.sum().backward()
        np.testing.assert_allclose(
            vector.grad.detach().cpu().numpy(), [1.0, 1.0, 2.0], **_tol(dtype)
        )

    def test_scalar_broadcast_update_matches_numpy(
        self, device: str, dtype: str
    ) -> None:
        compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
        model = compiler.compile(
            _broadcast_update_plant(),
            target=fr.targets.TorchTarget(device=device, dtype=dtype),
        )
        empty = _zeros((0,), device, dtype)
        vector = _tensor([3.0, -1.0, 2.0], device, dtype).requires_grad_(True)
        y = model.continuous_fn(0.0, empty, empty, vector, empty)[2]
        host = np.array([3.0, -1.0, 2.0])
        spread = host.copy()
        spread[[0, 2]] = 9.0
        duplicate = host.copy()
        duplicate[[0, 0, 1]] = 7.0
        values = model.y.read(y.detach().cpu().numpy())
        np.testing.assert_allclose(values["spread"], spread, **_tol(dtype))
        np.testing.assert_allclose(values["dup"], duplicate, **_tol(dtype))
        y.sum().backward()
        # spread 只在索引 1、duplicate 只在索引 2 保留对原值的依赖。
        np.testing.assert_allclose(
            vector.grad.detach().cpu().numpy(), [0.0, 1.0, 1.0], **_tol(dtype)
        )

    def test_matrix_row_update_matches_numpy(self, device: str, dtype: str) -> None:
        compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
        model = compiler.compile(
            _matrix_update_plant(),
            target=fr.targets.TorchTarget(device=device, dtype=dtype),
        )
        empty = _zeros((0,), device, dtype)
        matrix = _tensor(
            [[0.0, 1.0, 2.0], [3.0, 4.0, 5.0]], device, dtype
        ).requires_grad_(True)
        y = model.continuous_fn(0.0, empty, empty, matrix.reshape(-1), empty)[2]
        host = np.array([[0.0, 1.0, 2.0], [3.0, 4.0, 5.0]])
        rows = host.copy()
        rows[[0]] = [[10.0, 11.0, 12.0]]
        duplicate = host.copy()
        duplicate[[0, 0]] = 5.0
        values = model.y.read(y.detach().cpu().numpy())
        np.testing.assert_allclose(values["rows"], rows, **_tol(dtype))
        np.testing.assert_allclose(values["dup"], duplicate, **_tol(dtype))
        y.sum().backward()
        # 首轴行索引只替换第 0 行，第 1 行在两个输出里各保留一次依赖。
        np.testing.assert_allclose(
            matrix.grad.detach().cpu().numpy().reshape(-1),
            [0.0, 0.0, 0.0, 2.0, 2.0, 2.0],
            **_tol(dtype),
        )

    def test_public_batch_scalar_broadcast_gradients(
        self, device: str, dtype: str
    ) -> None:
        compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
        batch = compiler.compile(
            _broadcast_update_plant(),
            target=fr.targets.TorchTarget(device=device, dtype=dtype),
        ).batched(batch_size=2)
        empty = _zeros((2, 0), device, dtype)
        hosts = np.array([[3.0, -1.0, 2.0], [1.0, 1.0, 1.0]])
        vectors = _tensor(hosts, device, dtype).requires_grad_(True)
        y = batch.continuous_fn(0.0, empty, empty, vectors, empty)[2]
        spread = hosts.copy()
        spread[:, [0, 2]] = 9.0
        duplicate = hosts.copy()
        duplicate[:, [0, 0, 1]] = 7.0
        values = batch.y.read(y.detach().cpu())
        np.testing.assert_allclose(values["spread"], spread, **_tol(dtype))
        np.testing.assert_allclose(values["dup"], duplicate, **_tol(dtype))
        y.sum().backward()
        np.testing.assert_allclose(
            vectors.grad.detach().cpu().numpy(),
            np.tile([0.0, 1.0, 1.0], (2, 1)),
            **_tol(dtype),
        )

    def test_public_batch_matrix_row_gradients(self, device: str, dtype: str) -> None:
        compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
        batch = compiler.compile(
            _matrix_update_plant(),
            target=fr.targets.TorchTarget(device=device, dtype=dtype),
        ).batched(batch_size=2)
        empty = _zeros((2, 0), device, dtype)
        hosts = np.array(
            [
                [[0.0, 1.0, 2.0], [3.0, 4.0, 5.0]],
                [[1.0, 1.0, 1.0], [2.0, 2.0, 2.0]],
            ]
        )
        vectors = _tensor(hosts.reshape(2, 6), device, dtype).requires_grad_(True)
        y = batch.continuous_fn(0.0, empty, empty, vectors, empty)[2]
        rows = hosts.copy()
        rows[:, [0]] = [[10.0, 11.0, 12.0]]
        duplicate = hosts.copy()
        duplicate[:, [0, 0]] = 5.0
        values = batch.y.read(y.detach().cpu())
        np.testing.assert_allclose(values["rows"], rows, **_tol(dtype))
        np.testing.assert_allclose(values["dup"], duplicate, **_tol(dtype))
        y.sum().backward()
        np.testing.assert_allclose(
            vectors.grad.detach().cpu().numpy(),
            np.tile([0.0, 0.0, 0.0, 2.0, 2.0, 2.0], (2, 1)),
            **_tol(dtype),
        )

    def test_public_batch_vmap_and_backward_with_repeated_indices(
        self, device: str, dtype: str
    ) -> None:
        # 走公开批量入口，批量 worker 内部用 torch.func.vmap 映射逐行样本。
        compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
        model = compiler.compile(
            _scatter_plant(),
            target=fr.targets.TorchTarget(device=device, dtype=dtype),
        )
        batch = model.batched(batch_size=2)
        empty = _zeros((2, 0), device, dtype)
        vectors = _tensor(
            [[3.0, -1.0, 2.0], [1.0, 1.0, 1.0]], device, dtype
        ).requires_grad_(True)

        y = batch.continuous_fn(0.0, empty, empty, vectors, empty)[2]
        assert tuple(y.shape) == (2, 6)
        host = np.array([[3.0, -1.0, 2.0], [1.0, 1.0, 1.0]])
        rows = np.repeat(np.arange(host.shape[0]), 3)
        cols = np.tile([0, 0, 1], host.shape[0])
        writes = np.tile([1.0, 2.0, 3.0], host.shape[0])
        expected_add = host.copy()
        np.add.at(expected_add, (rows, cols), writes)
        expected_update = host.copy()
        expected_update[rows, cols] = writes
        np.testing.assert_allclose(
            y.detach().cpu().numpy(),
            np.concatenate([expected_add, expected_update], axis=1),
            **_tol(dtype),
        )
        y.sum().backward()
        grad = vectors.grad.detach().cpu().numpy()
        assert np.isfinite(grad).all()
        # add 对每个分量贡献 1；update 的重复索引只让最后一次写入（索引 1）
        # 断开对原值的依赖，因此索引 2 仍保留输入的一阶项。
        np.testing.assert_allclose(
            grad, [[1.0, 1.0, 2.0], [1.0, 1.0, 2.0]], **_tol(dtype)
        )


class TestConfiguredTorchRuntime:
    """运行时工厂应绑定 device/dtype，并在主机边界断开自动微分图。"""

    def test_array_respects_dtype_and_roundtrips(self, device: str, dtype: str) -> None:
        torch = _torch()
        from fly_ruler_core.runtime.torch import configured_torch_runtime

        runtime = configured_torch_runtime(device, dtype)
        value = runtime.array([1.0, 2.0], (2,))
        assert value.dtype == _torch_dtype(dtype)
        assert value.device.type == torch.device(device).type
        assert runtime.size(value) == 2
        host = runtime.to_numpy(value)
        assert host.dtype == np.float64
        np.testing.assert_allclose(host, [1.0, 2.0])

    def test_scalar_stays_tensor_with_dims(self, device: str, dtype: str) -> None:
        torch = _torch()
        from fly_ruler_core.runtime.torch import configured_torch_runtime

        runtime = configured_torch_runtime(device, dtype)
        scalar = runtime.array(3.0, ())
        assert isinstance(scalar, torch.Tensor)
        assert scalar.dtype == _torch_dtype(dtype)
        assert tuple(scalar.shape) == ()

    def test_grad_is_preserved_until_host_transfer(
        self, device: str, dtype: str
    ) -> None:
        from fly_ruler_core.runtime.torch import configured_torch_runtime

        runtime = configured_torch_runtime(device, dtype)
        source = _tensor([2.0], device, dtype).requires_grad_(True)
        built = runtime.array(source, (1,))
        assert built.requires_grad
        host = runtime.to_numpy(built)
        assert isinstance(host, np.ndarray)
        assert host.dtype == np.float64

    def test_unknown_dtype_is_rejected(self) -> None:
        _torch()
        from fly_ruler_core.runtime.torch import configured_torch_runtime

        with pytest.raises(ValueError, match="float32"):
            configured_torch_runtime("cpu", "float16")

    def test_concatenate_and_slice(self, device: str, dtype: str) -> None:
        from fly_ruler_core.runtime.torch import configured_torch_runtime

        runtime = configured_torch_runtime(device, dtype)
        joined = runtime.concatenate(
            [_tensor([1.0, 2.0], device, dtype), _tensor([3.0], device, dtype)]
        )
        np.testing.assert_allclose(
            joined.detach().cpu().numpy(), [1.0, 2.0, 3.0], **_tol(dtype)
        )
        sliced = runtime.slice(joined, 1, 3)
        np.testing.assert_allclose(
            sliced.detach().cpu().numpy(), [2.0, 3.0], **_tol(dtype)
        )
        reshaped = runtime.reshape(joined, (3, 1))
        assert tuple(reshaped.shape) == (3, 1)
