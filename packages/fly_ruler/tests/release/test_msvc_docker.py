"""Windows Docker 调度边界，以及可在本机独立复现的数值/搬迁验收。"""

import json
import subprocess
import sys
from unittest.mock import patch

import fly_ruler_core as fr
import pytest
import verify_msvc
from windows_msvc import acceptance


def test_linux_daemon_is_rejected_before_build(tmp_path):
    with (
        patch(
            "verify_msvc.subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, stdout="linux\n"),
        ) as run,
        pytest.raises(RuntimeError, match="not Windows"),
    ):
        verify_msvc.verify(
            tmp_path / "report", image="test:msvc", base_image=None, isolation=None
        )
    assert run.call_count == 1
    assert not (tmp_path / "report").exists()


@pytest.mark.parametrize("succeeded", [True, False])
def test_container_exports_report_and_preserves_failures(tmp_path, succeeded):
    calls = []
    output = tmp_path / "report"

    def run(command, **kwargs):
        calls.append(command)
        if command[1] == "info":
            return subprocess.CompletedProcess(command, 0, stdout="windows\n")
        if command[1] == "cp":
            (output / "report.json").write_text(
                json.dumps(
                    {
                        "platform": "Windows",
                        "status": "passed" if succeeded else "failed",
                        "cases": [{"status": "passed"}] * 4,
                    }
                )
            )
        return subprocess.CompletedProcess(
            command, 1 if command[1] == "run" and not succeeded else 0
        )

    with patch("verify_msvc.subprocess.run", side_effect=run):
        arguments = dict(
            image="test:msvc", base_image="test:windows", isolation="hyperv"
        )
        if succeeded:
            verify_msvc.verify(output, **arguments)
        else:
            with pytest.raises(RuntimeError, match="retained for diagnosis"):
                verify_msvc.verify(output, **arguments)
    build = next(c for c in calls if c[1] == "build")
    assert build[-1] == str(verify_msvc.PACKAGE)
    assert "WINDOWS_IMAGE=test:windows" in build
    run_command = next(c for c in calls if c[1] == "run")
    assert run_command[run_command.index("--network") + 1] == "none"
    assert "--mount" not in run_command and "--volume" not in run_command
    assert any(c[1] == "rm" for c in calls) == succeeded
    assert (output / "image-build.log").is_file()
    assert (output / "acceptance.log").is_file()


def test_compiler_verdict_requires_both_msvc_languages():
    acceptance.assert_msvc(
        "The C compiler identification is MSVC 19.44\n"
        "The CXX compiler identification is MSVC 19.44\n"
    )
    with pytest.raises(AssertionError, match="CXX"):
        acceptance.assert_msvc(
            "The C compiler identification is MSVC 19.44\n"
            "The CXX compiler identification is GNU 16\n"
        )


@pytest.mark.skipif(
    sys.platform != "linux", reason="Explicit Linux rehearsal, not MSVC"
)
@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
@pytest.mark.parametrize("batch_size", [None, 2])
def test_acceptance_model_and_fresh_process_contract_on_linux(
    mode, batch_size, tmp_path
):
    reference = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        acceptance.system(), target=fr.targets.casadi
    )
    report = acceptance.verify_case(
        tmp_path,
        reference,
        mode,
        batch_size,
        fr.targets.NativeBuildOptions(parallel_jobs=2),
        require_msvc=False,
    )
    assert report == {"mode": mode, "batch_size": batch_size, "status": "passed"}


def test_container_context_is_package_scoped_and_excludes_host_binaries():
    context = verify_msvc.PACKAGE
    dockerfile = verify_msvc.DOCKERFILE.read_text()
    ignore = verify_msvc.DOCKERFILE.with_name("Dockerfile.dockerignore").read_text()
    assert context.name == "fly_ruler"
    assert 'COPY ["rust/", "C:/src/rust/"]' in dockerfile
    assert 'COPY ["python/", "C:/src/python/"]' in dockerfile
    for pattern in ("**/*.so", "**/*.pyd", "**/target/**", "**/.git/**"):
        assert pattern in ignore
    entrypoint = verify_msvc.DOCKERFILE.with_name("entrypoint.cmd").read_text()
    assert 'set "CC=cl"' in entrypoint
    assert 'set "CXX=cl"' in entrypoint
    assert "VsDevCmd.bat -arch=x64 -host_arch=x64" in entrypoint
    assert "binutils\\w64devkit\\bin;%PATH%" not in entrypoint
