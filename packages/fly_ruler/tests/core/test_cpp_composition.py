"""真实同进程链接：同名工程、异维数模型、资源和多实例不能相互污染。"""

from __future__ import annotations

import os
import shutil
import subprocess

import fly_ruler_core as fr
import pytest


def _program(gain: float, dimension: int):
    @fr.block
    def Plant():
        x = fr.state("x", dimension, default=[1.0] * dimension)
        memory = fr.dstate("memory", 1, default=[0.25])
        gain_parameter = fr.param("gain", default=gain)
        derivative = -gain_parameter * x
        if gain == 1.5:
            derivative = derivative - x * x
        fr.dynamics({x: derivative})
        fr.next_step({memory: memory + 1.0})
        fr.output("value", x + memory)
        fr.effect("load", gain_parameter * x)

    @fr.system
    def System():
        plant = Plant("plant")
        fr.export(value=plant.value)

    return fr.compiler.prepare(
        System.build("Root"), settings=fr.ModelSettings(dt=0.02, integrator="rk4")
    )


@pytest.mark.parametrize(
    "modes",
    [
        ("embedded", "embedded"),
        ("external_npz", "external_npz"),
        ("embedded", "external_npz"),
    ],
)
def test_link_relocated_models_and_execute_isolated_instances(tmp_path, modes):
    projects = []
    # The display project name and the model path deliberately stay identical.
    for index, (gain, dim, mode) in enumerate(
        ((0.5, 1, modes[0]), (1.5, 1, modes[1]), (2.0, 2, "embedded"))
    ):
        original = tmp_path / f"original-{index}"
        project = fr.projects.export(
            _program(gain, dim),
            target=fr.targets.CppTarget(resource_mode=mode),
            output_dir=original,
        )
        moved = fr.artifacts.save(project, output_dir=tmp_path / f"model-{index}")
        shutil.rmtree(original)
        projects.append(fr.artifacts.read_project(moved))

    source = """#include <array>
#include <cmath>
#include <memory>
#include <thread>
#include <stdexcept>
#include <iostream>
"""
    for index, project in enumerate(projects):
        source += f"#include <{project.description.cpp.header}>\n"
        source += f"using M{index} = {project.description.cpp.model_type};\n"
    source += r"""
void check(bool value) { if (!value) throw std::runtime_error("model isolation"); }
template<class M> struct Instance {
    std::unique_ptr<M> model;
    std::array<double,M::N_X> x{}, next{};
    std::array<double,M::N_XDOT> dx{};
    std::array<double,M::N_XD> xd{}, nextd{};
    std::array<double,M::N_U> u{};
    std::array<double,M::N_P> p{};
    std::array<double,M::N_Y> y{};
    std::array<double,M::N_E> e{};
    explicit Instance(std::unique_ptr<M> value) : model(std::move(value)) {
        model->initialize(x,xd,p);
    }
    void evaluate(double gain, double quadratic=0) {
        model->continuous(0,x,xd,u,p,dx,nextd,y,e);
        for (std::size_t i=0;i<x.size();++i) {
            check(std::abs(dx[i]+gain*x[i]+quadratic*x[i]*x[i])<1e-12);
            check(std::abs(y[i]-x[i]-xd[0])<1e-12);
            check(std::abs(e[i]-gain*x[i])<1e-12);
        }
    }
    void step(double gain, double quadratic=0) {
        const auto before=x;
        const double h=xd[0], dt=M::settings().dt;
        model->discrete(0,x,xd,u,p,next,nextd,y,e);
        for (std::size_t i=0;i<x.size();++i) {
            auto rhs=[&](double v){return -gain*v-quadratic*v*v;};
            const double k1=rhs(before[i]);
            const double k2=rhs(before[i]+dt*k1/2);
            const double k3=rhs(before[i]+dt*k2/2);
            const double k4=rhs(before[i]+dt*k3);
            const double expected=before[i]+dt*(k1+2*k2+2*k3+k4)/6;
            check(std::abs(next[i]-expected)<1e-12);
            check(std::abs(y[i]-next[i]-h)<1e-12);
        }
        check(nextd[0]==h+1);
        x=next; xd=nextd;
    }
};
int main(int argc,char** argv) {
"""
    for index, project in enumerate(projects):
        argument = (
            f"argv[{index + 1}]"
            if project.description.cpp.constructor == "resource_path"
            else ""
        )
        source += (
            f"auto make{index}=[&](){{"
            f"return std::make_unique<M{index}>({argument});}};\n"
        )
    source += r"""
    Instance<M0> a(make0()), second(make0());
    Instance<M1> b(make1());
    Instance<M2> c(make2());
    a.evaluate(.5); b.evaluate(1.5,1); c.evaluate(2.0);
    a.x.fill(3.0); a.p[0]=.75; a.step(.75);
    second.evaluate(.5); b.evaluate(1.5,1);
    std::thread left([&]{for(int i=0;i<100;++i) a.evaluate(.75);});
    std::thread right([&]{for(int i=0;i<100;++i) second.evaluate(.5);});
    std::thread other([&]{for(int i=0;i<100;++i) b.evaluate(1.5,1);});
    left.join();right.join();other.join();
    a.model.reset(); second.step(.5); b.step(1.5,1); c.step(2.0);
"""
    if modes == ("external_npz", "external_npz"):
        source += r"""
    bool rejected=false;
    try { M1 wrong(argv[1]); } catch(const std::runtime_error&) {rejected=true;}
    check(rejected);b.evaluate(1.5,1);
"""
    source += 'std::cout<<"isolated";\n}\n'
    (tmp_path / "main.cpp").write_text(source)
    cmake = """cmake_minimum_required(VERSION 3.20)
project(composition LANGUAGES C CXX)
find_package(Threads REQUIRED)
"""
    for index, project in enumerate(projects):
        cmake += f'add_subdirectory("{project.output_dir}" model-{index}-build)\n'
    cmake += (
        "add_executable(probe main.cpp)\n"
        "target_link_libraries(probe PRIVATE Threads::Threads "
    )
    cmake += " ".join(p.description.library_target for p in projects) + ")\n"
    (tmp_path / "CMakeLists.txt").write_text(cmake)
    build = tmp_path / "build"
    for command in (
        ["cmake", "-S", str(tmp_path), "-B", str(build)],
        ["cmake", "--build", str(build), "--target", "probe", "--parallel", "2"],
    ):
        subprocess.run(command, check=True, capture_output=True, text=True)
    executable = next(build.rglob("probe" + (".exe" if os.name == "nt" else "")))
    arguments = [str(executable)]
    for project in projects:
        arguments.append(
            str(project.artifact.file(fr.artifacts.ArtifactFile.NATIVE_RESOURCES))
            if project.description.cpp.constructor == "resource_path"
            else "unused"
        )
    result = subprocess.run(arguments, check=True, capture_output=True, text=True)
    assert result.stdout == "isolated"


