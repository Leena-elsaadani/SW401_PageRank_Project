// MPI PageRank driver (Phase 2, Member 2).
//
//   mpirun -np P build/phase2/mpi_pagerank --graph <edge_list>
//       [--damping 0.85] [--tol 1e-8] [--max-iter 100] [--verify] [--output <file>]
//
// Flags match the Phase 1 sequential/OpenMP tools. Only rank 0 prints, as
// key=value lines (contract: benchmarks/phase2/scaling/README.md).

#include <mpi.h>
#include <sys/resource.h>

#include <algorithm>
#include <climits>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <exception>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

#include "graph.h"
#include "mpi_pagerank.h"
#include "pagerank.h"
#include "partitioner.h"

namespace {

struct ProgramOptions {
    std::string graph_path;
    std::string output_path;
    double damping_factor = 0.85;
    double tolerance = 1e-8;
    int max_iterations = 100;
    bool verify = false;
    bool help = false;
};

const char* kUsage =
    "Usage: mpirun -np P mpi_pagerank --graph <path> [--damping 0.85] [--tol 1e-8]\n"
    "                                 [--max-iter 100] [--verify] [--output <file>]\n"
    "  --verify   also run Phase 1 sequential PageRank on rank 0 and print max_abs_difference\n"
    "  --output   rank 0 writes '<vertex> <rank>' for every vertex\n";

// Throws on bad input; every rank parses identical argv, so all fail together.
ProgramOptions ParseArgs(int argc, char* argv[]) {
    ProgramOptions options;
    for (int index = 1; index < argc; ++index) {
        const std::string arg = argv[index];
        const bool has_value = index + 1 < argc;
        if (arg == "--graph" && has_value) {
            options.graph_path = argv[++index];
        } else if (arg == "--damping" && has_value) {
            options.damping_factor = std::stod(argv[++index]);
        } else if (arg == "--tol" && has_value) {
            options.tolerance = std::stod(argv[++index]);
        } else if (arg == "--max-iter" && has_value) {
            options.max_iterations = std::stoi(argv[++index]);
        } else if (arg == "--output" && has_value) {
            options.output_path = argv[++index];
        } else if (arg == "--verify") {
            options.verify = true;
        } else if (arg == "--help" || arg == "-h") {
            options.help = true;
        } else {
            throw std::invalid_argument("Unknown or incomplete argument: " + arg);
        }
    }
    if (!options.help) {
        if (options.graph_path.empty()) {
            throw std::invalid_argument("Graph path is required. Use --graph <path>.");
        }
        if (!(options.damping_factor > 0.0 && options.damping_factor < 1.0)) {
            throw std::invalid_argument("Damping factor must be in the open interval (0, 1).");
        }
        if (!(options.tolerance > 0.0)) {
            throw std::invalid_argument("Tolerance must be positive.");
        }
        if (options.max_iterations <= 0) {
            throw std::invalid_argument("Maximum iteration count must be positive.");
        }
    }
    return options;
}

double MaxAcrossRanks(double value, MPI_Comm comm) {
    double result = 0.0;
    MPI_Allreduce(&value, &result, 1, MPI_DOUBLE, MPI_MAX, comm);
    return result;
}

long PeakRssKib() {
    rusage usage{};
    getrusage(RUSAGE_SELF, &usage);
    return usage.ru_maxrss;  // KiB on Linux
}

int CheckedMpiCount(std::size_t count) {
    if (count > static_cast<std::size_t>(INT_MAX))
        throw std::overflow_error("partition payload exceeds MPI's int count limit");
    return static_cast<int>(count);
}

void SendPartition(const sw401::mpi::Partition& p, int target, MPI_Comm comm) {
    const std::uint64_t header[] = {p.global_node_count, p.local_start, p.local_end,
        p.row_offsets.size(), p.column_indices.size(), p.local_out_degree.size(),
        p.ghost_vertices.size(), p.ownership_boundaries.size()};
    MPI_Send(header, 8, MPI_UINT64_T, target, 710, comm);
    auto send_u64 = [&](const auto& values, int tag) {
        std::vector<std::uint64_t> converted(values.begin(), values.end());
        MPI_Send(converted.data(), CheckedMpiCount(converted.size()), MPI_UINT64_T, target, tag, comm);
    };
    auto send_int = [&](const std::vector<int>& values, int tag) {
        MPI_Send(values.data(), CheckedMpiCount(values.size()), MPI_INT, target, tag, comm);
    };
    send_u64(p.ownership_boundaries, 711);
    send_u64(p.row_offsets, 712);
    send_int(p.column_indices, 713);
    send_int(p.local_out_degree, 714);
    send_int(p.ghost_vertices, 715);
    send_int(p.ghost_owner_ranks, 716);
    send_int(p.ghost_out_degree, 717);
}

sw401::mpi::Partition ReceivePartition(int rank, int size, MPI_Comm comm) {
    std::uint64_t header[8]{};
    MPI_Recv(header, 8, MPI_UINT64_T, 0, 710, comm, MPI_STATUS_IGNORE);
    sw401::mpi::Partition p;
    p.rank = rank;
    p.process_count = size;
    p.global_node_count = static_cast<std::size_t>(header[0]);
    p.local_start = static_cast<std::size_t>(header[1]);
    p.local_end = static_cast<std::size_t>(header[2]);
    const auto receive_u64 = [&](std::vector<std::size_t>& values, std::uint64_t count, int tag) {
        values.resize(static_cast<std::size_t>(count));
        std::vector<std::uint64_t> converted(values.size());
        MPI_Recv(converted.data(), CheckedMpiCount(converted.size()), MPI_UINT64_T, 0, tag, comm, MPI_STATUS_IGNORE);
        std::copy(converted.begin(), converted.end(), values.begin());
    };
    const auto receive_int = [&](std::vector<int>& values, std::uint64_t count, int tag) {
        values.resize(static_cast<std::size_t>(count));
        MPI_Recv(values.data(), CheckedMpiCount(values.size()), MPI_INT, 0, tag, comm, MPI_STATUS_IGNORE);
    };
    receive_u64(p.ownership_boundaries, header[7], 711);
    receive_u64(p.row_offsets, header[3], 712);
    receive_int(p.column_indices, header[4], 713);
    receive_int(p.local_out_degree, header[5], 714);
    receive_int(p.ghost_vertices, header[6], 715);
    receive_int(p.ghost_owner_ranks, header[6], 716);
    receive_int(p.ghost_out_degree, header[6], 717);
    return p;
}

}  // namespace

