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

// True on every rank only if ok is true on every rank.
bool AllRanksOk(bool ok, MPI_Comm comm) {
    int local = ok ? 1 : 0;
    int global = 0;
    MPI_Allreduce(&local, &global, 1, MPI_INT, MPI_MIN, comm);
    return global == 1;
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

    // Load: Member 1's BuildPartition takes a full sequential::Graph, so each
    // rank reads the input file (see README memory note).
    sw401::sequential::Graph graph;
    std::string failure;
    double phase_start = MPI_Wtime();
    try {
        graph.LoadFromEdgeList(options.graph_path);
    } catch (const std::exception& error) {
        failure = error.what();
    }
    if (!AllRanksOk(failure.empty(), comm)) {
        if (!failure.empty()) std::cerr << "Error (rank " << rank << "): " << failure << '\n';
        MPI_Finalize();
        return 1;
    }
    const double load_seconds = MaxAcrossRanks(MPI_Wtime() - phase_start, comm);
    const std::size_t node_count = graph.NumNodes();
    const std::size_t edge_count = graph.NumEdges();

    phase_start = MPI_Wtime();
    sw401::mpi::Partition partition;
    try {
        partition = sw401::mpi::BuildPartition(graph, size, rank);
    } catch (const std::exception& error) {
        failure = error.what();
    }
    if (!AllRanksOk(failure.empty(), comm)) {
        if (!failure.empty()) std::cerr << "Error (rank " << rank << "): " << failure << '\n';
        MPI_Finalize();
        return 1;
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
