#include "group.h"
using namespace pr;

int main() {
    return run([] {
        groups([](const Group& g) {
            if (!g.state.empty()) std::cout << g.id << "\tS\t" << g.state << '\n';
            if (g.contributed) std::cout << g.id << "\tC\t" << g.incoming << '\n';
        });
    });
}
