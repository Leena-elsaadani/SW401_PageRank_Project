#include "graph.h"

#include <algorithm>
#include <charconv>
#include <fstream>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace sw401 {
namespace sequential {

Graph::Graph(std::size_t node_count) : row_offsets_(node_count + 1, 0), out_degree_(node_count, 0) {}

void Graph::LoadFromEdgeList(const std::string& path) {
    std::ifstream input(path);
    if (!input) {
        throw std::runtime_error("Unable to open graph file: " + path);
    }

    const std::size_t existing_node_count = (!row_offsets_.empty()) ? (row_offsets_.size() - 1) : 0;
    std::vector<std::pair<int, int>> edges;
    int max_node_id = -1;
    std::string line;
    std::size_t line_number = 0;

    while (std::getline(input, line)) {
        ++line_number;
        if (line.empty()) {
            continue;
        }

        if (line.find_first_not_of(" \t\r\n") == std::string::npos) {
            continue;
        }
        line.erase(0, line.find_first_not_of(" \t\r\n"));
        line.erase(line.find_last_not_of(" \t\r\n") + 1);
        if (!line.empty() && line.front() == '#') continue;

        const auto fail = [&](const char* reason) {
            throw std::runtime_error(path + ":" + std::to_string(line_number) + ": " + reason);
        };
        const auto parse_id = [&](const std::string& token, int& value, const char* field) {
            if (token.empty() || (token.size() > 1 && token.front() == '0'))
                fail("vertex IDs must use canonical decimal notation");
            const char* begin = token.data();
            const char* end = begin + token.size();
            const auto parsed = std::from_chars(begin, end, value);
            if (parsed.ec == std::errc::result_out_of_range) fail("vertex ID is outside supported integer range");
            if (parsed.ec != std::errc{} || parsed.ptr != end) fail(field);
            if (value < 0) fail("vertex IDs must be nonnegative");
        };

        std::size_t first_end = line.find_first_of(" \t\r\n");
        if (first_end == std::string::npos) fail("missing destination vertex ID");
        std::size_t second_begin = line.find_first_not_of(" \t\r\n", first_end);
        if (second_begin == std::string::npos) fail("missing destination vertex ID");
        std::size_t second_end = line.find_first_of(" \t\r\n", second_begin);
        if (second_end == std::string::npos) second_end = line.size();
        std::size_t extra = line.find_first_not_of(" \t\r\n", second_end);
        if (extra != std::string::npos) fail("unexpected extra field");

        const std::string source_token = line.substr(0, first_end);
        const std::string target_token = line.substr(second_begin, second_end - second_begin);
        int source = 0;
        int target = 0;
        parse_id(source_token, source, "source vertex ID is not an integer");
        parse_id(target_token, target, "destination vertex ID is not an integer");
        if (source == std::numeric_limits<int>::max() || target == std::numeric_limits<int>::max())
            fail("vertex ID cannot be represented as max_id + 1 in this graph format");

        edges.emplace_back(source, target);
        max_node_id = std::max(max_node_id, std::max(source, target));
    }

    if (edges.empty()) {
        if (existing_node_count > 0) {
            row_offsets_.assign(existing_node_count + 1, 0);
            out_degree_.assign(existing_node_count, 0);
            column_indices_.clear();
            return;
        }

        row_offsets_.clear();
        column_indices_.clear();
        out_degree_.clear();
        return;
    }

    const std::size_t inferred_count = static_cast<std::size_t>(max_node_id) + 1;
    if (existing_node_count == std::numeric_limits<std::size_t>::max() ||
        inferred_count > row_offsets_.max_size() - 1 ||
        std::max(existing_node_count, inferred_count) > out_degree_.max_size()) {
        throw std::length_error(path + ": inferred vertex count exceeds supported container size");
    }
    const std::size_t node_count = std::max(existing_node_count, inferred_count);
    row_offsets_.assign(node_count + 1, 0);
    out_degree_.assign(node_count, 0);
    std::vector<int> indegree(node_count, 0);

    for (const auto& edge : edges) {
        const int source = edge.first;
        const int target = edge.second;
        ++out_degree_[static_cast<std::size_t>(source)];
        ++indegree[static_cast<std::size_t>(target)];
    }

    for (std::size_t node = 0; node < node_count; ++node) {
        row_offsets_[node + 1] = row_offsets_[node] + static_cast<std::size_t>(indegree[node]);
    }

    column_indices_.assign(edges.size(), -1);
    std::vector<std::size_t> next_position = row_offsets_;
    for (const auto& edge : edges) {
        const int source = edge.first;
        const int target = edge.second;
        const std::size_t target_index = static_cast<std::size_t>(target);
        column_indices_[next_position[target_index]] = source;
        ++next_position[target_index];
    }
}

std::size_t Graph::NumNodes() const noexcept {
    return row_offsets_.empty() ? 0 : row_offsets_.size() - 1;
}

std::size_t Graph::NumEdges() const noexcept {
    return column_indices_.size();
}

const std::vector<std::size_t>& Graph::RowOffsets() const noexcept {
    return row_offsets_;
}

const std::vector<int>& Graph::ColumnIndices() const noexcept {
    return column_indices_;
}

const std::vector<int>& Graph::OutDegree() const noexcept {
    return out_degree_;
}

bool Graph::Empty() const noexcept {
    return row_offsets_.empty();
}

}  // namespace sequential
}  // namespace sw401
