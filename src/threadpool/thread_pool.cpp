#include "thread_pool.h"

#include <stdexcept>

namespace sw401 {
namespace threadpool {

ThreadPool::ThreadPool(std::size_t worker_count) {
    if (worker_count == 0) throw std::invalid_argument("Thread-pool worker count must be positive.");
    workers_.reserve(worker_count);
    try {
        for (std::size_t worker = 0; worker < worker_count; ++worker) {
            workers_.emplace_back(&ThreadPool::Worker, this, worker);
        }
    } catch (...) {
        {
            std::lock_guard<std::mutex> lock(state_mutex_);
            stopping_ = true;
        }
        work_ready_.notify_all();
        for (auto& worker : workers_) if (worker.joinable()) worker.join();
        throw;
    }
}

ThreadPool::~ThreadPool() {
    {
        std::lock_guard<std::mutex> lock(state_mutex_);
        stopping_ = true;
    }
    work_ready_.notify_all();
    for (auto& worker : workers_) if (worker.joinable()) worker.join();
}

void ThreadPool::ParallelFor(
    std::size_t count,
    const std::function<void(std::size_t, std::size_t, std::size_t)>& function) {
    if (!function) throw std::invalid_argument("Thread-pool work function must be set.");
    std::lock_guard<std::mutex> dispatch_lock(dispatch_mutex_);
    {
        std::lock_guard<std::mutex> lock(state_mutex_);
        if (stopping_) throw std::runtime_error("Cannot dispatch work to a stopped thread pool.");
        function_ = function;
        count_ = count;
        completed_ = 0;
        first_exception_ = nullptr;
        ++generation_;
    }
    work_ready_.notify_all();
    {
        std::unique_lock<std::mutex> lock(state_mutex_);
        work_done_.wait(lock, [&] { return completed_ == workers_.size(); });
        function_ = {};
        if (first_exception_) std::rethrow_exception(first_exception_);
    }
}

void ThreadPool::Worker(std::size_t worker_id) {
    std::size_t seen_generation = 0;
    for (;;) {
        std::function<void(std::size_t, std::size_t, std::size_t)> function;
        std::size_t count = 0;
        {
            std::unique_lock<std::mutex> lock(state_mutex_);
            work_ready_.wait(lock, [&] { return stopping_ || generation_ != seen_generation; });
            if (stopping_) return;
            seen_generation = generation_;
            function = function_;
            count = count_;
        }

        const std::size_t workers = workers_.size();
        const std::size_t base = count / workers;
        const std::size_t remainder = count % workers;
        const std::size_t begin = worker_id * base + std::min(worker_id, remainder);
        const std::size_t end = begin + base + (worker_id < remainder ? 1U : 0U);
        try {
            function(begin, end, worker_id);
        } catch (...) {
            std::lock_guard<std::mutex> lock(state_mutex_);
            if (!first_exception_) first_exception_ = std::current_exception();
        }
        {
            std::lock_guard<std::mutex> lock(state_mutex_);
            ++completed_;
            if (completed_ == workers) work_done_.notify_one();
        }
    }
}

}  // namespace threadpool
}  // namespace sw401