int main(int argc, char* argv[]) {
    MPI_Init(&argc, &argv);
    const MPI_Comm comm = MPI_COMM_WORLD;
    int rank = 0;
    int size = 1;
    MPI_Comm_rank(comm, &rank);
    MPI_Comm_size(comm, &size);
    const bool root = rank == 0;

    ProgramOptions options;
    try {
        options = ParseArgs(argc, argv);
    } catch (const std::exception& error) {
        if (root) std::cerr << "Error: " << error.what() << '\n' << kUsage;
        MPI_Finalize();
        return 1;
    }
    if (options.help) {
        if (root) std::cout << kUsage;
        MPI_Finalize();
        return 0;
    }

    // Rank 0 alone parses the graph and distributes each rank's edge-balanced
    // local incoming-CSR partition. Other ranks never load the source file.
    sw401::sequential::Graph graph;
    std::string failure;
    double phase_start = MPI_Wtime();
    if (root) {
        try { graph.LoadFromEdgeList(options.graph_path); }
        catch (const std::exception& error) { failure = error.what(); }
    }
    int load_ok = root && failure.empty() ? 1 : (root ? 0 : 0);
    MPI_Bcast(&load_ok, 1, MPI_INT, 0, comm);
    if (!load_ok) {
        if (root) std::cerr << "Error loading graph: " << failure << '\n';
        MPI_Finalize();
        return 1;
    }
    const double load_seconds_local = MPI_Wtime() - phase_start;
    std::uint64_t graph_sizes[2] = {root ? graph.NumNodes() : 0, root ? graph.NumEdges() : 0};
    MPI_Bcast(graph_sizes, 2, MPI_UINT64_T, 0, comm);
    const double load_seconds = load_seconds_local;
    const std::size_t node_count = static_cast<std::size_t>(graph_sizes[0]);
    const std::size_t edge_count = static_cast<std::size_t>(graph_sizes[1]);

    phase_start = MPI_Wtime();
    sw401::mpi::Partition partition;
    std::vector<sw401::mpi::Partition> root_partitions;
    int partition_ok = 1;
    if (root) {
        try {
            const auto boundaries = sw401::mpi::BuildEdgeBalancedBoundaries(graph, size);
            root_partitions.reserve(static_cast<std::size_t>(size));
            for (int target = 0; target < size; ++target)
                root_partitions.push_back(sw401::mpi::BuildEdgeBalancedPartition(graph, boundaries, target));
        } catch (const std::exception& error) {
            failure = error.what();
            partition_ok = 0;
        }
    }
    MPI_Bcast(&partition_ok, 1, MPI_INT, 0, comm);
    if (!partition_ok) {
        if (root) std::cerr << "Error partitioning graph: " << failure << '\n';
        MPI_Finalize();
        return 1;
    }
    if (root) {
        partition = std::move(root_partitions[0]);
        for (int target = 1; target < size; ++target) SendPartition(root_partitions[target], target, comm);
    } else {
        partition = ReceivePartition(rank, size, comm);
    }
    const double partition_seconds = MaxAcrossRanks(MPI_Wtime() - phase_start, comm);
    if (!(options.verify && root)) {
        graph = sw401::sequential::Graph{};  // only rank 0 needs it, and only for --verify
    }

    sw401::mpi::MpiPageRankResult result;
    std::vector<double> global_ranks;
    try {
        result = sw401::mpi::ComputeMpiPageRank(partition, comm, options.damping_factor,
                                                options.tolerance, options.max_iterations);
        global_ranks = sw401::mpi::GatherGlobalRanks(result, node_count, comm, 0);
    } catch (const std::exception& error) {
        // A failure inside a collective cannot be recovered portably.
        std::cerr << "Error (rank " << rank << "): " << error.what() << '\n';
        MPI_Abort(comm, 1);
        return 1;
    }

    // Partition balance and communication volume.
    std::uint64_t local_edges = partition.LocalEdgeCount();
    std::uint64_t edges_min = 0, edges_max = 0, ghosts_total = 0;
    std::uint64_t local_ghosts = partition.GhostCount();
    MPI_Reduce(&local_edges, &edges_min, 1, MPI_UINT64_T, MPI_MIN, 0, comm);
    MPI_Reduce(&local_edges, &edges_max, 1, MPI_UINT64_T, MPI_MAX, 0, comm);
    MPI_Reduce(&local_ghosts, &ghosts_total, 1, MPI_UINT64_T, MPI_SUM, 0, comm);
    std::vector<std::uint64_t> ghosts_per_owner(static_cast<std::size_t>(size), 0);
    for (int owner : partition.ghost_owner_ranks) ++ghosts_per_owner[static_cast<std::size_t>(owner)];
    const std::uint64_t local_max_peer_ghosts = ghosts_per_owner.empty()
        ? 0 : *std::max_element(ghosts_per_owner.begin(), ghosts_per_owner.end());
    std::uint64_t max_peer_ghosts = 0;
    MPI_Reduce(&local_max_peer_ghosts, &max_peer_ghosts, 1, MPI_UINT64_T, MPI_MAX, 0, comm);

    // Optional reference check on rank 0, after (and outside) the timed loop.
    double max_abs_difference = 0.0;
    if (options.verify && root) {
        const auto reference = sw401::sequential::ComputePageRank(
            graph, options.damping_factor, options.tolerance, options.max_iterations);
        if (reference.ranks.size() != global_ranks.size()) {
            max_abs_difference = INFINITY;
        } else {
            for (std::size_t v = 0; v < global_ranks.size(); ++v) {
                max_abs_difference = std::max(max_abs_difference,
                                              std::abs(global_ranks[v] - reference.ranks[v]));
            }
        }
    }

    long local_rss = PeakRssKib();
    long peak_rss = 0;
    MPI_Reduce(&local_rss, &peak_rss, 1, MPI_LONG, MPI_MAX, 0, comm);

    int exit_code = 0;
    if (root) {
        std::cout << std::setprecision(17);
        std::cout << "processes=" << size << '\n'
                  << "nodes=" << node_count << '\n'
                  << "edges=" << edge_count << '\n'
                  << "iterations=" << result.iterations << '\n'
                  << "error=" << result.error << '\n'
                  << "converged=" << (result.converged ? "true" : "false") << '\n'
                  << "rank_sum=" << result.rank_sum << '\n'
                  << "solver_seconds=" << result.solver_seconds << '\n'
                  << "load_seconds=" << load_seconds << '\n'
                  << "partition_seconds=" << partition_seconds << '\n'
                  << "communication_seconds=" << result.communication_seconds << '\n'
                  << "computation_seconds=" << result.computation_seconds << '\n'
                  << "local_edges_min=" << edges_min << '\n'
                  << "local_edges_max=" << edges_max << '\n'
                  << "ghost_vertices_total=" << ghosts_total << '\n'
                  << "max_ghost_peer_values=" << max_peer_ghosts << '\n'
                  << "max_ghost_peer_message_bytes=" << max_peer_ghosts * sizeof(double) << '\n'
                  << "allreduce_error_dangling_payload_bytes=16\n"
                  << "peak_rss_kib=" << peak_rss << '\n';
        if (options.verify) {
            std::cout << "max_abs_difference=" << max_abs_difference << '\n';
        }

        // Ten highest-ranked vertices (ties broken by lower vertex ID).
        std::vector<std::size_t> order(global_ranks.size());
        std::iota(order.begin(), order.end(), 0);
        const std::size_t limit = std::min<std::size_t>(10, order.size());
        std::partial_sort(order.begin(), order.begin() + static_cast<std::ptrdiff_t>(limit), order.end(),
                          [&](std::size_t a, std::size_t b) {
                              return global_ranks[a] != global_ranks[b] ? global_ranks[a] > global_ranks[b]
                                                                        : a < b;
                          });
        std::cout << "top_ranked_nodes:\n" << std::fixed << std::setprecision(12);
        for (std::size_t i = 0; i < limit; ++i) {
            std::cout << order[i] << ": " << global_ranks[order[i]] << '\n';
        }

        if (!options.output_path.empty()) {
            std::ofstream output(options.output_path);
            if (!output) {
                std::cerr << "Error: unable to write " << options.output_path << '\n';
                exit_code = 1;
            } else {
                output << std::setprecision(17);
                for (std::size_t v = 0; v < global_ranks.size(); ++v) output << v << ' ' << global_ranks[v] << '\n';
            }
        }
    }
    MPI_Bcast(&exit_code, 1, MPI_INT, 0, comm);
    MPI_Finalize();
    return exit_code;
}
