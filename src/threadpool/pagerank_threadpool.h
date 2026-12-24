#pragma once

#include <cstddef>
#include <vector>

#include "../sequential/graph.h"

namespace sw401 {
namespace threadpool {

struct PageRankResult {
    std::vector<double> ranks;
    int iterations = 0;
    double error = 0.0;
    double elapsed_ms = 0.0;
};

PageRankResult ComputePageRankThreadPool(const sequential::Graph& graph,
                                         double damping_factor = 0.85,
                                         double tolerance = 1e-8,
                                         int max_iterations = 100,
                                         std::size_t worker_count = 4);

}  // namespace threadpool
}  // namespace sw401
