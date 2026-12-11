
#include <mpi.h>

#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

struct Options {
    std::vector<int> sizes{
        0, 1, 8, 64, 256, 1024, 4096, 16384, 65536, 262144, 1048576
    };
    int warmup = 20;
    int repetitions = 100;
    std::uint64_t compute_iterations = 1000000;
    std::string output = "results/phase2/communication/overlap.csv";
};

std::vector<int> parse_sizes(const std::string& input) {
    std::vector<int> sizes;
    std::stringstream stream(input);
    std::string item;

    while (std::getline(stream, item, ',')) {
        std::size_t used = 0;
        unsigned long long value = std::stoull(item, &used);

        if (used != item.size() ||
            value > static_cast<unsigned long long>(
                std::numeric_limits<int>::max())) {
            throw std::invalid_argument("Invalid message size: " + item);
        }

        sizes.push_back(static_cast<int>(value));
    }

    if (sizes.empty()) {
        throw std::invalid_argument("At least one message size is required.");
    }

    return sizes;
}

Options parse_options(int argc, char** argv) {
    Options options;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];

        if (arg == "--sizes" && i + 1 < argc) {
            options.sizes = parse_sizes(argv[++i]);
        } else if (arg == "--warmup" && i + 1 < argc) {
            options.warmup = std::stoi(argv[++i]);
        } else if (arg == "--repetitions" && i + 1 < argc) {
            options.repetitions = std::stoi(argv[++i]);
        } else if (arg == "--compute-iterations" && i + 1 < argc) {
            options.compute_iterations = std::stoull(argv[++i]);
        } else if (arg == "--output" && i + 1 < argc) {
            options.output = argv[++i];
        } else {
            throw std::invalid_argument("Unknown or incomplete argument: " + arg);
        }
    }

    if (options.warmup < 0 || options.repetitions <= 0) {
        throw std::invalid_argument("Invalid warmup or repetition count.");
    }

    return options;
}

// Independent CPU work: it does not read the incoming message.
std::uint64_t independent_work(std::uint64_t iterations) {
    std::uint64_t value = 123456789ULL;

    for (std::uint64_t i = 0; i < iterations; ++i) {
        value = value * 6364136223846793005ULL
              + i + 1442695040888963407ULL;
    }

    return value;
}

