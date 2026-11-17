#include "MODEL_HEADER"
using Model = MODEL_TYPE;
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <new>
#include <limits>
#include <thread>
#include <vector>

static std::atomic<std::size_t> allocations{0};
void* operator new(std::size_t n) {
    ++allocations;
    if (void* p = std::malloc(n ? n : 1)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

using Buffer = Model::Buffer;
using VariableSpace = Model::VariableSpace;
using ExpressionRoot = Model::ExpressionRoot;
using ArgumentContract = Model::ArgumentContract;

void text(std::string_view value) {
    constexpr char hex[] = "0123456789abcdef";
    std::cout << '"';
    for (unsigned char c : value) {
        if (c == '"' || c == '\\') std::cout << '\\' << char(c);
        else if (c < 32) std::cout << "\\u00" << hex[c >> 4] << hex[c & 15];
        else std::cout << char(c);
    }
    std::cout << '"';
}
template<class R, class F> void list(const R& values, F emit) {
    bool first = true;
    std::cout << '[';
    for (const auto& value : values) {
        if (!first) std::cout << ',';
        first = false;
        emit(value);
    }
    std::cout << ']';
}
template<class R> void numbers(const R& values) {
    list(values, [](const auto& value) { std::cout << value; });
}
void root(const ExpressionRoot& value) {
    std::cout << '['; text(value.block_path); std::cout << ',';
    text(value.kind); std::cout << ','; text(value.name); std::cout << ']';
}
void argument(const ArgumentContract& value) {
    std::cout << "{\"name\":"; text(value.name);
    std::cout << ",\"space\":" << int(value.space) << ",\"shape\":";
    numbers(value.shape);
    std::cout << ",\"dtype\":"; text(value.dtype);
    std::cout << ",\"unit\":"; text(value.unit);
    std::cout << ",\"accepts_shared\":" << value.accepts_shared_shape << '}';
}
Buffer view(std::vector<double>& value) { return {value.data(), value.size()}; }
template<class F> void invalid(F action) {
    bool rejected = false;
    try { action(); } catch (const std::invalid_argument&) { rejected = true; }
    assert(rejected);
}
template<class F> void unknown(F action) {
    bool rejected = false;
    try { action(); } catch (const std::out_of_range&) { rejected = true; }
    assert(rejected);
}
int main(int argc, char** argv) {
    std::cout << std::boolalpha << std::setprecision(17) << std::showpoint;
    assert(Model::execution().version == 1);
    assert(Model::execution().entry("flow").available);
    const auto& settings = Model::settings();
    const auto& layout = Model::layout();
    const auto& generation = Model::generation();
    // Querying facts requires neither an instance nor a runtime JSON reader.
    std::cout << "{\"settings\":{\"dt\":" << settings.dt << ",\"integrator\":";
    text(settings.integrator); std::cout << ",\"so3_integrator\":";
    text(settings.so3_integrator); std::cout << "},\"name\":"; text(layout.name);
    std::cout << ",\"spaces\":";
    list(layout.spaces, [](const auto& space) {
        std::cout << "{\"id\":" << int(space.id) << ",\"kind\":"; text(space.kind);
        std::cout << ",\"size\":" << space.total_size << ",\"variables\":";
        list(space.variables, [](const auto& info) {
            std::cout << "{\"name\":"; text(info.name); std::cout << ",\"path\":";
            text(info.path); std::cout << ",\"kind\":"; text(info.kind);
            std::cout << ",\"shape\":"; numbers(info.shape);
            std::cout << ",\"start\":" << info.start << ",\"size\":" << info.size;
            std::cout << ",\"dtype\":"; text(info.dtype);
            std::cout << ",\"unit\":"; text(info.unit);
            std::cout << ",\"description\":"; text(info.description);
            std::cout << ",\"has_default\":" << info.has_default;
            std::cout << ",\"manifold\":"; text(info.manifold);
            std::cout << ",\"representation\":"; text(info.representation);
            std::cout << '}';
        });
        std::cout << '}';
    });
    std::cout << ",\"order\":"; list(layout.execution_order, text);
    std::cout << ",\"pairs\":";
    list(layout.state_pairs, [](const auto& pair) {
        std::cout << '['; text(pair.storage->path); std::cout << ',';
        numbers(pair.storage->shape); std::cout << ','; numbers(pair.tangent->shape);
        std::cout << ']';
    });
    std::cout << ",\"entries\":";
    list(Model::execution().entries, [](const auto& entry) {
        std::cout << "{\"name\":"; text(entry.name);
        std::cout << ",\"available\":" << entry.available << ",\"symbol\":";
        text(entry.symbol); std::cout << ",\"arguments\":";
        list(entry.arguments, argument); std::cout << ",\"results\":";
        list(entry.results, argument); std::cout << ",\"time\":"; text(entry.time_semantics);
        std::cout << ",\"duration\":"; text(entry.duration_constraint); std::cout << '}';
    });
    std::cout << ",\"generation\":{\"program_key\":"; text(generation.program_key);
    std::cout << ",\"plan_key\":"; text(generation.plan_key);
    std::cout << ",\"project_key\":"; text(generation.project_key);
    std::cout << ",\"kind\":"; text(generation.kind);
    std::cout << ",\"name\":"; text(generation.name);
    std::cout << ",\"library_target\":"; text(generation.library_target);
    std::cout << ",\"module_name\":"; text(generation.module_name);
    std::cout << ",\"cmake_minimum\":"; text(generation.cmake_minimum);
    std::cout << ",\"build_system\":"; text(generation.build_system);
    std::cout << ",\"cxx_standard\":" << generation.cxx_standard;
    std::cout << ",\"resource_abi_version\":" << generation.resource_abi_version;
    std::cout << ",\"resource_mode\":"; text(generation.resource_mode);
    std::cout << ",\"denormal_mode\":"; text(generation.denormal_mode);
    std::cout << ",\"generator_version\":"; text(generation.generator_version);
    std::cout << ",\"casadi_version\":"; text(generation.casadi_version);
    std::cout << ",\"source_target_key\":"; text(generation.source_target_key);
    std::cout << ",\"enabled\":" << generation.optimization.enabled << ",\"removed\":";
    list(generation.optimization.removed_roots, root);
    std::cout << ",\"entries\":";
    list(generation.optimization.entries, [](const auto& entry) {
        std::cout << '['; text(entry.entry); std::cout << ','; text(entry.strategy);
        std::cout << ',' << entry.total << ',' << entry.retained() << ',';
        list(entry.roots, root); std::cout << ']';
    });
    std::cout << ",\"blocks\":";
    list(generation.block_decisions, [](const auto& block) {
        std::cout << '['; text(block.path); std::cout << ','; text(block.mode);
        std::cout << ','; text(block.source); std::cout << ','; text(block.reason);
        std::cout << ',' << block.cost << ',' << block.budget << ',' << block.pruned << ']';
    });
    std::cout << '}';

#ifdef TEST_EXTERNAL_RESOURCES
    Model left(argv[1]), right(argv[1]);
#else
    Model left, right;
#endif
    std::vector<double> x(Model::N_X), xd(Model::N_XD), p(Model::N_P), u(Model::N_U);
    std::vector<double> x_next(Model::N_X), xd_next(Model::N_XD), y(Model::N_Y);
    std::vector<double> effects(Model::N_E), xdot(Model::N_XDOT), constrained(Model::N_X);
    std::vector<double> observed(Model::N_Y);
    std::vector<double> rx(Model::N_X), rxd(Model::N_XD), rp(Model::N_P), ry(Model::N_Y);
    std::vector<double> rx_next(Model::N_X), rxd_next(Model::N_XD);
    std::vector<double> flowed(Model::N_X), zero(Model::N_X), raw(Model::N_X);
    std::array<std::vector<double>, 3> flows{flowed, flowed, flowed};
    const auto before = allocations.load();
    left.initialize(view(x), view(xd), view(p));
    right.initialize(view(rx), view(rxd), view(rp));
    left.continuous(0, view(x), view(xd), view(u), view(p), view(xdot), view(xd_next), view(y), view(effects));
    left.constrain(0, view(x), view(xd), view(u), view(p), view(constrained));
    left.discrete(0, view(x), view(xd), view(u), view(p), view(x_next), view(xd_next), view(y), view(effects));
    right.discrete(0, view(rx), view(rxd), view(u), view(rp), view(rx_next), view(rxd_next), view(ry), view(effects));
#ifdef TEST_HAS_OBSERVE
    left.observe(0, view(x), view(xd), view(u), view(p), view(observed));
#endif
    const std::array<double, 3> durations{0.0037, Model::settings().dt, 0.25};
    for (std::size_t i = 0; i < durations.size(); ++i)
        left.flow(0.31, view(x), view(xd), view(u), view(p), durations[i], view(flows[i]));
    left.flow(0.31, view(x), view(xd), view(u), view(p), durations[0], view(raw));
    assert(raw == flows[0]);
    left.flow(0, view(x), view(xd), view(u), view(p), 0.0, view(zero));
    assert(zero == x); // Includes unnormalized SO3 data; neither RHS nor constraint is run.
    left.flow(0, view(x), view(xd), view(u), view(p), -0.0, view(zero));
    const auto after = allocations.load();
    assert(before == after);
    assert(x_next == rx_next && y == ry);
    std::cout << ",\"initial\":["; numbers(x); std::cout << ','; numbers(xd);
    std::cout << ','; numbers(p); std::cout << "],\"xdot\":"; numbers(xdot);
    std::cout << ",\"flows\":"; list(flows, [](const auto& value) { numbers(value); });
    std::cout << ",\"constrained\":"; numbers(constrained);
    std::cout << ",\"observe\":"; numbers(observed);
    std::cout << ",\"step\":["; numbers(x_next); std::cout << ','; numbers(xd_next);
    std::cout << ','; numbers(y); std::cout << ','; numbers(effects); std::cout << ']';

    const auto original_x = x, original_xd = xd, original_p = p;
    for (double bad : {-1.0, std::numeric_limits<double>::infinity(),
                       -std::numeric_limits<double>::infinity(), std::numeric_limits<double>::quiet_NaN()}) {
        std::fill(flowed.begin(), flowed.end(), 123.0);
        invalid([&] { left.flow(0, view(x), view(xd), view(u), view(p), bad, view(flowed)); });
        for (double value : flowed) assert(value == 123.0);
    }
    // Each thread uses an already constructed instance and caller-owned buffers.
    // Alternating durations/input states makes shared workspace contamination visible.
    auto exercise = [&](Model& model, std::vector<double> state, double duration) {
        std::vector<double> expected(Model::N_X), output(Model::N_X);
        model.flow(0.31, view(state), view(xd), view(u), view(p), duration, view(expected));
        for (int i = 0; i < 500; ++i) {
            model.flow(0.31, view(state), view(xd), view(u), view(p), duration, view(output));
            assert(output == expected);
        }
    };
    auto other = x;
    if (!other.empty()) other[0] += 0.125;
    std::thread a(exercise, std::ref(left), x, 0.0037);
    std::thread b(exercise, std::ref(right), other, 0.25);
    a.join(); b.join();
    assert(x == original_x && xd == original_xd && p == original_p);

    unknown([] { Model::variable(VariableSpace::x, "missing"); });
    unknown([] { Model::layout().space(VariableSpace::none); });
    unknown([] { Model::execution().entry("missing"); });
    invalid([] { Buffer(nullptr, 1); });
    invalid([&] { left.initialize(VariableSpace::u, view(u)); });
    std::vector<double> wrong_x(Model::N_X + 1);
    invalid([&] { left.discrete(0, view(wrong_x), view(xd), view(u), view(p), view(x_next), view(xd_next), view(y), view(effects)); });
    invalid([&] { left.flow(0, view(wrong_x), view(xd), view(u), view(p), 0.0, view(flowed)); });
    invalid([&] { left.flow(0, view(x), view(xd), view(u), view(p), 0.0, view(wrong_x)); });
    std::vector<double> wrong(Model::N_P + 1);
    std::fill(x.begin(), x.end(), 99.0);
    invalid([&] { left.initialize(view(x), view(xd), view(wrong)); });
    for (double value : x) assert(value == 99.0); // Failed preflight has no partial reset.
    left.initialize(VariableSpace::x, view(x));
    if (p.size()) {
        const auto& space = layout.space(VariableSpace::p);
        const auto& info = space.variables[0];
        std::vector<double> value(info.size, 17.0);
        space.set(info.path, view(p), view(value));
        for (double number : space.read(info.path, view(p))) assert(number == 17.0);
        right.initialize(VariableSpace::p, view(rp));
        left.initialize(VariableSpace::p, view(p));
        assert(p == rp);
        invalid([&] { space.read(info.path, view(wrong)); });
    }
    std::cout << ",\"allocations\":" << after - before << "}\n";
}
