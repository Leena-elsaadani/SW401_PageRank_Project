#include <algorithm>
#include <chrono>
#include <chrono>
#include <cmath>
#include <exception>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>

#include "../sequential/graph.h"
#include "../sequential/pagerank.h"
#include "pagerank_threadpool.h"

int main(int argc, char* argv[]) {
    try {
        std::string path;
        double damping = 0.85, tolerance = 1e-8;
        int max_iterations = 100;
        std::size_t threads = 4;
        for (int i = 1; i < argc; ++i) {
            const std::string arg = argv[i];
            if (arg == "--help" || arg == "-h") {
                std::cout << "Usage: threadpool_pagerank --graph PATH [--damping D] [--tol T] [--max-iter N] [--threads N]\n";
                return 0;
            }
            if (i + 1 >= argc) throw std::invalid_argument("Missing value for " + arg);
            const std::string value = argv[++i];
            if (arg == "--graph") path = value;
            else if (arg == "--damping") damping = std::stod(value);
            else if (arg == "--tol") tolerance = std::stod(value);
            else if (arg == "--max-iter") max_iterations = std::stoi(value);
            else if (arg == "--threads") threads = static_cast<std::size_t>(std::stoul(value));
            else throw std::invalid_argument("Unknown argument: " + arg);
        }
        if (path.empty()) throw std::invalid_argument("Graph path is required.");
        sw401::sequential::Graph graph;
        graph.LoadFromEdgeList(path);
        const auto sequential_start = std::chrono::steady_clock::now();
        const auto reference = sw401::sequential::ComputePageRank(graph, damping, tolerance, max_iterations);
        const double sequential_seconds = std::chrono::duration<double>(
            std::chrono::steady_clock::now() - sequential_start).count();
        const auto result = sw401::threadpool::ComputePageRankThreadPool(
            graph, damping, tolerance, max_iterations, threads);
        double max_difference = 0.0;
        for (std::size_t i = 0; i < result.ranks.size(); ++i)
            max_difference = std::max(max_difference, std::abs(reference.ranks[i] - result.ranks[i]));
        std::cout << std::setprecision(17)
                  << "nodes=" << graph.NumNodes() << '\n'
                  << "edges=" << graph.NumEdges() << '\n'
                  << "threads=" << threads << '\n'
                  << "iterations=" << result.iterations << '\n'
                  << "error=" << result.error << '\n'
                  << "rank_sum=" << std::accumulate(result.ranks.begin(), result.ranks.end(), 0.0) << '\n'
                  << "sequential_seconds=" << sequential_seconds << '\n'
                  << "solver_seconds=" << result.elapsed_ms / 1000.0 << '\n'
                  << "max_abs_difference=" << max_difference << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "Error: " << error.what() << '\n';
        return 1;
    }
}