bool received_valid_payload(const std::vector<char>& buffer, int peer) {
    const char expected = static_cast<char>('A' + peer);

    return std::all_of(
        buffer.begin(), buffer.end(),
        [expected](char value) { return value == expected; }
    );
}

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);

    int rank = 0;
    int world_size = 0;

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &world_size);

    if (world_size != 2) {
        if (rank == 0) {
            std::cerr << "This experiment requires exactly 2 MPI ranks.\n";
        }
        MPI_Abort(MPI_COMM_WORLD, 1);
    }

    Options options;

    try {
        options = parse_options(argc, argv);
    } catch (const std::exception& error) {
        if (rank == 0) {
            std::cerr << "Argument error: " << error.what() << '\n';
        }
        MPI_Abort(MPI_COMM_WORLD, 1);
    }

    std::ofstream csv;

    if (rank == 0) {
        csv.open(options.output);

        if (!csv) {
            std::cerr << "Cannot open output file: " << options.output << '\n';
            MPI_Abort(MPI_COMM_WORLD, 1);
        }

        csv << "message_bytes,mode,repetition_index,repetitions,"
               "communication_only_seconds,independent_computation_seconds,"
               "post_to_completion_seconds,wait_seconds,total_seconds,checksum\n";
        csv << std::setprecision(12);
    }

    const int peer = 1 - rank;

    for (int message_size : options.sizes) {
        std::vector<char> send_buffer(
            static_cast<std::size_t>(message_size),
            static_cast<char>('A' + rank)
        );
        std::vector<char> recv_buffer(
            static_cast<std::size_t>(message_size), '\0'
        );

        char dummy_send = static_cast<char>('A' + rank);
        char dummy_recv = '\0';

        char* send_data = message_size == 0
            ? &dummy_send : send_buffer.data();
        char* recv_data = message_size == 0
            ? &dummy_recv : recv_buffer.data();

        // Warm up both communication approaches.
        for (int i = 0; i < options.warmup; ++i) {
            MPI_Sendrecv(
                send_data, message_size, MPI_CHAR, peer, 10,
                recv_data, message_size, MPI_CHAR, peer, 10,
                MPI_COMM_WORLD, MPI_STATUS_IGNORE
            );

            independent_work(options.compute_iterations);

            MPI_Request requests[2];

            MPI_Irecv(
                recv_data, message_size, MPI_CHAR, peer, 20,
                MPI_COMM_WORLD, &requests[0]
            );
            MPI_Isend(
                send_data, message_size, MPI_CHAR, peer, 20,
                MPI_COMM_WORLD, &requests[1]
            );

            independent_work(options.compute_iterations);
            MPI_Waitall(2, requests, MPI_STATUSES_IGNORE);
        }

        // Each rank records its own times. We reduce with MPI_MAX so
        // the CSV reports the slower rank's elapsed time per repetition.
        std::vector<double> local_comm(options.repetitions, 0.0);
        std::vector<double> local_compute(options.repetitions, 0.0);
        std::vector<double> local_post_completion(options.repetitions, 0.0);
        std::vector<double> local_wait(options.repetitions, 0.0);
        std::vector<double> local_total(options.repetitions, 0.0);
        std::vector<double> global_comm(options.repetitions);
        std::vector<double> global_compute(options.repetitions);
        std::vector<double> global_post_completion(options.repetitions);
        std::vector<double> global_wait(options.repetitions);
        std::vector<double> global_total(options.repetitions);

        // Blocking baseline.
        MPI_Barrier(MPI_COMM_WORLD);

        std::vector<std::uint64_t> checksums(
            options.repetitions, 0
        );

        for (int i = 0; i < options.repetitions; ++i) {
            const double start = MPI_Wtime();

            MPI_Sendrecv(
                send_data, message_size, MPI_CHAR, peer, 10,
                recv_data, message_size, MPI_CHAR, peer, 10,
                MPI_COMM_WORLD, MPI_STATUS_IGNORE
            );

            const double communication_end = MPI_Wtime();

            checksums[i] = independent_work(options.compute_iterations);

            const double end = MPI_Wtime();

            local_comm[i] = communication_end - start;
            local_compute[i] = end - communication_end;
            local_total[i] = end - start;

            if (!received_valid_payload(recv_buffer, peer)) {
                MPI_Abort(MPI_COMM_WORLD, 2);
            }
        }

        MPI_Reduce(local_comm.data(), global_comm.data(),
                   options.repetitions, MPI_DOUBLE, MPI_MAX, 0,
                   MPI_COMM_WORLD);
        MPI_Reduce(local_compute.data(), global_compute.data(),
                   options.repetitions, MPI_DOUBLE, MPI_MAX, 0,
                   MPI_COMM_WORLD);
        MPI_Reduce(local_total.data(), global_total.data(),
                   options.repetitions, MPI_DOUBLE, MPI_MAX, 0,
                   MPI_COMM_WORLD);

        if (rank == 0) {
            for (int i = 0; i < options.repetitions; ++i) {
                csv << message_size << ",blocking," << i + 1 << ","
                    << options.repetitions << ","
                    << global_comm[i] << ","
                    << global_compute[i] << ",,"
                    << 0.0 << ","
                    << global_total[i] << ","
                    << checksums[i] << '\n';
            }
        }

        // Nonblocking communication with independent work in flight.
        MPI_Barrier(MPI_COMM_WORLD);

        std::fill(checksums.begin(), checksums.end(), 0);

        for (int i = 0; i < options.repetitions; ++i) {
            MPI_Request requests[2];

            const double start = MPI_Wtime();

            MPI_Irecv(
                recv_data, message_size, MPI_CHAR, peer, 20,
                MPI_COMM_WORLD, &requests[0]
            );
            MPI_Isend(
                send_data, message_size, MPI_CHAR, peer, 20,
                MPI_COMM_WORLD, &requests[1]
            );

            const double compute_start = MPI_Wtime();

            checksums[i] = independent_work(options.compute_iterations);

            const double compute_end = MPI_Wtime();

            MPI_Waitall(2, requests, MPI_STATUSES_IGNORE);

            const double end = MPI_Wtime();

            local_compute[i] = compute_end - compute_start;
            local_post_completion[i] = end - start;
            local_wait[i] = end - compute_end;
            local_total[i] = end - start;

            if (!received_valid_payload(recv_buffer, peer)) {
                MPI_Abort(MPI_COMM_WORLD, 2);
            }
        }

        MPI_Reduce(local_compute.data(), global_compute.data(),
                   options.repetitions, MPI_DOUBLE, MPI_MAX, 0,
                   MPI_COMM_WORLD);
        MPI_Reduce(local_post_completion.data(),
                   global_post_completion.data(),
                   options.repetitions, MPI_DOUBLE, MPI_MAX, 0,
                   MPI_COMM_WORLD);
        MPI_Reduce(local_wait.data(), global_wait.data(),
                   options.repetitions, MPI_DOUBLE, MPI_MAX, 0,
                   MPI_COMM_WORLD);
        MPI_Reduce(local_total.data(), global_total.data(),
                   options.repetitions, MPI_DOUBLE, MPI_MAX, 0,
                   MPI_COMM_WORLD);

        if (rank == 0) {
            for (int i = 0; i < options.repetitions; ++i) {
                csv << message_size << ",nonblocking," << i + 1 << ","
                    << options.repetitions << ",,"
                    << global_compute[i] << ","
                    << global_post_completion[i] << ","
                    << global_wait[i] << ","
                    << global_total[i] << ","
                    << checksums[i] << '\n';
            }
        }
    }

    if (rank == 0) {
        csv.close();
        std::cout << "Overlap measurements saved to: "
                  << options.output << '\n';
    }

    MPI_Finalize();
    return 0;
}
