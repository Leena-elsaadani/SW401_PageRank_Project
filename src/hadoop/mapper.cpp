#include "records.h"
using namespace pr;

int main() {
    return run([] {
        std::string line;
        while (std::getline(std::cin, line)) {
            View row(line);
            int id = vertex(take(row));
            parse_node(row, [](int target, double share) {
                std::cout << target << "\tC\t" << share << '\n';
            });
            std::cout << id << "\tS\t" << row << '\n';
        }
    });
}
