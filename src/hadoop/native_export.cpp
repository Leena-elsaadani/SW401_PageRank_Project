// Export one-update native ranks for the Phase 3 cross-model comparison.
#include "../sequential/graph.h"
#include "../sequential/pagerank.h"
#include "../openmp/pagerank_omp.h"
#include "../threadpool/pagerank_threadpool.h"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <stdexcept>

namespace {
void write_ranks(const std::filesystem::path& path, const std::vector<double>& ranks) {
    std::ofstream out(path);
    if (!out) throw std::runtime_error("cannot write rank output: " + path.string());
    out << std::setprecision(17);
    for (std::size_t v = 0; v < ranks.size(); ++v) out << v << '\t' << ranks[v] << '\n';
}
double max_difference(const std::vector<double>& a, const std::vector<double>& b) {
    if (a.size() != b.size()) throw std::runtime_error("rank vector sizes differ");
    double result = 0.0;
    for (std::size_t i = 0; i < a.size(); ++i) result = std::max(result, std::abs(a[i] - b[i]));
    return result;
}
}

int main(int argc, char** argv) {
    try {
        if (argc != 3) throw std::invalid_argument("usage: native_export GRAPH OUTPUT_DIR");
        const std::filesystem::path output_dir(argv[2]);
        std::filesystem::create_directories(output_dir);
        sw401::sequential::Graph graph;
        graph.LoadFromEdgeList(argv[1]);
        constexpr double damping = 0.85;
        constexpr double tolerance = 1e-8;
        constexpr int max_iterations = 1;
        auto serial = sw401::sequential::ComputePageRank(graph, damping, tolerance, max_iterations);
        auto omp = sw401::openmp::ComputePageRankOpenMP(graph, damping, tolerance, max_iterations, 4);
        auto pool = sw401::threadpool::ComputePageRankThreadPool(graph, damping, tolerance, max_iterations, 4);
        const double omp_error = max_difference(serial.ranks, omp.ranks);
        const double pool_error = max_difference(serial.ranks, pool.ranks);
        if (omp_error > 1e-12 || pool_error > 1e-12)
            throw std::runtime_error("native model rank mismatch against sequential reference");
        write_ranks(output_dir / "sequential.tsv", serial.ranks);
        write_ranks(output_dir / "openmp.tsv", omp.ranks);
        write_ranks(output_dir / "threadpool.tsv", pool.ranks);
        std::cout << std::setprecision(17)
                  << "nodes=" << graph.NumNodes() << '\n'
                  << "edges=" << graph.NumEdges() << '\n'
                  << "iterations=" << max_iterations << '\n'
                  << "sequential_seconds=" << serial.elapsed_ms / 1000.0 << '\n'
                  << "openmp_seconds=" << omp.elapsed_ms / 1000.0 << '\n'
                  << "threadpool_seconds=" << pool.elapsed_ms / 1000.0 << '\n'
                  << "openmp_max_abs_difference=" << omp_error << '\n'
                  << "threadpool_max_abs_difference=" << pool_error << '\n'
                  << "rank_sum=" << std::accumulate(serial.ranks.begin(), serial.ranks.end(), 0.0) << '\n';
    } catch (const std::exception& error) {
        std::cerr << "native_export: " << error.what() << '\n';
        return 1;
    }
}
