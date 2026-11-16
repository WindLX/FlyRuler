#include "flyruler_model.hpp"
#include <array>
#include <cassert>
#include <cfenv>
#include <iostream>

int main(int argc, char** argv) {
    using Model = FlyRulerModel;
#ifdef TEST_EXTERNAL_RESOURCES
    Model model(argv[1]);
#else
    Model model;
#endif
    std::array<double, Model::N_X> x{}, result{};
    std::array<double, Model::N_XD> xd{};
    std::array<double, Model::N_P> p{};
    std::array<double, Model::N_U> u{};
    model.initialize(x, xd, p);
    // Observation, effect and history expressions deliberately contain invalid logs.
    // A continuous-flow call must never execute any of those roots.
    std::feclearexcept(FE_ALL_EXCEPT);
    model.flow(0.0, x, xd, u, p, 0.25, result);
    assert(!(std::fetestexcept(FE_INVALID | FE_DIVBYZERO)));
    assert(result[0] == 1.0 && x[0] == 0.5 && xd[0] == 3.0);
    std::cout << "{\"flow\":" << result[0] << "}\n";
}
