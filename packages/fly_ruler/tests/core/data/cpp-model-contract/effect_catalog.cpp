#include "MODEL_HEADER"
#include <iostream>

using Model = MODEL_TYPE;

int main() {
    const auto catalog = Model::effect_catalog();
    std::cout << "{\"catalog\":";
    if (catalog) {
        std::cout << '{';
        bool first = true;
        for (const auto& entry : *catalog) {
            if (!first) std::cout << ',';
            first = false;
            std::cout << '"' << entry.path << "\":\"" << entry.group << '"';
        }
        std::cout << '}';
    } else {
        std::cout << "null";
    }
    const auto& e = Model::layout().space(Model::VariableSpace::effects);
    std::cout << ",\"n_e\":" << Model::N_E << ",\"retained\":[";
    bool first = true;
    for (const auto& item : e.variables) {
        if (!first) std::cout << ',';
        first = false;
        std::cout << '"' << item.path << '"';
    }
    std::cout << "]}";
}
