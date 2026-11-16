#include "flyruler_model.hpp"
#include <array>
#include <cassert>
#include <cmath>
#include <iomanip>
#include <iostream>

int main() {
    // The new default-value feature must not add a file requirement to raw callers.
    FlyRulerModel model;
    std::array<double, FlyRulerModel::N_X> x{1.0}, next{};
    std::array<double, FlyRulerModel::N_XD> xd{}, nextd{};
    std::array<double, FlyRulerModel::N_U> u{};
    std::array<double, FlyRulerModel::N_P> p{3.0};
    std::array<double, FlyRulerModel::N_Y> y{};
    std::array<double, FlyRulerModel::N_E> effects{};
    model.discrete(0, x.data(), xd.data(), u.data(), p.data(), next.data(),
                   nextd.data(), y.data(), effects.data());
    assert(std::abs(next[0] - 1.03) < 1e-12);
    bool missing = false;
    try { model.initialize(x, xd, p); }
    catch (const std::logic_error&) { missing = true; }
    assert(missing && x[0] == 1.0 && p[0] == 3.0);
    std::cout << std::setprecision(17) << "{\"raw\":" << next[0] << "}\n";
}
