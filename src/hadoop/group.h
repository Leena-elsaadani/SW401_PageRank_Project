#pragma once
#include "records.h"

namespace pr {
// Hadoop supplies consecutive keys, with arbitrary order within a key.
struct Group {
    int id = -1;
    long double incoming = 0;
    bool contributed = false;
    std::string state;
};

template<class Fn> void groups(Fn emit) {
    Group g;
    std::string line;
    while (std::getline(std::cin, line)) {
        View row(line);
        int id = vertex(take(row));
        if (id != g.id) {
            if (g.id >= 0) emit(g);
            g = Group{};
            g.id = id;
        }
        auto tag = take(row);
        if (tag == "C") {
            g.incoming += number<double>(row);
            g.contributed = true;
        } else {
            require(tag == "S" && g.state.empty());
            parse_node(row, [](int, double) {});
            g.state = row;
        }
    }
    if (g.id >= 0) emit(g);
}
}
