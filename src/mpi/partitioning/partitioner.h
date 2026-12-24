#pragma once

#include "partition.h"
#include "graph.h"

#include <cstddef>
#include <utility>

namespace sw401 {
namespace mpi {

// Return the half-open contiguous ownership interval for rank.
std::pair<std::size_t, std::size_t> CalculateOwnershipRange(
    std::size_t global_node_count, int process_count, int rank);

// Return the owning rank for a valid global vertex ID.
int DetermineOwnerRank(std::size_t global_node_count, int process_count,
                       std::size_t global_vertex);

// Pick contiguous destination ranges whose edge counts are as even as possible.
std::vector<std::size_t> BuildEdgeBalancedBoundaries(const sequential::Graph& graph,
                                                      int process_count);
int DetermineOwnerRank(const std::vector<std::size_t>& boundaries,
                       std::size_t global_vertex);

// Extract locally owned destination rows and metadata needed for remote sources.
Partition BuildPartition(const sequential::Graph& graph, int process_count, int rank);
Partition BuildEdgeBalancedPartition(const sequential::Graph& graph,
                                     const std::vector<std::size_t>& boundaries, int rank);

}  // namespace mpi
}  // namespace sw401
