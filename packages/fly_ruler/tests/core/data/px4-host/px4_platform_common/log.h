#pragma once
#include <cstdio>
#define PX4_INFO(...) do { std::printf(__VA_ARGS__); std::putchar('\n'); } while (false)
#define PX4_WARN(...) PX4_INFO(__VA_ARGS__)
#define PX4_ERR(...) PX4_INFO(__VA_ARGS__)
