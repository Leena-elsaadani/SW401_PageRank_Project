
#include <mpi.h>

#include <climits>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

struct Options {
    std::vector<std::size_t> message_sizes{
        0, 1, 8, 64, 256, 1024, 4096,
        16384, 65536, 262144, 1048576
    };
    int warmup = 100;
    int repetitions = 1000;
    std::string output =
        "results/phase2/communication/ping_pong.csv";
};

std::vector<std::size_t> parse_sizes(const std::string& value) {
    std::vector<std::size_t> sizes;
    std::stringstream stream(value);
    std::string item;

    while (std::getline(stream, item, ',')) {
        if (item.empty()) {
            throw std::invalid_argument("Empty message size.");
        }

        const unsigned long long parsed = std::stoull(item);

        if (parsed > static_cast<unsigned long long>(INT_MAX)) {
            throw std::invalid_argument(
                "Message size exceeds MPI's supported int count."
            );
        }

        sizes.push_back(static_cast<std::size_t>(parsed));
    }

    if (sizes.empty()) {
        throw std::invalid_argument("At least one message size is required.");
    }

    return sizes;
}

Options parse_options(int argc, char** argv) {
    Options options;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];

        if (i + 1 >= argc) {
            throw std::invalid_argument("Missing value for " + arg);
        }

        const std::string value = argv[++i];

        if (arg == "--sizes") {
            options.message_sizes = parse_sizes(value);
        } else if (arg == "--warmup") {
            options.warmup = std::stoi(value);
        } else if (arg == "--repetitions") {
            options.repetitions = std::stoi(value);
        } else if (arg == "--output") {
            options.output = value;
        } else {
            throw std::invalid_argument("Unknown argument: " + arg);
        }
    }

    if (options.warmup < 0 || options.repetitions <= 0) {
        throw std::invalid_argument(
            "Warm-up must be non-negative and repetitions must be positive."
        );
    }

    return options;
}

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);

    int rank = 0;
    int world_size = 0;

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &world_size);

    if (world_size != 2) {
        if (rank == 0) {
            std::cerr << "Error: ping-pong requires exactly 2 MPI processes.\n";
        }
        MPI_Finalize();
        return 1;
    }

    Options options;

    try {
        options = parse_options(argc, argv);
    } catch (const std::exception& error) {
        if (rank == 0) {
            std::cerr << "Argument error: " << error.what() << '\n';
        }
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }

    std::ofstream csv;

    if (rank == 0) {
        csv.open(options.output);

        if (!csv) {
            std::cerr << "Error: could not open output file: "
                      << options.output << '\n';
            MPI_Abort(MPI_COMM_WORLD, 1);
            return 1;
        }

        csv << "message_bytes,repetition_index,repetitions,"
               "round_trip_seconds,estimated_one_way_latency_seconds,"
               "effective_bandwidth_bytes_per_second\n";
        csv << std::setprecision(12);
    }

    for (const std::size_t message_size : options.message_sizes) {
        std::vector<char> buffer(message_size, 'x');
        char dummy = 0;
        char* data = message_size == 0 ? &dummy : buffer.data();

        MPI_Barrier(MPI_COMM_WORLD);

        // Warm-up exchanges are excluded from the recorded measurements.
        for (int i = 0; i < options.warmup; ++i) {
            if (rank == 0) {
                MPI_Send(data, static_cast<int>(message_size),
                         MPI_BYTE, 1, 0, MPI_COMM_WORLD);
                MPI_Recv(data, static_cast<int>(message_size),
                         MPI_BYTE, 1, 0, MPI_COMM_WORLD,
                         MPI_STATUS_IGNORE);
            } else {
                MPI_Recv(data, static_cast<int>(message_size),
                         MPI_BYTE, 0, 0, MPI_COMM_WORLD,
                         MPI_STATUS_IGNORE);
                MPI_Send(data, static_cast<int>(message_size),
                         MPI_BYTE, 0, 0, MPI_COMM_WORLD);
            }
        }

        MPI_Barrier(MPI_COMM_WORLD);

        for (int repetition = 1;
             repetition <= options.repetitions;
             ++repetition) {

            double round_trip_seconds = 0.0;

            if (rank == 0) {
                const double start = MPI_Wtime();

                MPI_Send(data, static_cast<int>(message_size),
                         MPI_BYTE, 1, 0, MPI_COMM_WORLD);
                MPI_Recv(data, static_cast<int>(message_size),
                         MPI_BYTE, 1, 0, MPI_COMM_WORLD,
                         MPI_STATUS_IGNORE);

                round_trip_seconds = MPI_Wtime() - start;

                const double one_way_latency =
                    round_trip_seconds / 2.0;

                const double bandwidth =
                    round_trip_seconds > 0.0
                        ? (2.0 * static_cast<double>(message_size))
                              / round_trip_seconds
                        : 0.0;

                csv << message_size << ','
                    << repetition << ','
                    << options.repetitions << ','
                    << round_trip_seconds << ','
                    << one_way_latency << ','
                    << bandwidth << '\n';
            } else {
                MPI_Recv(data, static_cast<int>(message_size),
                         MPI_BYTE, 0, 0, MPI_COMM_WORLD,
                         MPI_STATUS_IGNORE);
                MPI_Send(data, static_cast<int>(message_size),
                         MPI_BYTE, 0, 0, MPI_COMM_WORLD);
            }
        }
    }

    if (rank == 0) {
        csv.close();
        std::cout << "Ping-pong measurements saved to: "
                  << options.output << '\n';
    }

    MPI_Finalize();
    return 0;
}
