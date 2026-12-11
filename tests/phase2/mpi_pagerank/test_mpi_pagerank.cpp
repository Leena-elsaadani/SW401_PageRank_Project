// Correctness tests for distributed MPI PageRank (Phase 2, Member 2).
//
// Run with any process count, e.g.:
//   mpirun -np 4 build/phase2/test_mpi_pagerank [tests/data/tiny_graph.txt]
// tests/phase2/mpi_pagerank/run_tests.sh builds this and runs P = 1, 2, 3, 4.
//
// Every rank runs every test (all calls are collective). Failures are counted
// per rank without throwing, so a failing check never leaves a collective
// half-joined; rank 0 prints the reduced verdict of each test.

#include <mpi.h>
#include <unistd.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "graph.h"
#include "mpi_pagerank.h"
#include "pagerank.h"
#include "partitioner.h"

namespace {

using sw401::sequential::Graph;
using Edges = std::vector<std::pair<int, int>>;

constexpr double kRankTolerance = 1e-12;  // per-vertex |MPI - sequential|
constexpr double kSumTolerance = 1e-12;   // |sum(ranks) - 1|

int g_rank = 0;
int g_size = 1;
int g_failures = 0;   // failures in the current test on this rank
std::string g_first;  // first failure message on this rank

void Expect(bool condition, const std::string& message) {
    if (!condition) {
        if (g_failures == 0) g_first = message;
        ++g_failures;
    }
}

// Every rank writes its own temp file, so ranks never race on one path.
Graph MakeGraph(std::size_t nodes, const Edges& edges) {
    static int sequence = 0;
    const std::string path = "/tmp/sw401_mpi_pr_" + std::to_string(getpid()) + "_" +
                             std::to_string(g_rank) + "_" + std::to_string(sequence++) + ".txt";
    {
        std::ofstream out(path);
        if (!out) throw std::runtime_error("cannot create " + path);
        for (const auto& e : edges) out << e.first << ' ' << e.second << '\n';
    }
    Graph graph(nodes);
    graph.LoadFromEdgeList(path);
    std::remove(path.c_str());
    return graph;
}

Edges RandomEdges(int nodes, int edge_count, std::uint64_t seed) {
    Edges edges;
    std::uint64_t state = seed;
    auto next = [&state]() {
        state = state * 6364136223846793005ULL + 1442695040888963407ULL;
        return static_cast<int>((state >> 33) & 0x7fffffff);
    };
    for (int i = 0; i < edge_count; ++i) edges.emplace_back(next() % nodes, next() % nodes);
    return edges;  // may contain duplicates and self-loops on purpose
}

struct Run {
    sw401::mpi::MpiPageRankResult result;
    std::vector<double> global;  // gathered on every rank via broadcast
};

Run RunMpi(const Graph& graph, double damping, double tol, int max_iter) {
    const auto partition = sw401::mpi::BuildPartition(graph, g_size, g_rank);
    Run run;
    run.result = sw401::mpi::ComputeMpiPageRank(partition, MPI_COMM_WORLD, damping, tol, max_iter);
    run.global = sw401::mpi::GatherGlobalRanks(run.result, graph.NumNodes(), MPI_COMM_WORLD, 0);
    // Share rank 0's gathered vector so every rank checks the same thing.
    run.global.resize(graph.NumNodes());
    if (!run.global.empty()) {
        MPI_Bcast(run.global.data(), static_cast<int>(run.global.size()), MPI_DOUBLE, 0, MPI_COMM_WORLD);
    }
    return run;
}

// All ranks must report identical iterations / error / converged / rank_sum.
void ExpectAgreement(const sw401::mpi::MpiPageRankResult& r) {
    double values[4] = {static_cast<double>(r.iterations), r.error, r.converged ? 1.0 : 0.0, r.rank_sum};
    double lo[4], hi[4];
    MPI_Allreduce(values, lo, 4, MPI_DOUBLE, MPI_MIN, MPI_COMM_WORLD);
    MPI_Allreduce(values, hi, 4, MPI_DOUBLE, MPI_MAX, MPI_COMM_WORLD);
    const char* names[4] = {"iterations", "error", "converged", "rank_sum"};
    for (int i = 0; i < 4; ++i) {
        Expect(lo[i] == hi[i], std::string("ranks disagree on ") + names[i]);
    }
}

// Compare MPI with Phase 1 sequential PageRank on the same graph and parameters.
void CompareWithSequential(const Graph& graph, double damping = 0.85, double tol = 1e-10,
                           int max_iter = 200, bool expect_converged = true) {
    const auto reference = sw401::sequential::ComputePageRank(graph, damping, tol, max_iter);
    const Run run = RunMpi(graph, damping, tol, max_iter);
    const auto& r = run.result;

    ExpectAgreement(r);
    Expect(run.global.size() == reference.ranks.size(), "rank vector size differs from sequential");
    double max_diff = 0.0;
    for (std::size_t v = 0; v < std::min(run.global.size(), reference.ranks.size()); ++v) {
        max_diff = std::max(max_diff, std::abs(run.global[v] - reference.ranks[v]));
    }
    std::ostringstream diff;
    diff << "max |mpi - seq| = " << max_diff;
    Expect(max_diff <= kRankTolerance, diff.str());
    Expect(r.iterations == reference.iterations,
           "iterations " + std::to_string(r.iterations) + " != sequential " + std::to_string(reference.iterations));
    Expect(std::abs(r.error - reference.error) <= 1e-12 + 1e-9 * reference.error, "final error differs from sequential");
    Expect(r.converged == expect_converged, "unexpected converged flag");
    if (expect_converged) Expect(r.error < tol, "converged but error >= tolerance");
    if (!reference.ranks.empty()) {
        Expect(std::abs(r.rank_sum - 1.0) <= kSumTolerance, "rank_sum is not 1");
        double gathered_sum = 0.0;
        for (double x : run.global) gathered_sum += x;
        Expect(std::abs(gathered_sum - r.rank_sum) <= 1e-12, "gathered sum != reported rank_sum");
    }
    // Each rank's local block must equal the corresponding slice of the gathered vector.
    for (std::size_t i = 0; i < r.local_ranks.size(); ++i) {
        Expect(r.local_ranks[i] == run.global[r.local_start + i], "local block does not match gathered vector");
    }
}

// ---------------------------------------------------------------- test cases

void TestTinyGraphFile(const std::string& path) {
    Graph graph;
    graph.LoadFromEdgeList(path);  // cycle, dangling vertex 5, self-loop 4->4
    CompareWithSequential(graph, 0.85, 1e-10, 300);
}

void TestDanglingVertices() {
    // Star into hub 0; the hub (and 10, 11) have no out-links.
    Edges edges;
    for (int v = 1; v <= 9; ++v) edges.emplace_back(v, 0);
    edges.emplace_back(1, 10);
    edges.emplace_back(2, 11);
    CompareWithSequential(MakeGraph(12, edges));
}

void TestAllDangling() {
    // No edges at all: every vertex is dangling, so all ranks are 1/N.
    const Graph graph = MakeGraph(7, {});
    const Run run = RunMpi(graph, 0.85, 1e-12, 100);
    for (double x : run.global) Expect(std::abs(x - 1.0 / 7.0) <= 1e-15, "uniform rank expected");
    Expect(run.result.converged && run.result.iterations == 1, "all-dangling graph should converge in 1 iteration");
    CompareWithSequential(graph, 0.85, 1e-12, 100);
}

void TestIsolatedVertices() {
    // Vertices 2..6 and 9..15 have no edges at all; with P=4 whole ranks own only
    // isolated vertices.
    CompareWithSequential(MakeGraph(16, {{0, 1}, {1, 0}, {1, 7}, {7, 8}, {8, 0}}));
}

void TestSelfLoops() {
    // 3 has only a self-loop (a rank sink that is NOT dangling); 0,1 have loops plus edges.
    CompareWithSequential(MakeGraph(6, {{0, 0}, {0, 1}, {1, 1}, {1, 2}, {2, 0}, {3, 3}, {4, 3}, {5, 5}, {5, 4}}));
}

void TestCrossPartitionEdges() {
    // Forward ring, backward ring and long chords: most edges cross rank boundaries.
    const int n = 41;
    Edges edges;
    for (int v = 0; v < n; ++v) {
        edges.emplace_back(v, (v + 1) % n);
        edges.emplace_back((v + 1) % n, v);
        edges.emplace_back(v, (v + n / 2) % n);
    }
    edges.emplace_back(0, n - 1);  // duplicate edge on purpose
    CompareWithSequential(MakeGraph(n, edges));
}

void TestEverythingPointsToLastRank() {
    // Every vertex links to the last vertex; the last vertex links back to vertex 0.
    const int n = 23;
    Edges edges;
    for (int v = 0; v < n - 1; ++v) edges.emplace_back(v, n - 1);
    edges.emplace_back(n - 1, 0);
    CompareWithSequential(MakeGraph(n, edges));
}

void TestRandomGraph() {
    const Graph graph = MakeGraph(300, RandomEdges(300, 2000, 4013));
    CompareWithSequential(graph);
    CompareWithSequential(graph, 0.5, 1e-12, 200);  // different damping
}

void TestFewerVerticesThanRanks() {
    CompareWithSequential(MakeGraph(2, {{0, 1}}));  // with P>2 some ranks own nothing
    CompareWithSequential(MakeGraph(1, {{0, 0}}));
}

void TestEmptyGraph() {
    const Run run = RunMpi(Graph{}, 0.85, 1e-8, 100);
    Expect(run.global.empty() && run.result.local_ranks.empty(), "empty graph must give empty ranks");
    Expect(run.result.iterations == 0, "empty graph must do zero iterations (as Phase 1)");
}

void TestMaxIterationCap() {
    // Stopped by max_iterations: must still match Phase 1 exactly and report not converged.
    const Graph graph = MakeGraph(300, RandomEdges(300, 2000, 7));
    CompareWithSequential(graph, 0.85, 1e-14, 5, /*expect_converged=*/false);
    const Run run = RunMpi(graph, 0.85, 1e-14, 5);
    Expect(run.result.iterations == 5, "iteration cap not respected");
}

void TestInvalidParametersThrowOnEveryRank() {
    const Graph graph = MakeGraph(4, {{0, 1}, {1, 2}, {2, 3}});
    const auto partition = sw401::mpi::BuildPartition(graph, g_size, g_rank);
    const std::vector<std::function<void()>> bad = {
        [&] { sw401::mpi::ComputeMpiPageRank(partition, MPI_COMM_WORLD, 1.0, 1e-8, 10); },
        [&] { sw401::mpi::ComputeMpiPageRank(partition, MPI_COMM_WORLD, 0.85, 0.0, 10); },
        [&] { sw401::mpi::ComputeMpiPageRank(partition, MPI_COMM_WORLD, 0.85, 1e-8, 0); },
    };
    for (const auto& call : bad) {
        bool thrown = false;
        try { call(); } catch (const std::invalid_argument&) { thrown = true; }
        Expect(thrown, "invalid parameter must throw std::invalid_argument");
    }
    // A partition built for another rank count must be rejected.
    const auto wrong = sw401::mpi::BuildPartition(graph, g_size + 1, g_rank);
    bool thrown = false;
    try { sw401::mpi::ComputeMpiPageRank(wrong, MPI_COMM_WORLD); } catch (const std::invalid_argument&) { thrown = true; }
    Expect(thrown, "mismatched partition must throw");
}

void TestGhostExchangePlan() {
    // Exchange global vertex IDs through the plan; each ghost slot must receive its own ID.
    const Graph graph = MakeGraph(97, RandomEdges(97, 600, 99));
    const auto partition = sw401::mpi::BuildPartition(graph, g_size, g_rank);
    const auto plan = sw401::mpi::BuildGhostExchangePlan(partition, MPI_COMM_WORLD);

    std::vector<double> send(plan.send_local_indices.size());
    for (std::size_t k = 0; k < send.size(); ++k) {
        send[k] = static_cast<double>(partition.local_start + static_cast<std::size_t>(plan.send_local_indices[k]));
    }
    std::vector<double> recv(partition.GhostCount(), -1.0);
    std::vector<MPI_Request> requests;
    for (std::size_t i = 0; i < plan.recv_peers.size(); ++i) {
        requests.emplace_back();
        MPI_Irecv(recv.data() + plan.recv_offsets[i], plan.recv_counts[i], MPI_DOUBLE, plan.recv_peers[i], 7,
                  MPI_COMM_WORLD, &requests.back());
    }
    for (std::size_t i = 0; i < plan.send_peers.size(); ++i) {
        requests.emplace_back();
        MPI_Isend(send.data() + plan.send_offsets[i], plan.send_counts[i], MPI_DOUBLE, plan.send_peers[i], 7,
                  MPI_COMM_WORLD, &requests.back());
    }
    MPI_Waitall(static_cast<int>(requests.size()), requests.data(), MPI_STATUSES_IGNORE);
    for (std::size_t k = 0; k < recv.size(); ++k) {
        const auto g = static_cast<std::size_t>(plan.recv_ghost_indices[k]);
        Expect(recv[k] == static_cast<double>(partition.ghost_vertices[g]), "ghost received the wrong vertex");
    }
    // Volume conservation: everything requested is served exactly once.
    long sent = static_cast<long>(plan.send_local_indices.size());
    long received = static_cast<long>(recv.size());
    long totals[2] = {0, 0};
    long local[2] = {sent, received};
    MPI_Allreduce(local, totals, 2, MPI_LONG, MPI_SUM, MPI_COMM_WORLD);
    Expect(totals[0] == totals[1], "total sent != total received ghost values");
    if (g_size == 1) Expect(totals[1] == 0, "a single rank must have no ghosts");
}

}  // namespace

