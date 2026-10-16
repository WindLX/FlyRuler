#include "native_resources.hpp"
#include "native_resources_config.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <new>
#include <stdexcept>
#include <string>

#ifndef FR_RESOURCE_EMBEDDED
#include <filesystem>
#include "vendor/miniz/miniz.h"
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif
#else
extern "C" const unsigned char FR_RESOURCE_DATA_START[];
extern "C" const unsigned char FR_RESOURCE_DATA_END[];
#endif

namespace flyruler {

void NativeResources::AlignedDelete::operator()(double* pointer) const noexcept {
    ::operator delete(pointer, std::align_val_t{64});
}

#ifndef FR_RESOURCE_EMBEDDED
namespace {
struct Archive {
    mz_zip_archive zip{};
    ~Archive() { mz_zip_reader_end(&zip); }
};

// Only the exact numeric NPY representation emitted with this model is accepted.
// Comparing the whole bounded header validates magic/version, dtype, byte order,
// order, shape and header length without evaluating a Python dictionary.
struct NumericEntry {
    const unsigned char* header;
    std::size_t header_size;
    unsigned char* data;
    std::size_t data_size;
};

std::size_t extract(void* opaque, mz_uint64 offset, const void* bytes, std::size_t size) {
    auto& entry = *static_cast<NumericEntry*>(opaque);
    if (offset > entry.header_size + entry.data_size ||
        size > entry.header_size + entry.data_size - offset) return 0;
    const auto* source = static_cast<const unsigned char*>(bytes);
    std::size_t prefix = 0;
    if (offset < entry.header_size) {
        prefix = std::min(size, entry.header_size - static_cast<std::size_t>(offset));
        if (std::memcmp(source, entry.header + offset, prefix) != 0) return 0;
    }
    if (prefix < size) {
        std::memcpy(entry.data + offset + prefix - entry.header_size,
                    source + prefix, size - prefix);
    }
    return size;
}

void read_entry(Archive& archive, const char* name, mz_uint32 expected_crc,
                NumericEntry& entry) {
    const int index = mz_zip_reader_locate_file(&archive.zip, name, nullptr, 0);
    mz_zip_archive_file_stat stat{};
    if (index < 0 || !mz_zip_reader_file_stat(&archive.zip, index, &stat)) {
        throw std::runtime_error(std::string("Missing native resource entry: ") + name);
    }
    if (stat.m_uncomp_size != entry.header_size + entry.data_size ||
        stat.m_crc32 != expected_crc) {
        throw std::runtime_error(std::string("Native resource identity/layout mismatch: ") + name);
    }
    if (!mz_zip_reader_extract_to_callback(&archive.zip, index, extract, &entry, 0)) {
        throw std::runtime_error(std::string("Invalid native resource NPY/ZIP data: ") + name);
    }
}
} // namespace
#endif

NativeResources::NativeResources(const std::string& path) {
    static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559,
                  "Native resource ABI requires IEEE-754 binary64");
    const std::uint16_t endian = 1;
    if (*reinterpret_cast<const unsigned char*>(&endian) != 1) {
        throw std::runtime_error("Native resource ABI v1 requires a little-endian target");
    }
#ifdef FR_RESOURCE_EMBEDDED
    (void)path;
    const auto* start = FR_RESOURCE_DATA_START;
    const auto* end = FR_RESOURCE_DATA_END;
    if (static_cast<std::size_t>(end - start) != FR_RESOURCE_COUNT * sizeof(double) ||
        reinterpret_cast<std::uintptr_t>(start) % 64 != 0) {
        throw std::runtime_error("Embedded native resource size/alignment mismatch");
    }
    data_ = reinterpret_cast<const double*>(start);
#else
    auto resolved = std::filesystem::u8path(path);
    if (resolved.empty()) {
#ifdef _WIN32
        std::wstring executable(32768, L'\0');
        const auto length = GetModuleFileNameW(nullptr, executable.data(),
                                             static_cast<DWORD>(executable.size()));
        if (length == 0 || length == executable.size())
            throw std::runtime_error("Cannot locate native resource executable");
        executable.resize(length);
        resolved = std::filesystem::path(executable).parent_path() / "native_resources.npz";
#elif defined(__linux__)
        resolved = std::filesystem::read_symlink("/proc/self/exe").parent_path() / "native_resources.npz";
#else
        throw std::runtime_error("An explicit native resource path is required on this platform");
#endif
    }
    Archive archive;
    // std::filesystem::path keeps Windows Unicode paths valid at the CRT boundary.
#ifdef _WIN32
    resolved = std::filesystem::absolute(resolved).lexically_normal().make_preferred();
    const auto native_path = resolved.native();
    if (native_path.rfind(L"\\\\?\\", 0) != 0) {
        resolved = native_path.rfind(L"\\\\", 0) == 0
            ? L"\\\\?\\UNC\\" + native_path.substr(2)
            : L"\\\\?\\" + native_path;
    }
    FILE* stream = _wfopen(resolved.c_str(), L"rb");
#else
    FILE* stream = std::fopen(resolved.c_str(), "rb");
#endif
    if (!stream) throw std::runtime_error("Cannot open native resource package: " + path);
    struct CloseFile { void operator()(FILE* file) const { std::fclose(file); } };
    std::unique_ptr<FILE, CloseFile> file(stream);
    if (!mz_zip_reader_init_cfile(&archive.zip, stream, 0, 0)) {
        throw std::runtime_error("Cannot parse native resource ZIP: " + path);
    }
    if (mz_zip_reader_get_num_files(&archive.zip) != 2) {
        throw std::runtime_error("Unexpected native resource ZIP inventory");
    }
    std::array<unsigned char, sizeof(FR_RESOURCE_IDENTITY) - 1> identity{};
    NumericEntry identity_entry{FR_IDENTITY_HEADER, sizeof(FR_IDENTITY_HEADER),
                                identity.data(), identity.size()};
    read_entry(archive, "identity.npy", FR_IDENTITY_CRC, identity_entry);
    if (std::memcmp(identity.data(), FR_RESOURCE_IDENTITY, identity.size()) != 0) {
        throw std::runtime_error("Native resource model identity mismatch");
    }
    storage_.reset(static_cast<double*>(::operator new(
        std::max<std::size_t>(1, FR_RESOURCE_COUNT) * sizeof(double), std::align_val_t{64})));
    NumericEntry values_entry{FR_VALUES_HEADER, sizeof(FR_VALUES_HEADER),
                              reinterpret_cast<unsigned char*>(storage_.get()),
                              FR_RESOURCE_COUNT * sizeof(double)};
    read_entry(archive, "values.npy", FR_VALUES_CRC, values_entry);
    data_ = storage_.get();
#endif
}

} // namespace flyruler
