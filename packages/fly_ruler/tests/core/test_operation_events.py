"""编译报告交付稳定的事件快照，而不是调用方字典的活动视图。"""

from fly_ruler_core.operation import CompilationEvent


def test_event_details_are_unchanged_when_the_source_mapping_changes() -> None:
    details: dict[str, str | int | float | bool] = {"source": "compiled", "cost": 3}
    event = CompilationEvent("lowering", "completed", details=details)
    details["source"] = "overwritten"
    assert event.details == {"source": "compiled", "cost": 3}
