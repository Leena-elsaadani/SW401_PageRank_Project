#pragma once
#include <charconv>
#include <cmath>
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <string_view>

namespace pr {
using View = std::string_view;
inline void require(bool ok) {
    if (!ok) throw std::runtime_error("invalid PageRank record or parameter");
}

inline View take(View& row, char delimiter = '\t') {
    auto pos = row.find(delimiter);
    require(pos != View::npos);
    auto field = row.substr(0, pos);
    row.remove_prefix(pos + 1);
    return field;
}

template<class T> T number(View field) {
    T value{};
    auto end = field.data() + field.size();
    auto result = std::from_chars(field.data(), end, value);
    require(result.ec == std::errc{} && result.ptr == end &&
            std::isfinite(value) && value >= 0);
    return value;
}

inline int vertex(View field) {
    require(!field.empty() && (field.size() == 1 || field.front() != '0'));
    return number<int>(field);
}

template<class Fn> double parse_node(View row, Fn edge) {
    double rank = number<double>(take(row));
    int degree = number<int>(take(row));
    for (int i = 0; i < degree; ++i) {
        auto dest = i + 1 == degree ? row : take(row, ',');
        edge(vertex(dest), rank / degree);
    }
    require(degree || row.empty());
    return rank;
}

template<class Fn> int run(Fn task) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::cout << std::setprecision(17);
    try {
        task();
        std::cout.flush();
        require(!std::cin.bad() && std::cout.good());
        return 0;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
}
