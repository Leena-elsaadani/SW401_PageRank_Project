#pragma once

#include <cstddef>
#include <vector>

namespace sw401 {
namespace mpi {

// A rank's incoming-edge CSR rows, plus metadata for remote source vertices.
struct Partition {
    int rank = 0;
    int process_count = 1;
    std::size_t global_node_count = 0;
    std::size_t local_start = 0;
    std::size_t local_end = 0;
    // Shared ownership map, including the final global_node_count boundary.
    std::vector<std::size_t> ownership_boundaries;
    std::vector<std::size_t> row_offsets;
    std::vector<int> column_indices;
    std::vector<int> local_out_degree;
    std::vector<int> ghost_vertices;
    std::vector<int> ghost_owner_ranks;
    std::vector<int> ghost_out_degree;

    std::size_t LocalNodeCount() const noexcept { return local_end - local_start; }
    std::size_t LocalEdgeCount() const noexcept { return column_indices.size(); }
    std::size_t GhostCount() const noexcept { return ghost_vertices.size(); }
};

}  // namespace mpi
}  // namespace sw401
