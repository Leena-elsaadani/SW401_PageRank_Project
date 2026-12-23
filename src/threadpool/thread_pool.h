#pragma once

#include <cstddef>
#include <condition_variable>
#include <exception>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

namespace sw401 {
namespace threadpool {

// Persistent C++17 workers. Each ParallelFor call assigns one contiguous
// interval to each worker and returns only after all workers finish.
class ThreadPool {
public:
    explicit ThreadPool(std::size_t worker_count);
    ~ThreadPool();

    ThreadPool(const ThreadPool&) = delete;
    ThreadPool& operator=(const ThreadPool&) = delete;

    std::size_t Size() const noexcept { return workers_.size(); }

    void ParallelFor(std::size_t count,
                     const std::function<void(std::size_t, std::size_t, std::size_t)>& function);

private:
    void Worker(std::size_t worker_id);

    std::vector<std::thread> workers_;
    std::mutex dispatch_mutex_;
    std::mutex state_mutex_;
    std::condition_variable work_ready_;
    std::condition_variable work_done_;
    std::function<void(std::size_t, std::size_t, std::size_t)> function_;
    std::size_t count_ = 0;
    std::size_t generation_ = 0;
    std::size_t completed_ = 0;
    bool stopping_ = false;
    std::exception_ptr first_exception_;
};

}  // namespace threadpool
}  // namespace sw401
