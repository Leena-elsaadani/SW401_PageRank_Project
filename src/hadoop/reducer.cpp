#include "group.h"
using namespace pr;

int main(int argc, char** argv) {
    return run([&] {
        require(argc == 3);
        int n = number<int>(argv[1]);
        double dangling = number<double>(argv[2]);
        require(n > 0 && dangling <= 1.00000001);
        constexpr double d = 0.85;
        groups([&](const Group& g) {
            View structure(g.state);
            require(g.id < n && !structure.empty());
            take(structure); // Replace the previous rank only.
            double rank = (1 - d + d * dangling) / n + d * g.incoming;
            std::cout << g.id << '\t' << rank << '\t' << structure << '\n';
        });
    });
}
