#pragma once

#include <cstddef>
#include <memory>
#include <string>

namespace FLYRULER_RESOURCE_NAMESPACE {

// Ownership is local to the model/module, never a mutable current-model pointer.
class NativeResources {
public:
    explicit NativeResources(const std::string& path = {});
    const double* data() const noexcept { return data_; }
    NativeResources(const NativeResources&) = delete;
    NativeResources& operator=(const NativeResources&) = delete;

private:
    struct AlignedDelete {
        void operator()(double* pointer) const noexcept;
    };
    std::unique_ptr<double, AlignedDelete> storage_;
    const double* data_ = nullptr;
};

} // namespace FLYRULER_RESOURCE_NAMESPACE