int main(int argc, char* argv[]) {
    MPI_Init(&argc, &argv);
    MPI_Comm_rank(MPI_COMM_WORLD, &g_rank);
    MPI_Comm_size(MPI_COMM_WORLD, &g_size);
    const std::string tiny = argc > 1 ? argv[1] : "tests/data/tiny_graph.txt";

    const std::vector<std::pair<std::string, std::function<void()>>> tests = {
        {"tiny_graph_file (cycle + dangling + self-loop)", [&] { TestTinyGraphFile(tiny); }},
        {"dangling_vertices", TestDanglingVertices},
        {"all_dangling_uniform", TestAllDangling},
        {"isolated_vertices", TestIsolatedVertices},
        {"self_loops", TestSelfLoops},
        {"cross_partition_edges", TestCrossPartitionEdges},
        {"everything_points_to_last_rank", TestEverythingPointsToLastRank},
        {"random_graph_duplicates_selfloops", TestRandomGraph},
        {"fewer_vertices_than_ranks", TestFewerVerticesThanRanks},
        {"empty_graph", TestEmptyGraph},
        {"max_iteration_cap", TestMaxIterationCap},
        {"invalid_parameters", TestInvalidParametersThrowOnEveryRank},
        {"ghost_exchange_plan", TestGhostExchangePlan},
    };

    int failed_tests = 0;
    for (const auto& test : tests) {
        g_failures = 0;
        g_first.clear();
        try {
            test.second();
        } catch (const std::exception& error) {
            // Only reachable for errors raised identically on all ranks (e.g. file I/O
            // before any collective), so the remaining tests still line up.
            Expect(false, std::string("exception: ") + error.what());
        }
        int total = 0;
        MPI_Allreduce(&g_failures, &total, 1, MPI_INT, MPI_SUM, MPI_COMM_WORLD);
        // Gather the first failure message to rank 0 if this rank failed.
        if (total > 0) {
            ++failed_tests;
            for (int r = 0; r < g_size; ++r) {
                if (r == g_rank && g_failures > 0) {
                    std::cerr << "  [rank " << g_rank << "] " << g_first << " (" << g_failures << " failures)\n";
                }
                MPI_Barrier(MPI_COMM_WORLD);
            }
        }
        if (g_rank == 0) {
            std::cout << (total == 0 ? "PASS " : "FAIL ") << test.first << " (P=" << g_size << ")\n";
        }
    }
    if (g_rank == 0) {
        std::cout << (failed_tests == 0 ? "ALL TESTS PASSED" : "SOME TESTS FAILED") << " (P=" << g_size << ", "
                  << tests.size() - static_cast<std::size_t>(failed_tests) << "/" << tests.size() << ")\n";
    }
    MPI_Finalize();
    return failed_tests == 0 ? 0 : 1;
}
