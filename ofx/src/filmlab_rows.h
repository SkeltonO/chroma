#pragma once
#include <algorithm>
#include <thread>
#include <vector>
#ifdef __APPLE__
#include <dispatch/dispatch.h>
#endif

namespace filmlab {
template<class Pass>
inline void runRows(int width, int height, Pass &pass) {
    // Leave headroom for Resolve and avoid scheduling tiny preview jobs.
    static const unsigned hw = std::thread::hardware_concurrency();
    const int workers = (int)std::clamp(hw / 2, 1u, 8u);
    const int chunks = std::min({workers, height, 1 + (int)((size_t)width * height / 65536)});
    if (chunks <= 1) {
        pass(0, height);
        return;
    }
    auto chunk = [&](size_t c) {
        pass(height * c / chunks, height * (c + 1) / chunks);
    };
#ifdef __APPLE__
    // Synchronous dispatch keeps the captured frame alive through completion.
    dispatch_apply_f(chunks, DISPATCH_APPLY_AUTO, &chunk, [](void *ctx, size_t c) {
        (*static_cast<decltype(chunk) *>(ctx))(c);
    });
#else
    std::vector<std::thread> pool;
    try {
        for (int c = 1; c < chunks; ++c) pool.emplace_back(chunk, c);
        chunk(0);
    } catch (...) {
        for (auto &t : pool) t.join();
        throw;
    }
    for (auto &t : pool) t.join();
#endif
}
} // namespace filmlab
