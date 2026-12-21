#include "records.h"
#include "../sequential/pagerank.h"
#include <fstream>
#include <algorithm>

int main(int argc, char** argv) {
    return pr::run([&] {
        pr::require(argc >= 3);
        sw401::sequential::Graph graph;
        graph.LoadFromEdgeList(argv[1]);
        auto ref = sw401::sequential::ComputePageRank(graph, .85, 1e-8, 1);
        std::vector<bool> seen(graph.NumNodes());
        size_t count = 0;
        long double sum = 0;
        double worst = 0;
        for (int file = 2; file < argc; ++file) {
            std::ifstream input(argv[file]);
            std::string line;
            while (std::getline(input, line)) {
                pr::View row(line);
                size_t id = pr::vertex(pr::take(row));
                pr::require(id < seen.size() && !seen[id]);
                seen[id] = true;
                ++count;
                double rank = pr::number<double>(pr::take(row));
                worst = std::max(worst, std::abs(rank - ref.ranks[id]));
                sum += rank;
            }
            pr::require(input.eof() && !input.bad());
        }
        pr::require(count == seen.size() && worst <= 1e-12 && std::abs(sum - 1) <= 1e-8);
        std::cout << count << ' ' << sum << ' ' << worst << '\n';
    });
}
