// Build deterministic weak-scaling inputs from a directed edge list.
//
// For every process count P, the output graph G_P is the subgraph induced by the
// vertex-ID prefix [0, V_P): an edge (u, v) is kept iff u < V_P and v < V_P.
// V_P is the smallest bound for which G_P has at least P * edges_per_process
// edges, so every MPI rank receives approximately the same number of edges.
//
// Properties (documented so the report can state them precisely):
//   * Deterministic: same input and arguments give byte-identical outputs.
//   * Nested, not independent: G_1 is a subgraph of G_2, and so on. The inputs
//     are NOT random samples and NOT disjoint shards.
//   * Edge direction, duplicate edges, self-loops and input order are preserved.
//   * Edges crossing the bound (exactly one endpoint >= V_P) are filtered out;
//     their count is reported as cut_edges_filtered in the manifest.
//   * Edges between owned and remote vertices *inside* [0, V_P) are retained,
//     so MPI runs still exchange ghost ranks like they do on the full graph.
//
// Input parsing mirrors sequential::Graph::LoadFromEdgeList: blank lines and
// lines starting with '#' are skipped, trailing '#' comments are stripped, and
// lines without two non-negative integers are ignored.

#include <algorithm>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

struct Options {
    std::string input;
    std::string output_dir;
    std::string prefix = "weak";
    std::vector<int> processes = {1, 2, 4, 8};
    std::uint64_t edges_per_process = 0;  // 0: input_edges / max(processes)
};

[[noreturn]] void Usage(int code) {
    std::cerr << "Usage: make_weak_scaling_datasets --input <edge_list> --output-dir <dir>\n"
                 "         [--processes 1,2,4,8] [--edges-per-process N] [--prefix weak]\n";
    std::exit(code);
}

std::vector<int> ParseProcessList(const std::string& text) {
    std::vector<int> values;
    std::stringstream stream(text);
    std::string item;
    while (std::getline(stream, item, ',')) {
        const int value = std::stoi(item);
        if (value <= 0) {
            throw std::invalid_argument("process counts must be positive");
        }
        values.push_back(value);
    }
    if (values.empty()) {
        throw std::invalid_argument("empty process list");
    }
    std::sort(values.begin(), values.end());
    values.erase(std::unique(values.begin(), values.end()), values.end());
    return values;
}

Options ParseArgs(int argc, char* argv[]) {
    Options options;
    for (int index = 1; index < argc; ++index) {
        const std::string arg = argv[index];
        auto next = [&]() -> std::string {
            if (index + 1 >= argc) {
                Usage(2);
            }
            return argv[++index];
        };
        if (arg == "--input") {
            options.input = next();
        } else if (arg == "--output-dir") {
            options.output_dir = next();
        } else if (arg == "--prefix") {
            options.prefix = next();
        } else if (arg == "--processes") {
            options.processes = ParseProcessList(next());
        } else if (arg == "--edges-per-process") {
            options.edges_per_process = std::stoull(next());
        } else if (arg == "--help" || arg == "-h") {
            Usage(0);
        } else {
            std::cerr << "Unknown argument: " << arg << '\n';
            Usage(2);
        }
    }
    if (options.input.empty() || options.output_dir.empty()) {
        Usage(2);
    }
    return options;
}

// Same acceptance rules as the Phase 1 loader. Returns false for skipped lines.
bool ParseEdge(std::string& line, long long& source, long long& target) {
    if (line.empty() || line[0] == '#') {
        return false;
    }
    const auto comment = line.find('#');
    if (comment != std::string::npos) {
        line.resize(comment);
    }
    const char* cursor = line.c_str();
    char* end = nullptr;
    errno = 0;
    source = std::strtoll(cursor, &end, 10);
    if (end == cursor || errno != 0) {
        return false;
    }
    cursor = end;
    target = std::strtoll(cursor, &end, 10);
    if (end == cursor || errno != 0) {
        return false;
    }
    return source >= 0 && target >= 0;
}

std::string JsonEscape(const std::string& text) {
    std::string escaped;
    for (const char character : text) {
        if (character == '"' || character == '\\') {
            escaped.push_back('\\');
        }
        escaped.push_back(character);
    }
    return escaped;
}

}  // namespace

