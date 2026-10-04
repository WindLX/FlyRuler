from __future__ import annotations

from fly_ruler_std import runtime
from fly_ruler_std.runtime import env, loop, record


def test_loop_facade_exports_only_supported_runtime_api() -> None:
    expected = {
        "SimulationContext",
        "LoopTask",
        "SyncLoop",
        "AsyncRealtimeLoop",
        "TaskMode",
        "OverrunPolicy",
        "LoopStats",
        "make_discrete_model_task",
        "run_sync",
        "run_async_realtime",
    }

    assert set(loop.__all__) == expected
    assert expected <= vars(loop).keys()
    assert not ({"TaskFn", "StopWhen", "DEFAULT_STAGE_ORDER"} & vars(loop).keys())


def test_record_facade_exports_only_supported_record_api() -> None:
    expected = {"Recorder", "AsyncRecorder", "Loader", "RecordSample"}
    internal_types = {
        "ArrayLike",
        "JsonObject",
        "JsonValue",
        "RecordArray",
        "RecordKind",
        "RecordValue",
        "DropPolicy",
    }

    assert set(record.__all__) == expected
    assert expected <= vars(record).keys()
    assert not (internal_types & vars(record).keys())


def test_environment_facade_has_one_public_entry_and_hides_adapter_details() -> None:
    expected = {
        "State",
        "FlyRulerEnv",
        "FlyRulerVectorizedEnv",
        "NumpyEnv",
        "JaxEnv",
        "JaxVectorizedEnv",
        "CasADiEnv",
        "CasADiVectorizedEnv",
        "TorchEnv",
        "TorchVectorizedEnv",
    }
    assert set(env.__all__) == expected
    assert expected <= vars(env).keys()
    assert not expected & vars(runtime).keys()
    assert (
        not {
            "EnvironmentRuntime",
            "ScalarFactory",
            "scalar_runtime",
            "batch_runtime",
            "EnvSpec",
            "Transition",
        }
        & vars(env).keys()
    )
