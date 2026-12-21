#include "records.h"
#include <vector>
using namespace pr;

// Manifest inputs are cleaned source/destination pairs. Keep order per source.
int main(int argc, char** argv) {
    return run([&] {
        require(argc == 3);
        int n = number<int>(argv[1]);
        size_t count = number<size_t>(argv[2]);
        require(n > 0);
        std::vector<std::vector<int>> adjacency(n);
        for (size_t i = 0; i < count; ++i) {
            int u, v;
            require((std::cin >> u >> v) && u >= 0 && u < n && v >= 0 && v < n);
            adjacency[u].push_back(v);
        }
        std::cin >> std::ws;
        require(std::cin.eof());
        for (int u = 0; u < n; ++u) {
            const auto& edges = adjacency[u];
            std::cout << u << '\t' << 1.0 / n << '\t' << edges.size() << '\t';
            for (size_t i = 0; i < edges.size(); ++i) {
                if (i) std::cout << ',';
                std::cout << edges[i];
            }
            std::cout << '\n';
        }
    });
}
