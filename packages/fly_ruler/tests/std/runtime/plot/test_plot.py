"""Python Plot语义、呈现往返、Record与真实HTTP回归。"""

import json
import socket
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
import polars as pl
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core import runtime, targets
from fly_ruler_std.runtime import plot
from fly_ruler_std.runtime.plot.data import _display, _nearest
from fly_ruler_std.runtime.plot.model import CurveData
from fly_ruler_std.runtime.record import Loader


def make_view():
    view = plot.View()
    panel = view.panel("altitude", title="Altitude", x_link="time")
    panel.line("base.h", x=[0, 1, 2], y=[1, 3, 2], color_group="base")
    view.panel("speed").line("base.v", x=[0, 1], y=[4, 5], color_group="base")
    return view


def get(url):
    with urlopen(url, timeout=5) as response:
        return response.read()


def test_arrays_are_snapshots_and_ids_global():
    view = make_view()
    x = np.array([2.0, 0.0, 1.0])
    view.panel("xy").line("xy", x=x, y=[3, 4, np.nan])
    x[:] = 99
    presentation, curves = view.snapshot()
    assert curves["xy"].x.tolist() == [2, 0, 1]
    assert not curves["xy"].x.flags.writeable
    assert presentation.curves["base.h"].color == presentation.curves["base.v"].color
    with pytest.raises(ValueError, match="Duplicate panel"):
        view.panel("xy")
    with pytest.raises(ValueError, match="duplicate curve"):
        view.panel("new").line("xy", x=[1], y=[2])
    with pytest.raises(ValueError, match="one-dimensional"):
        view.panel("bad").line("bad", x=[1, 2], y=[2])


def test_presentation_python_roundtrip_atomic_apply():
    view = make_view()
    value = plot.Presentation(
        columns=1,
        panels=[plot.PanelConfig(id="merged", curves=["base.h"], title="Comparison")],
        curves={
            "base.h": plot.CurveStyle(
                label="new", color="#123456", marker=True, step="end"
            )
        },
    )
    namespace = {}
    exec(value.python(), namespace)
    assert namespace["presentation"] == value
    view.apply(value)
    assert view.presentation.panels[0].id == "merged"
    assert view.presentation.panels[1].curves == ["base.v"]
    old = view.presentation
    with pytest.raises(ValueError, match="Missing curves"):
        view.apply(
            plot.Presentation(panels=[plot.PanelConfig(id="bad", curves=["missing"])])
        )
    assert view.presentation == old
    with pytest.raises(ValueError, match="Duplicate"):
        plot.Presentation(
            panels=[
                plot.PanelConfig(id="a", curves=["x"]),
                plot.PanelConfig(id="b", curves=["x"]),
            ]
        )


def test_panel_handles_after_apply_reject_removed_panels_atomically():
    view = plot.View()
    removed = view.panel("old")
    surviving = view.panel("keep")
    removed.line("existing.old", x=[0, 1], y=[0, 1])
    surviving.line("existing.keep", x=[0, 1], y=[2, 3])
    view.apply(
        plot.Presentation(
            panels=[
                plot.PanelConfig(id="merged", curves=["existing.old"]),
                plot.PanelConfig(id="keep", curves=["existing.keep"]),
            ]
        )
    )
    before, data = view.snapshot()
    with pytest.raises(ValueError, match="Unknown panel: old"):
        removed.line("pending", x=[0, 1], y=[4, 5], color_group="rejected")
    after, unchanged_data = view.snapshot()
    assert after == before
    assert unchanged_data.keys() == data.keys()
    assert all(unchanged_data[key] is curve for key, curve in data.items())
    # A retained panel handle stays usable, and the failed call did not reserve its id.
    surviving.line("pending", x=[0, 1], y=[4, 5])
    assert view.presentation.panels[1].curves == ["existing.keep", "pending"]


def test_peak_gap_and_nonmonotonic_xy_display():
    x = np.arange(1_000_000, dtype=float)
    y = np.sin(x / 1000)
    y[12345] = 1000
    y[33333:33340] = np.nan
    curve = CurveData(x, y)
    sampled = np.frombuffer(_display(curve, 800), dtype="<f8").reshape(-1, 2)
    assert np.nanmax(sampled[:, 1]) == 1000
    assert np.isnan(sampled[:, 1]).any()
    finite = sampled[np.isfinite(sampled).all(axis=1)]
    assert np.all(np.diff(finite[:, 0]) > 0)
    assert len(sampled) < 10_000
    detailed = np.frombuffer(_display(curve, 800, 12340, 12350), dtype="<f8").reshape(
        -1, 2
    )
    assert 1000 in detailed[:, 1]
    assert _nearest(curve, 12345)["index"] == 12345
    xy = CurveData(np.array([0.0, 3.0, 1.0, 4.0]), np.array([4.0, 2.0, 1.0, 0.0]))
    assert np.frombuffer(_display(xy, 100), dtype="<f8").reshape(-1, 2)[
        :, 0
    ].tolist() == [0, 3, 1, 4]
    # Segment crosses the viewport although neither endpoint is inside.
    crossing = np.frombuffer(_display(xy, 100, 1.2, 1.5), dtype="<f8").reshape(-1, 2)
    assert len(crossing) >= 2