int main(int argc, char* argv[]) {
    try {
        const Options options = ParseArgs(argc, argv);

        // Pass 1: histograms of max(u, v) and min(u, v) per vertex ID.
        std::ifstream input(options.input);
        if (!input) {
            throw std::runtime_error("cannot open input: " + options.input);
        }
        std::vector<std::uint64_t> max_histogram;
        std::vector<std::uint64_t> min_histogram;
        std::uint64_t input_edges = 0;
        long long max_vertex = -1;
        std::string line;
        long long source = 0;
        long long target = 0;
        while (std::getline(input, line)) {
            if (!ParseEdge(line, source, target)) {
                continue;
            }
            const long long high = std::max(source, target);
            const long long low = std::min(source, target);
            if (high >= static_cast<long long>(max_histogram.size())) {
                const std::size_t grown = std::max<std::size_t>(
                    static_cast<std::size_t>(high) + 1, max_histogram.size() * 2);
                max_histogram.resize(grown, 0);
                min_histogram.resize(grown, 0);
            }
            ++max_histogram[static_cast<std::size_t>(high)];
            ++min_histogram[static_cast<std::size_t>(low)];
            max_vertex = std::max(max_vertex, high);
            ++input_edges;
        }
        if (input_edges == 0) {
            throw std::runtime_error("input contains no edges");
        }
        const std::size_t vertex_count = static_cast<std::size_t>(max_vertex) + 1;
        max_histogram.resize(vertex_count);
        min_histogram.resize(vertex_count);

        const int largest_p = options.processes.back();
        const std::uint64_t per_process = options.edges_per_process != 0
                                              ? options.edges_per_process
                                              : input_edges / static_cast<std::uint64_t>(largest_p);
        if (per_process == 0) {
            throw std::runtime_error("edges_per_process resolves to zero");
        }

        // Choose V_P: smallest bound with kept(V) = #edges with max(u,v) < V >= target.
        struct Plan {
            int processes;
            std::uint64_t target_edges;
            std::size_t vertex_bound;
            std::uint64_t kept_edges;
            std::uint64_t cut_edges;
            std::string path;
            std::ofstream* stream;
        };
        std::vector<Plan> plans;
        for (const int processes : options.processes) {
            const std::uint64_t wanted = per_process * static_cast<std::uint64_t>(processes);
            if (wanted > input_edges) {
                throw std::runtime_error("P=" + std::to_string(processes) + " needs " +
                                         std::to_string(wanted) + " edges but input has only " +
                                         std::to_string(input_edges));
            }
            std::uint64_t kept = 0;
            std::uint64_t low_count = 0;  // #edges with min(u,v) < V
            std::size_t bound = 0;
            while (kept < wanted && bound < vertex_count) {
                kept += max_histogram[bound];
                low_count += min_histogram[bound];
                ++bound;
            }
            plans.push_back({processes, wanted, bound, kept, low_count - kept,
                             options.output_dir + "/" + options.prefix + "_p" +
                                 std::to_string(processes) + ".txt",
                             nullptr});
        }

        // Pass 2: stream edges into every output whose bound contains both endpoints.
        std::vector<std::ofstream> streams(plans.size());
        std::vector<std::vector<char>> buffers(plans.size(), std::vector<char>(1 << 20));
        for (std::size_t index = 0; index < plans.size(); ++index) {
            streams[index].rdbuf()->pubsetbuf(buffers[index].data(),
                                              static_cast<std::streamsize>(buffers[index].size()));
            streams[index].open(plans[index].path, std::ios::out | std::ios::trunc);
            if (!streams[index]) {
                throw std::runtime_error("cannot create " + plans[index].path);
            }
            plans[index].stream = &streams[index];
        }
        input.clear();
        input.seekg(0);
        std::vector<std::uint64_t> written(plans.size(), 0);
        std::vector<long long> observed_max(plans.size(), -1);
        while (std::getline(input, line)) {
            if (!ParseEdge(line, source, target)) {
                continue;
            }
            const auto high = static_cast<std::size_t>(std::max(source, target));
            for (std::size_t index = 0; index < plans.size(); ++index) {
                if (high < plans[index].vertex_bound) {
                    *plans[index].stream << source << ' ' << target << '\n';
                    ++written[index];
                    observed_max[index] = std::max<long long>(observed_max[index], high);
                }
            }
        }
        for (std::size_t index = 0; index < plans.size(); ++index) {
            streams[index].close();
            if (!streams[index] || written[index] != plans[index].kept_edges) {
                throw std::runtime_error("write failed or edge count mismatch for " +
                                         plans[index].path);
            }
        }

        // Manifest (JSON) on stdout and in the output directory.
        std::ostringstream json;
        json << "{\n"
             << "  \"generator\": \"benchmarks/phase2/scaling/make_weak_scaling_datasets.cpp\",\n"
             << "  \"method\": \"vertex-prefix induced subgraph; edge kept iff both endpoints < "
                "vertex_bound\",\n"
             << "  \"nested_not_independent\": true,\n"
             << "  \"input\": \"" << JsonEscape(options.input) << "\",\n"
             << "  \"input_edges\": " << input_edges << ",\n"
             << "  \"input_nodes_max_id_plus_one\": " << vertex_count << ",\n"
             << "  \"edges_per_process_target\": " << per_process << ",\n"
             << "  \"datasets\": [\n";
        for (std::size_t index = 0; index < plans.size(); ++index) {
            const Plan& plan = plans[index];
            const std::uint64_t nodes = static_cast<std::uint64_t>(observed_max[index] + 1);
            json << "    {\"processes\": " << plan.processes
                 << ", \"path\": \"" << JsonEscape(plan.path) << "\""
                 << ", \"vertex_bound\": " << plan.vertex_bound
                 << ", \"nodes\": " << nodes
                 << ", \"edges\": " << plan.kept_edges
                 << ", \"target_edges\": " << plan.target_edges
                 << ", \"edges_per_process\": " << std::fixed << std::setprecision(1)
                 << static_cast<double>(plan.kept_edges) / plan.processes
                 << ", \"nodes_per_process\": "
                 << static_cast<double>(nodes) / plan.processes
                 << ", \"cut_edges_filtered\": " << plan.cut_edges << "}"
                 << (index + 1 < plans.size() ? "," : "") << "\n";
        }
        json << "  ]\n}\n";
        const std::string manifest_path =
            options.output_dir + "/" + options.prefix + "_manifest.json";
        std::ofstream manifest(manifest_path);
        manifest << json.str();
        if (!manifest) {
            throw std::runtime_error("cannot write " + manifest_path);
        }
        std::cout << json.str();
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "make_weak_scaling_datasets: " << error.what() << '\n';
        return 1;
    }
}
