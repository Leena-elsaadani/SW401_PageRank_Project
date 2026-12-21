#include "../sequential/pagerank.h"
#include "../openmp/pagerank_omp.h"
#include <iostream>
#include <numeric>
#include <iomanip>
#include <cmath>

int main(int argc, char** argv) {
    if (argc != 2) return 1;
    sw401::sequential::Graph graph;
    graph.LoadFromEdgeList(argv[1]);
    auto serial = sw401::sequential::ComputePageRank(graph, .85, 1e-8, 1);
    auto parallel = sw401::openmp::ComputePageRankOpenMP(graph, .85, 1e-8, 1, 4);
    for (size_t i = 0; i < graph.NumNodes(); ++i) {
        if (!(std::abs(serial.ranks[i] - parallel.ranks[i]) <= 1e-12)) return 1;
    }
    std::cout << std::setprecision(17) << graph.NumNodes() << ' ' << graph.NumEdges()
              << ' ' << serial.elapsed_ms / 1000 << ' ' << parallel.elapsed_ms / 1000
              << ' ' << std::accumulate(serial.ranks.begin(), serial.ranks.end(), 0.0)
              << ' ' << std::accumulate(parallel.ranks.begin(), parallel.ranks.end(), 0.0)
              << '\n';
}
