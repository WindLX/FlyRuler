from __future__ import annotations

import time
from typing import Callable, Type, Generic, Any
from pathlib import Path

import numpy as np
import polars as pl
from rich.progress import Progress, TextColumn, BarColumn, TimeRemainingColumn

from fly_ruler.core import System, MathBackend, Mou
from fly_ruler.core.exceptions import ExecutionError
from fly_ruler.compiler import Compiler, CompiledModel
from fly_ruler.compiler.layout import VectorLayout
from fly_ruler.compiler.integrator import IntegratorType

# 定义输入回调函数签名: (t, y) -> input_dict
InputCallback = Callable[[float, dict[str, Mou]], dict[str, Mou]]

# 定义终止回调函数签名: (t, u, x, xd, y) -> bool
TerminationCallback = Callable[
    [
        float,
        dict[str, Mou],
        dict[str, Mou],
        dict[str, Mou],
        dict[str, Mou],
    ],
    bool,
]


class Executor(Generic[Mou]):
    """
    仿真执行器。
    负责模型的编译、初始化、步进执行、数据记录和导出。
    """

    def __init__(
        self,
        system: System[Mou],
        backend: Type[MathBackend[Mou]],
        dt: float = 0.01,
        integrator: IntegratorType = "rk4",
        output_dir: Path | str = "./results",
    ):
        self.system = system
        self.backend = backend
        self.dt = dt
        self.integrator: IntegratorType = integrator
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 编译产物
        self.model: CompiledModel[Mou] | None = None
        self.init_fn: Callable | None = None
        self.continuous_fn: Callable | None = None
        self.step_fn: Callable | None = None

        # 运行时状态
        self.params_flat: Mou | None = None
        self.input_callback: InputCallback | None = None
        self.termination_callback: TerminationCallback | None = None

        # 数据缓冲区: { "col_name": [val1, val2, ...] }
        self._data_buffer: dict[str, list[float]] = {}
        self._is_compiled = False

    def compile(self):
        """编译系统"""
        print(f"[{self.backend.__name__}] Compiling system '{self.system.name}'...")
        start_t = time.time()

        compiler = Compiler(self.system)
        self.model = compiler.compile(self.backend, dt=self.dt, method=self.integrator)

        # 准备执行函数
        if "casadi" in self.backend.__name__.lower():
            # 导出 CasADi 函数
            self.init_fn = self.model.export_casadi_function(
                "initial_fn", target="initial"
            )
            self.continuous_fn = self.model.export_casadi_function(
                "continuous_fn", target="continuous"
            )
            self.step_fn = self.model.export_casadi_function(
                "step_fn", target="discrete"
            )
        elif "jax" in self.backend.__name__.lower():
            # JIT 编译
            self.init_fn = self.model.jit(target="initial")
            self.continuous_fn = self.model.jit(target="continuous")
            self.step_fn = self.model.jit(target="discrete")
        else:
            self.init_fn = self.model.initial_fn
            self.continuous_fn = self.model.continuous_fn
            self.step_fn = self.model.discrete_fn

        self._is_compiled = True
        print(
            f"[{self.backend.__name__}] Compilation finished in {time.time() - start_t:.4f}s"
        )

    def set_params(
        self,
        params: dict[
            str,
            int | float | list[float] | list[list[float]] | np.ndarray | Mou,
        ],
    ):
        """设置仿真参数"""
        if not self._is_compiled:
            self.compile()
        # 利用 Layout 将字典转为 flat vector
        # 注意: 传入的 value 应该是 backend 兼容的类型或 list/numpy
        # 这里做一个简单的预处理，确保 backend.vector 能接受
        bk_params = {}
        for k, v in params.items():
            bk_params[k] = self.backend.asarray(v)

        assert self.model is not None
        self.params_flat = self.model.build_p(bk_params)

    def set_input_callback(self, callback: InputCallback[Mou]):
        """
        设置每一步的输入回调。
        Args:
            callback: (t, last_y_dict) -> next_u_dict
        """
        self.input_callback = callback

    def set_termination_callback(self, callback: TerminationCallback[Mou]):
        """
        设置终止条件回调。
        Args:
            callback: (t, u_dict, x_dict, xd_dict, y_dict) -> bool
        """
        self.termination_callback = callback

    def run(self, t_end: float):
        """运行仿真"""
        if not self._is_compiled:
            self.compile()

        assert self.model is not None
        assert self.init_fn is not None
        assert self.continuous_fn is not None
        assert self.step_fn is not None

        if self.params_flat is None:
            # 尝试构建默认参数
            print("[Warning] Parameters not set, try default values.")
            self.params_flat = self.model.build_p({})

        # 1. 初始化
        # 调用初始化函数获取 x0, xd0
        x_curr, xd_curr = self.init_fn(self.params_flat)
        u_dict = self.input_callback(0.0, {}) if self.input_callback else {}
        u_curr = self.model.build_u(u_dict)

        # JAX 需要预热 JIT (可选，但为了计时准确建议做)
        if "jax" in self.backend.__name__.lower():
            self._warmup_jit(x_curr, xd_curr)

        t_curr = self.backend.asarray([0.0])
        steps = int(t_end / self.dt)

        # 初始化数据记录器
        self._init_data_buffer()

        # 准备初始输出 y (用于第一次回调)
        y_curr = self.continuous_fn(t_curr, x_curr, xd_curr, u_curr, self.params_flat)
        last_y_dict = self.model.get_y(y_curr)

        # 2. 循环
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total} steps"),
            TimeRemainingColumn(),
        ) as progress:
            task = progress.add_task(f"[Running {self.backend.__name__}]", total=steps)

            for i in range(steps):
                t_val = i * self.dt

                # A. 获取输入 (回调)
                if self.input_callback:
                    u_dict = self.input_callback(t_val, last_y_dict)
                else:
                    raise ExecutionError(
                        "Input callback not set.",
                        f"[{self.backend.__name__}] Executor: t={t_val:.4f}s",
                    )

                # 转换输入到 Flat
                u_bk = {k: self.backend.asarray(v) for k, v in u_dict.items()}
                u_flat = self.model.build_u(u_bk)

                # B. 执行一步
                x_next, xd_next, y_curr, mon_curr = self.step_fn(
                    t_curr, x_curr, xd_curr, u_flat, self.params_flat
                )

                # C. 数据记录
                # 这是一个耗时操作 (Unflatten + Append)，在极高性能场景下需要优化
                # 但对于普通仿真，Python 的开销是可以接受的
                self._record_frame(t_val, x_curr, u_flat, y_curr, mon_curr)

                # D. 准备下一帧
                # 解析 y 供回调使用
                last_y_dict = self.model.get_y(y_curr)

                x_curr = x_next
                xd_curr = xd_next
                t_curr = self.backend.vector([t_val + self.dt])

                progress.advance(task)

                if self.termination_callback:
                    termination = self.termination_callback(
                        t_val,
                        self.model.get_u(u_flat),
                        self.model.get_x(x_curr),
                        self.model.get_xd(xd_curr),
                        last_y_dict,
                    )
                    if termination:
                        print(f"Termination condition met at t={t_val:.4f}s, step {i}.")
                        break

    def save_parquet(self, filename: str = "simulation_data.parquet"):
        """将记录的数据保存为 Parquet 文件"""
        if not self._data_buffer:
            print("[Warning] No data to save.")
            return

        print(f"Saving data to {self.output_dir / filename}...")
        df = pl.DataFrame(self._data_buffer)
        save_path = self.output_dir / filename
        df.write_parquet(save_path)
        print(f"Data saved. Shape: {df.shape}")

    def get_dataframe(self) -> pl.DataFrame:
        """获取 Polars DataFrame"""
        return pl.DataFrame(self._data_buffer)

    def run_parallel(
        self,
        t_end: float,
        params_batch: dict[str, Any],
        initial_states_batch: dict[str, Any] | None = None,
    ):
        """
        [JAX Only] 执行并行仿真 (Batch Simulation)。

        Args:
            t_end: 结束时间
            params_batch: 参数字典。每个 value 必须是 (Batch, ...) 形状的数组。
                          Batch Size 由这些数组的第 0 维决定。
            initial_states_batch: (可选) 初始状态字典。用于蒙特卡洛设置不同的初值。
        """
        if "jax" not in self.backend.__name__.lower():
            raise NotImplementedError("run_parallel is only supported for JAX backend.")

        if not self._is_compiled:
            self.compile()

        assert self.model is not None

        # 1. 确定 Batch Size
        # 取第一个参数的长度
        first_key = next(iter(params_batch))
        batch_size = len(params_batch[first_key])
        print(f"[Executor] Starting parallel simulation. Batch Size: {batch_size}")

        # 2. 准备数据 (Dict -> Flat Batch)
        # 必须使用 jax.numpy 数组
        p_bk = {k: self.backend.asarray(v) for k, v in params_batch.items()}
        p_flat_batch = self.model.build_p_batched(p_bk)

        # 3. 初始化状态
        # (t, x, xd, u, p) -> (x, xd)
        # initial_fn 本身可能依赖参数 p (计算平衡点)
        # 我们对其进行 vmap
        init_fn_vmap = self.model.vmap("initial", batch_axes=(0,))
        x_curr, xd_curr = init_fn_vmap(p_flat_batch)

        # 如果用户覆盖了部分初始状态 (e.g. 随机初始位置)
        if initial_states_batch:
            # 这需要一点技巧：我们要修改 x_curr (Flat) 中的特定部分
            # 简单做法：解包 -> update -> 再打包
            # 但性能更好的是：使用 build_x_batched 生成覆盖层，然后 where 替换
            # V1 版本暂略，假设 initial_fn 足够
            pass

        # 4. 准备步进函数 (Vmapped)
        # step(t, x, xd, u, p)
        # axes: (None, 0, 0, 0, 0) -> t 共享, 其他 batch
        step_fn_vmap = self.model.vmap("discrete", batch_axes=(None, 0, 0, 0, 0))
        # 预热
        print("Warming up JIT (Parallel)...")
        t0 = self.backend.asarray([0.0])
        u0 = self.backend.zeros((batch_size, self.model.u_layout.total_size))
        step_fn_vmap(t0, x_curr, xd_curr, u0, p_flat_batch)

        # 5. 预分配结果内存 (Host Memory - Numpy)
        # 形状: (Steps, Batch, Dim)
        steps_count = int(t_end / self.dt)
        # 这里只存几个关键布局，monitor 可能很大，按需开启
        res_x = np.zeros(
            (steps_count, batch_size, self.model.x_layout.total_size), dtype=np.float32
        )
        res_y = np.zeros(
            (steps_count, batch_size, self.model.y_layout.total_size), dtype=np.float32
        )
        res_time = np.zeros(steps_count, dtype=np.float32)  # Time is shared

        # 6. 仿真循环
        t_curr = t0
        last_y_dict = {}  # 用于回调 (Batched)

        # JAX 放在 GPU 上，我们尽量减少 Host-Device 传输
        # 但如果有 Python Callback，每一步必须同步
        # 如果没有 Callback，我们可以用 jax.lax.scan 极速运行 (V2 Feature)

        start_time = time.time()
        for i in range(steps_count):
            t_val = i * self.dt
            res_time[i] = t_val

            # A. 输入回调 (Batched)
            if self.input_callback:
                # 传入的是 Batched Y Dict: {key: (Batch, Dim)}
                # 用户返回的必须是 Batched U Dict
                u_dict = self.input_callback(t_val, last_y_dict)
                u_bk = {k: self.backend.asarray(v) for k, v in u_dict.items()}
            else:
                u_bk = {}

            # 补全并扁平化
            # 我们需要一个 build_u_batched (Dict Batch -> Flat Batch)
            # 处理缺失 key 的逻辑同单例模式，这里简化
            u_flat = self.model.build_u_batched(u_bk)

            # B. 执行
            x_next, xd_next, y_curr, mon_curr = step_fn_vmap(
                t_curr, x_curr, xd_curr, u_flat, p_flat_batch
            )

            # C. 异步拷贝回 Host (Numpy)
            # 使用 np.array(jax_array) 会触发同步，这里我们每步都存
            # 对于极大规模，这里是瓶颈，应该用 lax.scan
            res_x[i] = np.array(x_curr)
            res_y[i] = np.array(y_curr)

            # D. 更新
            # 解析 y 供下一帧回调 (保持在 Device 上以加速)
            if self.input_callback:
                last_y_dict = self.model.get_y_batched(y_curr)

            x_curr = x_next
            xd_curr = xd_next
            t_curr = self.backend.asarray([t_val + self.dt])

        duration = time.time() - start_time
        print(f"Parallel sim finished. {steps_count} steps x {batch_size} instances.")
        print(
            f"Time: {duration:.4f}s. FPS: {(steps_count * batch_size) / duration:.0f}"
        )

        # 7. 数据打包 (To Polars Long Format)
        self._save_parallel_results(res_time, res_x, res_y, batch_size)

    def _save_parallel_results(self, t_arr, x_arr, y_arr, batch_size):
        """将 (Time, Batch, Dim) 数组转换为 Polars DataFrame (Long Format)"""
        assert self.model is not None

        # 这步如果不小心会很慢，需要利用 numpy 的 reshape技巧

        # 目标: [Time, BatchID, ...Cols...]
        total_rows = len(t_arr) * batch_size

        # 1. 构建 Time 列 (Repeat)
        # [0, 0, ..., 1, 1, ...]
        time_col = np.repeat(t_arr, batch_size)

        # 2. 构建 BatchID 列 (Tile)
        # [0, 1, ..., 0, 1, ...]
        batch_ids = np.tile(np.arange(batch_size), len(t_arr))

        data_dict = {"time": time_col, "batch_id": batch_ids}

        # 3. 展平数据列
        # x_arr shape: (T, B, D) -> reshape -> (T*B, D)
        # 注意 reshape order: 我们需要按 Time 主序还是 Batch 主序？
        # 上面的 time_col 是 T 主序 (0,0, 1,1)，所以 reshape 也应匹配

        def unpack(layout, arr_3d):
            arr_2d = arr_3d.reshape(-1, arr_3d.shape[-1])
            for path, entry in layout.items():
                sl = entry.global_slice
                # 提取列
                cols = arr_2d[:, sl]
                if entry.size == 1:
                    data_dict[path] = cols.flatten()
                else:
                    for i in range(entry.size):
                        data_dict[f"{path}[{i}]"] = cols[:, i]

        unpack(self.model.x_layout, x_arr)
        unpack(self.model.y_layout, y_arr)

        # 存入 buffer
        # 这里直接替换 _data_buffer，因为 run_parallel 是一次性操作
        self._data_buffer = data_dict

    # --- 内部辅助方法 ---

    def _warmup_jit(self, x: Mou, xd: Mou):
        """触发 JAX JIT 编译"""
        assert self.model is not None
        assert self.init_fn is not None
        assert self.continuous_fn is not None
        assert self.step_fn is not None

        print("[JAXBackend] Warming up JIT...")
        u0 = self.backend.zeros((self.model.u_layout.total_size,))
        t0 = self.backend.asarray([0.0])
        self.init_fn(self.params_flat)
        self.continuous_fn(t0, x, xd, u0, self.params_flat)
        self.step_fn(t0, x, xd, u0, self.params_flat)

    def _init_data_buffer(self):
        """初始化列式存储"""
        assert self.model is not None

        self._data_buffer = {"time": []}

        # 扫描所有 layout 的 path
        for layout in [
            self.model.x_layout,
            self.model.u_layout,
            self.model.y_layout,
            self.model.monitor_layout,
        ]:
            for path, entry in layout.items():
                # 如果变量是标量: "path"
                # 如果变量是向量 (3,): "path[0]", "path[1]", "path[2]"
                if entry.size == 1:
                    self._data_buffer[path] = []
                else:
                    for i in range(entry.size):
                        self._data_buffer[f"{path}[{i}]"] = []

    def _record_frame(
        self,
        t: float,
        x_flat: Mou,
        u_flat: Mou,
        y_flat: Mou,
        mon_flat: Mou,
    ):
        """记录单帧数据"""
        assert self.model is not None

        # 将 backend 数组转为 numpy/list
        # CasADi DM -> list, JAX Array -> list

        # 辅助函数: 提取 flat vector 的值并根据 Layout 存入 buffer
        def extract(layout: VectorLayout, flat_vec: Mou):
            # 将 flat_vec 转为 float list
            # JAX: np.array(vec).tolist()
            # CasADi: vec.full().flatten().tolist()
            if hasattr(flat_vec, "full"):  # CasADi
                vals = flat_vec.full().flatten().tolist()  # type: ignore
            else:  # JAX / Numpy
                vals = np.array(flat_vec).flatten().tolist()

            for path, entry in layout.items():
                sl = entry.global_slice
                subset = vals[sl]  # list slice

                if len(subset) == 1:
                    self._data_buffer[path].append(subset[0])
                else:
                    for i, v in enumerate(subset):
                        self._data_buffer[f"{path}[{i}]"].append(v)

        self._data_buffer["time"].append(t)
        extract(self.model.x_layout, x_flat)
        extract(self.model.u_layout, u_flat)
        extract(self.model.y_layout, y_flat)
        extract(self.model.monitor_layout, mon_flat)
