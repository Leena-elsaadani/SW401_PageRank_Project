#include "partitioner.h"

#include <algorithm>
#include <map>
#include <stdexcept>

namespace sw401 {
namespace mpi {
namespace {

void ValidateProcess(int process_count, int rank) {
    if (process_count <= 0) {
        throw std::invalid_argument("process_count must be positive");
    }
    if (rank < 0 || rank >= process_count) {
        throw std::invalid_argument("rank must be in [0, process_count)");
    }
}

}  // namespace

std::pair<std::size_t, std::size_t> CalculateOwnershipRange(
    std::size_t global_node_count, int process_count, int rank) {
    ValidateProcess(process_count, rank);
    const std::size_t processes = static_cast<std::size_t>(process_count);
    const std::size_t current_rank = static_cast<std::size_t>(rank);
    const std::size_t base = global_node_count / processes;
    const std::size_t remainder = global_node_count % processes;
    const std::size_t start = current_rank * base + std::min(current_rank, remainder);
    const std::size_t count = base + (current_rank < remainder ? 1U : 0U);
    return {start, start + count};
}

int DetermineOwnerRank(std::size_t global_node_count, int process_count,
                       std::size_t global_vertex) {
    ValidateProcess(process_count, 0);
    if (global_vertex >= global_node_count) {
        throw std::invalid_argument("global_vertex is outside the graph");
    }
    const std::size_t processes = static_cast<std::size_t>(process_count);
    const std::size_t base = global_node_count / processes;
    const std::size_t remainder = global_node_count % processes;
    // The first remainder ranks own base+1 vertices. Handle N<P (base == 0).
    const std::size_t larger_prefix = (base + 1) * remainder;
    std::size_t owner = 0;
    if (global_vertex < larger_prefix) {
        owner = global_vertex / (base + 1);
    } else {
        // This branch is reachable only when base is nonzero.
        owner = remainder + (global_vertex - larger_prefix) / base;
    }
    return static_cast<int>(owner);
}

std::vector<std::size_t> BuildEdgeBalancedBoundaries(const sequential::Graph& graph,
                                                      int process_count) {
    if (process_count <= 0) throw std::invalid_argument("process_count must be positive");
    const auto& offsets = graph.RowOffsets();
    const std::size_t nodes = graph.NumNodes();
    const std::size_t edges = graph.NumEdges();
    std::vector<std::size_t> boundaries(static_cast<std::size_t>(process_count) + 1, 0);
    boundaries.back() = nodes;
    for (int rank = 1; rank < process_count; ++rank) {
        // The first destination whose cumulative incoming edges meet the target
        // gives contiguous ranges and avoids splitting a destination's CSR row.
        const std::size_t target = (edges / static_cast<std::size_t>(process_count)) *
                                   static_cast<std::size_t>(rank) +
                                   ((edges % static_cast<std::size_t>(process_count)) *
                                    static_cast<std::size_t>(rank)) /
                                       static_cast<std::size_t>(process_count);
        const auto it = std::lower_bound(offsets.begin(), offsets.end(), target);
        const std::size_t boundary = std::min(nodes, static_cast<std::size_t>(it - offsets.begin()));
        boundaries[static_cast<std::size_t>(rank)] =
            std::max(boundaries[static_cast<std::size_t>(rank - 1)], boundary);
    }
    return boundaries;
}

int DetermineOwnerRank(const std::vector<std::size_t>& boundaries,
                       std::size_t global_vertex) {
    if (boundaries.size() < 2 || global_vertex >= boundaries.back())
        throw std::invalid_argument("global_vertex is outside ownership boundaries");
    const auto it = std::upper_bound(boundaries.begin() + 1, boundaries.end(), global_vertex);
    return static_cast<int>(it - boundaries.begin() - 1);
}

Partition BuildPartition(const sequential::Graph& graph, int process_count, int rank) {
    ValidateProcess(process_count, rank);
    const std::size_t node_count = graph.NumNodes();
    std::vector<std::size_t> boundaries(static_cast<std::size_t>(process_count) + 1);
    for (int p = 0; p < process_count; ++p)
        boundaries[static_cast<std::size_t>(p)] = CalculateOwnershipRange(node_count, process_count, p).first;
    boundaries.back() = node_count;
    return BuildEdgeBalancedPartition(graph, boundaries, rank);
}

Partition BuildEdgeBalancedPartition(const sequential::Graph& graph,
                                     const std::vector<std::size_t>& boundaries, int rank) {
    if (boundaries.size() < 2 || rank < 0 || static_cast<std::size_t>(rank) + 1 >= boundaries.size())
        throw std::invalid_argument("invalid ownership boundaries or rank");
    for (std::size_t i = 1; i < boundaries.size(); ++i)
        if (boundaries[i] < boundaries[i - 1]) throw std::invalid_argument("ownership boundaries must be nondecreasing");
    const int process_count = static_cast<int>(boundaries.size() - 1);
    const std::size_t node_count = graph.NumNodes();
    if (boundaries.front() != 0 || boundaries.back() != node_count)
        throw std::invalid_argument("ownership boundaries must cover the graph");
    const auto range = std::make_pair(boundaries[static_cast<std::size_t>(rank)],
                                      boundaries[static_cast<std::size_t>(rank) + 1]);
    const auto& graph_offsets = graph.RowOffsets();
    const auto& graph_columns = graph.ColumnIndices();
    const auto& graph_degrees = graph.OutDegree();
    Partition partition;
    partition.rank = rank;
    partition.process_count = process_count;
    partition.global_node_count = node_count;
    partition.local_start = range.first;
    partition.local_end = range.second;
    partition.ownership_boundaries = boundaries;
    partition.row_offsets.reserve(partition.LocalNodeCount() + 1);
    partition.row_offsets.push_back(0);

    std::map<int, int> ghosts;
    for (std::size_t vertex = range.first; vertex < range.second; ++vertex) {
        const std::size_t begin = graph_offsets[vertex];
        const std::size_t end = graph_offsets[vertex + 1];
        partition.column_indices.insert(partition.column_indices.end(),
                                        graph_columns.begin() + static_cast<std::ptrdiff_t>(begin),
                                        graph_columns.begin() + static_cast<std::ptrdiff_t>(end));
        partition.row_offsets.push_back(partition.column_indices.size());
        partition.local_out_degree.push_back(graph_degrees[vertex]);
        for (std::size_t edge = begin; edge < end; ++edge) {
            const int source = graph_columns[edge];
            const auto source_id = static_cast<std::size_t>(source);
            const int owner = DetermineOwnerRank(boundaries, source_id);
            if (owner != rank) {
                ghosts.emplace(source, owner);
            }
        }
    }

    for (const auto& ghost : ghosts) {
        partition.ghost_vertices.push_back(ghost.first);
        partition.ghost_owner_ranks.push_back(ghost.second);
        partition.ghost_out_degree.push_back(graph_degrees[static_cast<std::size_t>(ghost.first)]);
    }
    return partition;
}

}  // namespace mpi
}  // namespace sw401