def test_loader_without_model_and_batches(tmp_path):
    pl.DataFrame(
        {
            "time": [0.0, 1.0, 0.0, 1.0],
            "step": [0, 1, 0, 1],
            "batch": [0, 0, 1, 1],
            "y:Root::h": [1.0, 2.0, 3.0, 4.0],
        }
    ).write_parquet(tmp_path / "simulation_data.parquet")
    (tmp_path / "simulation_data_metadata.json").write_text("{}")
    loader = Loader(tmp_path)
    view = plot.View()
    panel = view.panel("h")
    with pytest.raises(ValueError, match="Specify batch"):
        panel.record_line("h", source=loader, y="y:Root::h")
    panel.record_line("h", source=loader, y="y:Root::h", batch=1)
    assert view.snapshot()[1]["h"].y.tolist() == [3, 4]
    with pytest.raises(ValueError, match="requires"):
        loader.get_y("Root::h")


def test_real_http_export_errors_and_lifecycle(capsys):
    view = make_view()
    with plot.start(view, open_browser=False, print_url=False):
        assert not capsys.readouterr().err
    with plot.start(view, open_browser=False) as server:
        assert capsys.readouterr().err.splitlines() == [
            "Starting Plot server...",
            f"Plot URL: {server.url}",
        ]
        desc = json.loads(get(server.url + "/api/view"))
        assert desc["encoding"] == "float64-le-xy"
        assert desc["curves"]["base.h"]["points"] == 3
        data = np.frombuffer(
            get(server.url + "/api/series?id=base.h&width=100"), dtype="<f8"
        ).reshape(-1, 2)
        assert data[:, 1].tolist() == [1, 3, 2]
        exact = json.loads(get(server.url + "/api/series?id=base.h&exact=1&x=1"))
        assert exact == {"index": 1, "x": 1.0, "y": 3.0}
        request = Request(
            server.url + "/api/presentation/python",
            data=json.dumps(desc["presentation"]).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        code = get(request).decode()
        assert "plot.Presentation" in code
        assert b"<html" in get(server.url).lower()
        for path, status in (
            ("/api/catalog", 404),
            ("/api/series?id=unknown", 404),
            ("/api/series?id=base.h&width=0", 400),
            ("/assets/missing.js", 404),
        ):
            with pytest.raises(HTTPError) as error:
                get(server.url + path)
            assert error.value.code == status
        # Later additions do not mutate an existing server snapshot.
        view.panel("late").line("late", x=[0], y=[0])
        assert "late" not in json.loads(get(server.url + "/api/view"))["curves"]
        port = int(server.url.rsplit(":", 1)[1])
        with pytest.raises(OSError):
            plot.start(make_view(), port=port, open_browser=False)
    server.close()
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", port))


def test_recorder_memory_matches_saved_layout(tmp_path):
    from fly_ruler_std.runtime.record import Recorder

    @fr.block
    def State():
        state = fr.state("position", (1,))
        fr.dynamics({state: state * 0})
        fr.output("value", state)

    @fr.system
    def System():
        instance = State("body")
        fr.export(value=instance.value)

    model_program = compilation.prepare(System.build("Root"))
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    recorder = Recorder(model, tmp_path)
    recorder.record(0, 0.0, x=[1.0])
    recorder.record(1, 1.0, x=[2.0])
    view = plot.View()
    view.panel("state").record_line("position", source=recorder, y="x:position")
    assert view.snapshot()[1]["position"].y.tolist() == [1, 2]
    recorder.record(2, 2.0, x=[3.0])
    assert view.snapshot()[1]["position"].y.tolist() == [1, 2]
    assert not list(tmp_path.glob("*.parquet"))


def test_positive_domain_metadata_and_logarithmic_limits():
    view = plot.View()
    panel = view.panel("mixed")
    panel.line("mixed", x=[-2, 0, 0.1, 10, 100, 1000], y=[1, 2, 3, 4, 5, np.nan])
    panel.line("negative", x=[-2, 0], y=[1, 2])
    panel.line("empty", x=[], y=[])
    with plot.start(view, open_browser=False) as server:
        curves = json.loads(get(server.url + "/api/view"))["curves"]
    assert curves["mixed"]["xmin"] == -2
    assert curves["mixed"]["xmax"] == 1000
    assert curves["mixed"]["positive_xmin"] == 0.1
    assert curves["mixed"]["positive_xmax"] == 100
    for key in ("negative", "empty"):
        assert curves[key]["positive_xmin"] is None
        assert curves[key]["positive_xmax"] is None
    for low, high in ((0, 10), (-1, 10), (None, 0)):
        with pytest.raises(ValueError, match="must be positive"):
            plot.PanelConfig(id="log", x_scale="log", x_min=low, x_max=high)
    assert plot.PanelConfig(id="log", x_scale="log", x_min=0.01, x_max=200).x_max == 200
