// Test-only oracle: configure the calling thread and already-created OpenMP workers.
#include "DENORMAL_HEADER"
#include <omp.h>
#include <cfenv>

extern "C" unsigned read_csr() { return _mm_getcsr(); }
extern "C" void write_csr(unsigned value) { _mm_setcsr(value); }

thread_local unsigned worker_original;
extern "C" void seed_workers(unsigned* seeded) {
    #pragma omp parallel num_threads(2)
    {
        const int tid = omp_get_thread_num();
        worker_original = _mm_getcsr();
        const unsigned control = (worker_original & ~0xe07fu) | (tid ? 0x2040u : 0u);
        _mm_setcsr(control);
        seeded[tid] = _mm_getcsr();
    }
}
extern "C" void read_workers(unsigned* result) {
    #pragma omp parallel num_threads(2)
    { result[omp_get_thread_num()] = _mm_getcsr(); }
}
extern "C" void restore_workers() {
    #pragma omp parallel num_threads(2)
    { _mm_setcsr(worker_original); }
}

extern "C" int guard_contract() {
    using Inherit = probe_policy::DenormalPolicy<probe_policy::DenormalMode::inherit>;
    using Flush = probe_policy::DenormalPolicy<probe_policy::DenormalMode::flush_to_zero>;
    const auto original = _mm_getcsr();
    const auto start = (original & ~0xe07fu) | 0x2000u; // downward, no sticky flags
    _mm_setcsr(start);
    {
        const Inherit policy;
        auto scope = policy.scoped();
        if (_mm_getcsr() != start) return 1;
    }
    try {
        const Flush policy;
        auto scope = policy.scoped();
        const auto inside = _mm_getcsr();
        if ((inside & 0x8040u) != 0x8040u) return 2;
        if ((inside & ~0x8040u) != start) return 3;
        {
            const Inherit inherit;
            auto nested = inherit.scoped();
            if (_mm_getcsr() != inside) return 4;
            const Flush again;
            auto also = again.scoped();
        }
        if (_mm_getcsr() != inside) return 5;
        std::feraiseexcept(FE_DIVBYZERO);
        throw std::runtime_error("normal C++ unwinding");
    } catch (const std::runtime_error&) {}
    const auto after = _mm_getcsr();
    if ((after & ~0x3fu) != (start & ~0x3fu)) return 6;
    if ((after & 0x4u) == 0) return 7; // new divide-by-zero sticky flag survives
    _mm_setcsr(original);
    return 0;
}
extern "C" void set_worker_modes(unsigned mode, unsigned* saved) {
    #pragma omp parallel num_threads(2)
    {
        const int tid = omp_get_thread_num();
        const auto current = _mm_getcsr();
        saved[tid] = current;
        _mm_setcsr((current & ~0x8040u) | mode);
    }
}
extern "C" void restore_worker_modes(const unsigned* saved) {
    #pragma omp parallel num_threads(2)
    { _mm_setcsr(saved[omp_get_thread_num()]); }
}
