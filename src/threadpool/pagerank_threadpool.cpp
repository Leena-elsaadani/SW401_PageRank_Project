#include "pagerank_threadpool.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <stdexcept>
#include <vector>

#include "thread_pool.h"

namespace sw401 {
namespace threadpool {

PageRankResult ComputePageRankThreadPool(const sequential::Graph& graph,
                                         double damping_factor,
                                         double tolerance,
                                         int max_iterations,
                                         std::size_t worker_count) {
    PageRankResult result;
    const std::size_t node_count = graph.NumNodes();
    if (node_count == 0) return result;
    if (!(damping_factor > 0.0 && damping_factor < 1.0))
        throw std::invalid_argument("Damping factor must be in the open interval (0, 1).");
    if (!(tolerance > 0.0)) throw std::invalid_argument("Tolerance must be positive.");
    if (max_iterations <= 0) throw std::invalid_argument("Maximum iteration count must be positive.");
    if (worker_count == 0) throw std::invalid_argument("Thread-pool worker count must be positive.");

    ThreadPool pool(worker_count);
    const double base_rank = (1.0 - damping_factor) / static_cast<double>(node_count);
    std::vector<double> previous(node_count, 1.0 / static_cast<double>(node_count));
    std::vector<double> current(node_count, 0.0);
    std::vector<double> partial(worker_count, 0.0);
    const auto start = std::chrono::steady_clock::now();

    for (int iteration = 1; iteration <= max_iterations; ++iteration) {
        std::fill(partial.begin(), partial.end(), 0.0);
        pool.ParallelFor(node_count, [&](std::size_t begin, std::size_t end, std::size_t worker) {
            double sum = 0.0;
            for (std::size_t node = begin; node < end; ++node)
                if (graph.OutDegree()[node] == 0) sum += previous[node];
            partial[worker] = sum;
        });
        double dangling_rank = 0.0;
        for (double value : partial) dangling_rank += value;
        const double dangling_share = damping_factor * dangling_rank / static_cast<double>(node_count);

        pool.ParallelFor(node_count, [&](std::size_t begin, std::size_t end, std::size_t) {
            for (std::size_t node = begin; node < end; ++node) {
                double incoming_sum = 0.0;
                for (std::size_t edge = graph.RowOffsets()[node]; edge < graph.RowOffsets()[node + 1]; ++edge) {
                    const std::size_t source = static_cast<std::size_t>(graph.ColumnIndices()[edge]);
                    const int degree = graph.OutDegree()[source];
                    if (degree > 0) incoming_sum += previous[source] / static_cast<double>(degree);
                }
                current[node] = base_rank + dangling_share + damping_factor * incoming_sum;
            }
        });

        std::fill(partial.begin(), partial.end(), 0.0);
        pool.ParallelFor(node_count, [&](std::size_t begin, std::size_t end, std::size_t worker) {
            double sum = 0.0;
            for (std::size_t node = begin; node < end; ++node)
                sum += std::abs(current[node] - previous[node]);
            partial[worker] = sum;
        });
        double error = 0.0;
        for (double value : partial) error += value;
        result.iterations = iteration;
        result.error = error;
        if (error < tolerance) {
            result.ranks = current;
            result.elapsed_ms = std::chrono::duration<double, std::milli>(
                std::chrono::steady_clock::now() - start).count();
            return result;
        }
        previous.swap(current);
        std::fill(current.begin(), current.end(), 0.0);
    }
    result.ranks = previous;
    result.elapsed_ms = std::chrono::duration<double, std::milli>(
        std::chrono::steady_clock::now() - start).count();
    return result;
}

}  // namespace threadpool
}  // namespace sw401