def test_native_modules_keep_models_and_instances_independent(tmp_path):
    """不同 native 扩展同进程加载，绑定复用不共享可写工作区或状态。"""
    from concurrent.futures import ThreadPoolExecutor

    context = fr.OperationContext(store=tmp_path / "store", verbosity="quiet")
    targets = [
        fr.compiler.compile(
            _program(gain, 1),
            target=fr.targets.NativeTarget(resource_mode=mode),
            context=context,
        )
        for gain, mode in [(0.5, "embedded"), (1.5, "external_npz")]
    ]
    models = [
        fr.runtime.bind(targets[0]),
        fr.runtime.bind(targets[1]),
        fr.runtime.bind(targets[0]),
    ]

    def evaluate(index):
        model = models[index]
        x, xd, u, p = (
            model.x.build(),
            model.xd.build(),
            model.u.build(),
            model.p.default(),
        )
        x[:] = index + 1
        expected = [-0.5, -7.0, -1.5][index]
        for _ in range(20):
            result = model.continuous_fn(0.0, x, xd, u, p)
            assert float(model.to_numpy(result.xdot).reshape(-1)[0]) == expected

    with ThreadPoolExecutor(max_workers=3) as executor:
        list(executor.map(evaluate, range(3)))


def test_resource_free_kernels_link_with_separate_memory_apis(tmp_path):
    """无资源 ABI 同样隔离 CasADi 内存/便利表入口，不只隔离资源 ABI。"""
    projects = []
    for nonlinear in (False, True):

        @fr.block
        def Plant(*, nonlinear: bool = nonlinear):
            x = fr.state("x", 1)
            fr.dynamics({x: x * x if nonlinear else -x})
            fr.output("value", x)

        @fr.system
        def System():
            fr.export(value=Plant("plant").value)

        projects.append(
            fr.projects.export(
                fr.compiler.prepare(System.build("Root")),
                target=fr.targets.CppTarget(),
                output_dir=tmp_path / str(nonlinear),
            )
        )
    source = "#include <array>\n"
    cmake = "cmake_minimum_required(VERSION 3.20)\nproject(pair LANGUAGES C CXX)\n"
    for index, project in enumerate(projects):
        assert project.description.resource_mode == "none"
        source += f"#include <{project.description.cpp.header}>\n"
        source += f"using M{index} = {project.description.cpp.model_type};\n"
        cmake += f'add_subdirectory("{project.output_dir}" model-{index})\n'
    source += """int main() {
    M0 a; M1 b;
    std::array<double,1> x{2}, da{}, db{}, ya{}, yb{};
    a.continuous(0,x,{},{},{},da,{},ya,{});
    b.continuous(0,x,{},{},{},db,{},yb,{});
    return da[0]==-2 && db[0]==4 && ya[0]==2 && yb[0]==2 ? 0 : 1;
}
"""
    cmake += "add_executable(probe main.cpp)\ntarget_link_libraries(probe PRIVATE "
    cmake += " ".join(p.description.library_target for p in projects) + ")\n"
    (tmp_path / "main.cpp").write_text(source)
    (tmp_path / "CMakeLists.txt").write_text(cmake)
    build = tmp_path / "build"
    for command in [
        ["cmake", "-S", str(tmp_path), "-B", str(build)],
        ["cmake", "--build", str(build), "--target", "probe", "--parallel", "2"],
    ]:
        subprocess.run(command, check=True, capture_output=True, text=True)
    executable = next(build.rglob("probe" + (".exe" if os.name == "nt" else "")))
    subprocess.run([str(executable)], check=True, capture_output=True, text=True)
