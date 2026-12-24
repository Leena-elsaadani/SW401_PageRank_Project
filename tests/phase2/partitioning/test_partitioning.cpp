#include "partitioner.h"

#include <cstdio>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

void Check(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

sw401::sequential::Graph MakeGraph(std::size_t nodes,
                                  const std::vector<std::pair<int, int>>& edges) {
    static int sequence = 0;
    const std::string path = "/tmp/sw401_partition_graph_" + std::to_string(sequence++) + ".txt";
    {
        std::ofstream output(path);
        if (!output) throw std::runtime_error("could not create temporary graph");
        for (const auto& edge : edges) output << edge.first << ' ' << edge.second << '\n';
    }
    sw401::sequential::Graph graph(nodes);
    graph.LoadFromEdgeList(path);
    std::remove(path.c_str());
    return graph;
}

void CheckRanges() {
    const std::vector<std::pair<std::size_t, std::size_t>> even = {{0,3},{3,6},{6,9},{9,12}};
    for (int rank = 0; rank < 4; ++rank)
        Check(sw401::mpi::CalculateOwnershipRange(12, 4, rank) == even[rank], "12/4 range mismatch");
    const std::vector<std::pair<std::size_t, std::size_t>> uneven = {{0,3},{3,6},{6,8},{8,10}};
    for (int rank = 0; rank < 4; ++rank)
        Check(sw401::mpi::CalculateOwnershipRange(10, 4, rank) == uneven[rank], "10/4 range mismatch");
    const std::vector<std::pair<std::size_t, std::size_t>> sparse = {{0,1},{1,2},{2,3},{3,3},{3,3}};
    for (int rank = 0; rank < 5; ++rank)
        Check(sw401::mpi::CalculateOwnershipRange(3, 5, rank) == sparse[rank], "3/5 range mismatch");
    Check(sw401::mpi::CalculateOwnershipRange(0, 3, 2) == std::make_pair(std::size_t{0}, std::size_t{0}),
          "empty graph range mismatch");
    Check(sw401::mpi::DetermineOwnerRank(10, 4, 0) == 0 &&
          sw401::mpi::DetermineOwnerRank(10, 4, 3) == 1 &&
          sw401::mpi::DetermineOwnerRank(10, 4, 6) == 2 &&
          sw401::mpi::DetermineOwnerRank(10, 4, 9) == 3, "owner mapping mismatch");
}

void CheckExhaustiveOwnership() {
    const std::vector<std::pair<std::size_t, int>> cases = {
        {0, 1}, {1, 1}, {3, 5}, {5, 2}, {10, 4}, {12, 4}, {17, 6}};
    for (const auto& test_case : cases) {
        const std::size_t nodes = test_case.first;
        const int processes = test_case.second;
        std::vector<int> ownership_count(nodes, 0);
        for (int rank = 0; rank < processes; ++rank) {
            const auto range = sw401::mpi::CalculateOwnershipRange(nodes, processes, rank);
            if (range.first < range.second) {
                Check(range.first < nodes && range.second <= nodes, "ownership range exceeds graph bounds");
                Check(sw401::mpi::DetermineOwnerRank(nodes, processes, range.first) == rank,
                      "first vertex of range maps to wrong rank");
                Check(sw401::mpi::DetermineOwnerRank(nodes, processes, range.second - 1) == rank,
                      "last vertex of range maps to wrong rank");
                for (std::size_t vertex = range.first; vertex < range.second; ++vertex) {
                    ++ownership_count[vertex];
                    Check(sw401::mpi::DetermineOwnerRank(nodes, processes, vertex) == rank,
                          "mapped owner does not match containing range");
                }
            }
        }
        for (std::size_t vertex = 0; vertex < nodes; ++vertex) {
            Check(ownership_count[vertex] == 1, "global vertex is not owned exactly once");
            const int owner = sw401::mpi::DetermineOwnerRank(nodes, processes, vertex);
            const auto range = sw401::mpi::CalculateOwnershipRange(nodes, processes, owner);
            Check(range.first <= vertex && vertex < range.second,
                  "owner mapping points outside its ownership range");
        }
    }
}

void CheckEdgeBalancedRanges() {
    const auto graph = MakeGraph(8, {{0,0},{1,0},{2,0},{3,0},{4,0},{5,1},{6,1},{7,2}});
    const auto boundaries = sw401::mpi::BuildEdgeBalancedBoundaries(graph, 2);
    Check(boundaries.size() == 3 && boundaries.front() == 0 && boundaries.back() == 8,
          "edge-balanced boundaries must cover all destination vertices");
    const auto first = sw401::mpi::BuildEdgeBalancedPartition(graph, boundaries, 0);
    const auto second = sw401::mpi::BuildEdgeBalancedPartition(graph, boundaries, 1);
    Check(first.LocalEdgeCount() == 5 && second.LocalEdgeCount() == 3,
          "edge-balanced partition must keep whole incoming rows and balance this fixture");
    for (int vertex = 0; vertex < 8; ++vertex) {
        const int owner = sw401::mpi::DetermineOwnerRank(boundaries, static_cast<std::size_t>(vertex));
        const auto& part = owner == 0 ? first : second;
        Check(static_cast<std::size_t>(vertex) >= part.local_start &&
              static_cast<std::size_t>(vertex) < part.local_end,
              "edge-balanced owner lookup must match the partition range");
    }
}

void CheckLocalRowsAndGhostConsistency(const sw401::sequential::Graph& graph,
                                       int process_count) {
    const auto& original_offsets = graph.RowOffsets();
    const auto& original_columns = graph.ColumnIndices();
    const auto& original_degrees = graph.OutDegree();
    for (int rank = 0; rank < process_count; ++rank) {
        const auto partition = sw401::mpi::BuildPartition(graph, process_count, rank);
        Check(partition.ghost_vertices.size() == partition.ghost_owner_ranks.size(),
              "ghost vertex and owner metadata sizes differ");
        Check(partition.ghost_vertices.size() == partition.ghost_out_degree.size(),
              "ghost vertex and out-degree metadata sizes differ");
        for (std::size_t i = 0; i < partition.GhostCount(); ++i) {
            const int ghost = partition.ghost_vertices[i];
            Check(ghost >= 0 && static_cast<std::size_t>(ghost) < graph.NumNodes(),
                  "ghost ID is outside global graph");
            Check(partition.ghost_owner_ranks[i] != rank,
                  "ghost is owned by the local rank");
            Check(sw401::mpi::DetermineOwnerRank(graph.NumNodes(), process_count,
                                                  static_cast<std::size_t>(ghost)) ==
                      partition.ghost_owner_ranks[i],
                  "ghost metadata owner does not match ownership mapping");
            Check(partition.ghost_out_degree[i] == original_degrees[static_cast<std::size_t>(ghost)],
                  "ghost out-degree does not match original graph");
        }

        Check(partition.row_offsets.size() == partition.LocalNodeCount() + 1,
              "local CSR offset count mismatch");
        Check(!partition.row_offsets.empty(), "local CSR row offsets must not be empty");
        Check(partition.row_offsets[0] == 0, "local CSR offsets must start at zero");
        Check(partition.row_offsets.back() == partition.column_indices.size(),
              "local CSR final offset must equal the source count");
        Check(partition.LocalEdgeCount() == partition.column_indices.size(),
              "local edge count helper must match the source vector size");
        Check(partition.local_out_degree.size() == partition.LocalNodeCount(),
              "local out-degree count mismatch");
        for (std::size_t offset = 1; offset < partition.row_offsets.size(); ++offset) {
            Check(partition.row_offsets[offset - 1] <= partition.row_offsets[offset],
                  "local CSR offsets must be monotonically non-decreasing");
            Check(partition.row_offsets[offset] <= partition.column_indices.size(),
                  "local CSR offset exceeds the source vector bounds");
        }
        for (const int source : partition.column_indices) {
            Check(source >= 0 && static_cast<std::size_t>(source) < graph.NumNodes(),
                  "local CSR source ID is outside the global graph");
        }
        for (std::size_t local = 0; local < partition.LocalNodeCount(); ++local) {
            const std::size_t global = partition.local_start + local;
            Check(global < graph.NumNodes(), "local CSR row has no corresponding global destination");
            const std::size_t original_begin = original_offsets[global];
            const std::size_t original_end = original_offsets[global + 1];
            const std::size_t local_begin = partition.row_offsets[local];
            const std::size_t local_end = partition.row_offsets[local + 1];
            Check(local_begin <= local_end && local_end <= partition.column_indices.size(),
                  "local CSR row bounds are invalid");
            Check(local_end - local_begin == original_end - original_begin,
                  "local CSR row edge count differs from original row");
            for (std::size_t edge = 0; edge < original_end - original_begin; ++edge) {
                Check(partition.column_indices[local_begin + edge] ==
                          original_columns[original_begin + edge],
                      "local CSR source differs from original incoming row");
            }
            Check(partition.local_out_degree[local] == original_degrees[global],
                  "local out-degree differs from original graph");
        }
    }
}

void CheckDuplicateEdgePreservation() {
    // With two ranks, vertex 2 is remote to rank 0; vertices 0 and 1 are
    // remote to rank 1. Repeated edges must remain in CSR, while each source
    // still appears only once in that rank's ghost list.
    const auto graph = MakeGraph(4, {{2,0},{2,0},{0,2},{0,2},{1,2},{0,3}});
    Check(graph.NumEdges() == 6, "duplicate-edge fixture should contain six edges");

    std::size_t partitioned_edge_count = 0;
    std::vector<sw401::mpi::Partition> partitions;
    for (int rank = 0; rank < 2; ++rank) {
        partitions.push_back(sw401::mpi::BuildPartition(graph, 2, rank));
        partitioned_edge_count += partitions.back().LocalEdgeCount();
    }
    Check(partitioned_edge_count == graph.NumEdges(),
          "total partitioned edge count must equal original edge count");

    const auto& rank_zero = partitions[0];
    Check(rank_zero.local_start == 0 && rank_zero.local_end == 2,
          "rank zero should own destination vertices 0 and 1");
    Check(rank_zero.row_offsets == std::vector<std::size_t>({0,2,2}),
          "duplicate incoming edges to destination 0 must be preserved");
    Check(rank_zero.column_indices == std::vector<int>({2,2}),
          "rank zero must retain both duplicate global source IDs");
    Check(rank_zero.ghost_vertices == std::vector<int>({2}),
          "duplicate cross-partition edges must not duplicate ghost vertex 2");

    const auto& rank_one = partitions[1];
    Check(rank_one.local_start == 2 && rank_one.local_end == 4,
          "rank one should own destination vertices 2 and 3");
    Check(rank_one.row_offsets == std::vector<std::size_t>({0,3,4}),
          "duplicate incoming edges to destination 2 must be preserved");
    Check(rank_one.column_indices == std::vector<int>({0,0,1,0}),
          "rank one must retain all incoming global source IDs");
    Check(rank_one.ghost_vertices == std::vector<int>({0,1}),
          "repeated remote source 0 must appear only once as a ghost");
}

void CheckExtractionAndGhosts() {
    // 0->3 and 0->4 exercise a shared remote dependency for rank 1; 3->3 is a self-loop.
    const auto graph = MakeGraph(7, {{0,3},{0,4},{1,3},{3,3},{5,3}});
    const auto p = sw401::mpi::BuildPartition(graph, 3, 1); // owns vertices [3,5)
    Check(p.local_start == 3 && p.local_end == 5, "local ownership mismatch");
    Check(p.row_offsets == std::vector<std::size_t>({0,4,5}), "local CSR row offsets mismatch");
    Check(p.column_indices == std::vector<int>({0,1,3,5,0}), "local CSR sources mismatch");
    Check(p.local_out_degree == std::vector<int>({1,0}), "local out-degree mismatch");
    Check(p.ghost_vertices == std::vector<int>({0,1,5}), "ghosts should be unique and sorted");
    Check(p.ghost_owner_ranks == std::vector<int>({0,0,2}), "ghost owner ranks mismatch");
    Check(p.ghost_out_degree == std::vector<int>({2,1,1}), "ghost out-degrees mismatch");
    Check(p.GhostCount() == 3 && p.LocalEdgeCount() == 5 && p.LocalNodeCount() == 2,
          "partition count helpers mismatch");
    const auto one = sw401::mpi::BuildPartition(graph, 1, 0);
    Check(one.LocalNodeCount() == 7 && one.GhostCount() == 0, "single rank should own all vertices without ghosts");
    const auto empty = sw401::mpi::BuildPartition(sw401::sequential::Graph{}, 4, 2);
    Check(empty.global_node_count == 0 && empty.LocalNodeCount() == 0 &&
          empty.row_offsets == std::vector<std::size_t>({0}) && empty.GhostCount() == 0,
          "empty graph partition mismatch");
    const sw401::sequential::Graph empty_graph;
    for (int rank = 0; rank < 4; ++rank) {
        const auto range = sw401::mpi::CalculateOwnershipRange(0, 4, rank);
        Check(range == std::make_pair(std::size_t{0}, std::size_t{0}),
              "empty graph ownership should be [0,0) for every rank");
        const auto empty_partition = sw401::mpi::BuildPartition(empty_graph, 4, rank);
        Check(empty_partition.rank == rank && empty_partition.process_count == 4 &&
                  empty_partition.global_node_count == 0 && empty_partition.LocalNodeCount() == 0 &&
                  empty_partition.row_offsets == std::vector<std::size_t>({0}) &&
                  empty_partition.GhostCount() == 0,
              "empty graph partition creation failed for rank");
    }
    const auto few = sw401::mpi::BuildPartition(MakeGraph(3, {{0,0}}), 5, 4);
    Check(few.local_start == 3 && few.local_end == 3 && few.row_offsets == std::vector<std::size_t>({0}),
          "zero-vertex rank should have an empty CSR");
}

void CheckInvalidArguments() {
    bool thrown = false;
    try { (void)sw401::mpi::CalculateOwnershipRange(4, 0, 0); }
    catch (const std::invalid_argument&) { thrown = true; }
    Check(thrown, "zero process count must throw");
    thrown = false;
    try { (void)sw401::mpi::CalculateOwnershipRange(4, 2, 2); }
    catch (const std::invalid_argument&) { thrown = true; }
    Check(thrown, "out-of-range rank must throw");
    thrown = false;
    try { (void)sw401::mpi::DetermineOwnerRank(4, 2, 4); }
    catch (const std::invalid_argument&) { thrown = true; }
    Check(thrown, "out-of-range global vertex must throw");

    const auto graph = MakeGraph(2, {{0, 1}});
    thrown = false;
    try { (void)sw401::mpi::BuildPartition(graph, 0, 0); }
    catch (const std::invalid_argument&) { thrown = true; }
    Check(thrown, "BuildPartition with zero process count must throw");
    thrown = false;
    try { (void)sw401::mpi::BuildPartition(graph, 2, -1); }
    catch (const std::invalid_argument&) { thrown = true; }
    Check(thrown, "BuildPartition with negative rank must throw");
    thrown = false;
    try { (void)sw401::mpi::BuildPartition(graph, 2, 2); }
    catch (const std::invalid_argument&) { thrown = true; }
    Check(thrown, "BuildPartition with rank equal to process count must throw");
}

}  // namespace

int main() {
    try {
        CheckRanges();
        CheckExhaustiveOwnership();
        CheckEdgeBalancedRanges();
        CheckExtractionAndGhosts();
        CheckLocalRowsAndGhostConsistency(MakeGraph(8, {{0,3},{0,4},{1,3},{3,3},{5,3},{7,1}}), 5);
        CheckLocalRowsAndGhostConsistency(sw401::sequential::Graph{}, 4);
        CheckDuplicateEdgePreservation();
        CheckInvalidArguments();
    } catch (const std::exception& error) {
        std::cerr << "Partitioning test failed: " << error.what() << '\n';
        return 1;
    }
    std::cout << "All partitioning tests passed.\n";
    return 0;
}
