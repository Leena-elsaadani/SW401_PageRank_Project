#include "mpi_pagerank.h"

#include <algorithm>
#include <climits>
#include <cmath>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

namespace sw401 {
namespace mpi {
namespace {

constexpr int kGhostExchangeTag = 401;

void CheckMpi(int code, const char* what) {
    if (code != MPI_SUCCESS) {
        throw std::runtime_error(std::string("MPI call failed: ") + what);
    }
}

int CheckedInt(std::size_t value, const char* what) {
    if (value > static_cast<std::size_t>(INT_MAX)) {
        throw std::overflow_error(std::string(what) + " does not fit in an MPI int count");
    }
    return static_cast<int>(value);
}

// Partition fields must agree with the communicator and with each other.
void ValidatePartition(const Partition& partition, MPI_Comm comm) {
    int size = 0;
    int rank = 0;
    CheckMpi(MPI_Comm_size(comm, &size), "MPI_Comm_size");
    CheckMpi(MPI_Comm_rank(comm, &rank), "MPI_Comm_rank");
    if (partition.process_count != size || partition.rank != rank) {
        throw std::invalid_argument("Partition was built for a different rank/communicator size");
    }
    if (partition.local_start > partition.local_end ||
        partition.local_end > partition.global_node_count) {
        throw std::invalid_argument("Partition ownership range is invalid");
    }
    const std::size_t local = partition.LocalNodeCount();
    if (partition.row_offsets.size() != local + 1 || partition.local_out_degree.size() != local) {
        throw std::invalid_argument("Partition local CSR arrays have inconsistent sizes");
    }
    if (partition.row_offsets.back() != partition.column_indices.size()) {
        throw std::invalid_argument("Partition row_offsets do not cover column_indices");
    }
    const std::size_t ghosts = partition.GhostCount();
    if (partition.ghost_owner_ranks.size() != ghosts || partition.ghost_out_degree.size() != ghosts) {
        throw std::invalid_argument("Partition ghost arrays have inconsistent sizes");
    }
    for (std::size_t g = 0; g < ghosts; ++g) {
        const int owner = partition.ghost_owner_ranks[g];
        if (owner < 0 || owner >= size || owner == rank) {
            throw std::invalid_argument("Partition ghost owner rank is invalid");
        }
    }
}

// Map every CSR source to an index into [local values | ghost values].
std::vector<int> BuildSourceSlots(const Partition& partition) {
    const std::size_t local = partition.LocalNodeCount();
    // Ghost lookup by global ID. Member 1 emits ghosts sorted (std::map); sort a
    // copy anyway so this does not depend on that detail.
    std::vector<std::pair<int, int>> ghost_lookup;  // (global id, ghost index)
    ghost_lookup.reserve(partition.GhostCount());
    for (std::size_t g = 0; g < partition.GhostCount(); ++g) {
        ghost_lookup.emplace_back(partition.ghost_vertices[g], static_cast<int>(g));
    }
    std::sort(ghost_lookup.begin(), ghost_lookup.end());

    std::vector<int> slots(partition.column_indices.size());
    for (std::size_t e = 0; e < partition.column_indices.size(); ++e) {
        const int source = partition.column_indices[e];
        if (source < 0) {
            throw std::invalid_argument("Partition contains a negative source vertex");
        }
        const auto id = static_cast<std::size_t>(source);
        if (id >= partition.local_start && id < partition.local_end) {
            slots[e] = static_cast<int>(id - partition.local_start);
            continue;
        }
        const auto it = std::lower_bound(ghost_lookup.begin(), ghost_lookup.end(),
                                         std::make_pair(source, INT_MIN));
        if (it == ghost_lookup.end() || it->first != source) {
            throw std::invalid_argument("Remote source vertex " + std::to_string(source) +
                                        " is missing from the ghost list");
        }
        slots[e] = static_cast<int>(local) + it->second;
    }
    return slots;
}

}  // namespace

GhostExchangePlan BuildGhostExchangePlan(const Partition& partition, MPI_Comm comm) {
    ValidatePartition(partition, comm);
    const int size = partition.process_count;
    const std::size_t ghosts = partition.GhostCount();

    // Receive side: group ghost slots by owner (stable, so IDs stay ascending).
    GhostExchangePlan plan;
    plan.recv_ghost_indices.resize(ghosts);
    std::iota(plan.recv_ghost_indices.begin(), plan.recv_ghost_indices.end(), 0);
    std::stable_sort(plan.recv_ghost_indices.begin(), plan.recv_ghost_indices.end(),
                     [&](int a, int b) {
                         return partition.ghost_owner_ranks[static_cast<std::size_t>(a)] <
                                partition.ghost_owner_ranks[static_cast<std::size_t>(b)];
                     });

    std::vector<int> request_counts(static_cast<std::size_t>(size), 0);
    for (int owner : partition.ghost_owner_ranks) {
        ++request_counts[static_cast<std::size_t>(owner)];
    }
    std::vector<int> request_displs(static_cast<std::size_t>(size), 0);
    for (int p = 1; p < size; ++p) {
        request_displs[static_cast<std::size_t>(p)] =
            request_displs[static_cast<std::size_t>(p - 1)] + request_counts[static_cast<std::size_t>(p - 1)];
    }
    std::vector<int> requested_ids(ghosts);
    for (std::size_t k = 0; k < ghosts; ++k) {
        requested_ids[k] = partition.ghost_vertices[static_cast<std::size_t>(plan.recv_ghost_indices[k])];
    }
    for (int p = 0; p < size; ++p) {
        const int count = request_counts[static_cast<std::size_t>(p)];
        if (count > 0) {
            plan.recv_peers.push_back(p);
            plan.recv_counts.push_back(count);
            plan.recv_offsets.push_back(request_displs[static_cast<std::size_t>(p)]);
        }
    }

    // Tell every owner how many of its vertices we need (collective).
    std::vector<int> serve_counts(static_cast<std::size_t>(size), 0);
    CheckMpi(MPI_Alltoall(request_counts.data(), 1, MPI_INT,
                          serve_counts.data(), 1, MPI_INT, comm), "MPI_Alltoall");
    std::vector<int> serve_displs(static_cast<std::size_t>(size), 0);
    for (int p = 1; p < size; ++p) {
        serve_displs[static_cast<std::size_t>(p)] =
            serve_displs[static_cast<std::size_t>(p - 1)] + serve_counts[static_cast<std::size_t>(p - 1)];
    }
    const std::size_t total_serve = static_cast<std::size_t>(
        serve_displs.back() + serve_counts.back());

    // Send the requested global IDs to their owners (collective).
    std::vector<int> served_ids(total_serve);
    CheckMpi(MPI_Alltoallv(requested_ids.data(), request_counts.data(), request_displs.data(), MPI_INT,
                           served_ids.data(), serve_counts.data(), serve_displs.data(), MPI_INT, comm),
             "MPI_Alltoallv");

    plan.send_local_indices.resize(total_serve);
    for (std::size_t k = 0; k < total_serve; ++k) {
        const auto id = static_cast<std::size_t>(served_ids[k]);
        if (served_ids[k] < 0 || id < partition.local_start || id >= partition.local_end) {
            throw std::runtime_error("A peer requested a vertex this rank does not own");
        }
        plan.send_local_indices[k] = static_cast<int>(id - partition.local_start);
    }
    for (int p = 0; p < size; ++p) {
        const int count = serve_counts[static_cast<std::size_t>(p)];
        if (count > 0) {
            plan.send_peers.push_back(p);
            plan.send_counts.push_back(count);
            plan.send_offsets.push_back(serve_displs[static_cast<std::size_t>(p)]);
        }
    }
    return plan;
}

MpiPageRankResult ComputeMpiPageRank(const Partition& partition,
                                     MPI_Comm comm,
                                     double damping_factor,
                                     double tolerance,
                                     int max_iterations) {
    ValidatePartition(partition, comm);
    MpiPageRankResult result;
    result.local_start = partition.local_start;
    result.local_end = partition.local_end;

    const std::size_t node_count = partition.global_node_count;
    if (node_count == 0) {
        return result;  // Same as Phase 1: empty graph, zero iterations.
    }
    if (damping_factor <= 0.0 || damping_factor >= 1.0) {
        throw std::invalid_argument("Damping factor must be in the open interval (0, 1).");
    }
    if (tolerance <= 0.0) {
        throw std::invalid_argument("Tolerance must be positive.");
    }
    if (max_iterations <= 0) {
        throw std::invalid_argument("Maximum iteration count must be positive.");
    }

    const std::size_t local = partition.LocalNodeCount();
    const std::size_t ghosts = partition.GhostCount();
    CheckedInt(local + ghosts, "local + ghost vertex count");

    const GhostExchangePlan plan = BuildGhostExchangePlan(partition, comm);
    const std::vector<int> source_slots = BuildSourceSlots(partition);
    const auto& offsets = partition.row_offsets;
    const auto& out_degree = partition.local_out_degree;

    const double n = static_cast<double>(node_count);
    const double base_rank = (1.0 - damping_factor) / n;
    std::vector<double> previous(local, 1.0 / n);
    std::vector<double> current(local, 0.0);
    std::vector<double> contribution(local + ghosts, 0.0);  // rank / out-degree per slot
    std::vector<double> send_buffer(plan.send_local_indices.size());
    std::vector<double> recv_buffer(ghosts);
    std::vector<MPI_Request> requests(plan.recv_peers.size() + plan.send_peers.size(), MPI_REQUEST_NULL);

    double communication = 0.0;
    double computation = 0.0;

    // Dangling mass of the initial vector (outside the timed loop, like Phase 1
    // which only times iterations; it is folded into the loop's reduction after).
    double dangling_mass = 0.0;
    {
        double local_dangling = 0.0;
        for (std::size_t i = 0; i < local; ++i) {
            if (out_degree[i] == 0) local_dangling += previous[i];
        }
        CheckMpi(MPI_Allreduce(&local_dangling, &dangling_mass, 1, MPI_DOUBLE, MPI_SUM, comm),
                 "MPI_Allreduce(initial dangling)");
    }

    CheckMpi(MPI_Barrier(comm), "MPI_Barrier");
    const double loop_start = MPI_Wtime();

    for (int iteration = 1; iteration <= max_iterations; ++iteration) {
        // 1. Post the ghost exchange of previous ranks (point-to-point).
        double t0 = MPI_Wtime();
        for (std::size_t k = 0; k < plan.send_local_indices.size(); ++k) {
            send_buffer[k] = previous[static_cast<std::size_t>(plan.send_local_indices[k])];
        }
        double t1 = MPI_Wtime();
        computation += t1 - t0;
        std::size_t request = 0;
        for (std::size_t i = 0; i < plan.recv_peers.size(); ++i) {
            CheckMpi(MPI_Irecv(recv_buffer.data() + plan.recv_offsets[i], plan.recv_counts[i], MPI_DOUBLE,
                               plan.recv_peers[i], kGhostExchangeTag, comm, &requests[request++]),
                     "MPI_Irecv");
        }
        for (std::size_t i = 0; i < plan.send_peers.size(); ++i) {
            CheckMpi(MPI_Isend(send_buffer.data() + plan.send_offsets[i], plan.send_counts[i], MPI_DOUBLE,
                               plan.send_peers[i], kGhostExchangeTag, comm, &requests[request++]),
                     "MPI_Isend");
        }
        t0 = MPI_Wtime();
        communication += t0 - t1;

        // 2. Local contributions do not need remote data: overlap with the exchange.
        for (std::size_t i = 0; i < local; ++i) {
            contribution[i] = out_degree[i] > 0 ? previous[i] / static_cast<double>(out_degree[i]) : 0.0;
        }
        t1 = MPI_Wtime();
        computation += t1 - t0;

        // 3. Wait for every ghost value (and for our sends to release send_buffer).
        CheckMpi(MPI_Waitall(static_cast<int>(requests.size()), requests.data(), MPI_STATUSES_IGNORE),
                 "MPI_Waitall");
        t0 = MPI_Wtime();
        communication += t0 - t1;

        // 4. Ghost contributions, then the PageRank update of owned vertices.
        for (std::size_t k = 0; k < ghosts; ++k) {
            const auto g = static_cast<std::size_t>(plan.recv_ghost_indices[k]);
            const int degree = partition.ghost_out_degree[g];
            contribution[local + g] = degree > 0 ? recv_buffer[k] / static_cast<double>(degree) : 0.0;
        }
        const double dangling_share = damping_factor * dangling_mass / n;
        double local_sums[2] = {0.0, 0.0};  // {L1 error, next dangling mass}
        for (std::size_t i = 0; i < local; ++i) {
            double incoming = 0.0;
            for (std::size_t e = offsets[i]; e < offsets[i + 1]; ++e) {
                incoming += contribution[static_cast<std::size_t>(source_slots[e])];
            }
            const double value = base_rank + dangling_share + damping_factor * incoming;
            current[i] = value;
            local_sums[0] += std::abs(value - previous[i]);
            if (out_degree[i] == 0) local_sums[1] += value;
        }
        t1 = MPI_Wtime();
        computation += t1 - t0;

        // 5. One collective gives every rank the same global error and dangling mass.
        double global_sums[2] = {0.0, 0.0};
        CheckMpi(MPI_Allreduce(local_sums, global_sums, 2, MPI_DOUBLE, MPI_SUM, comm),
                 "MPI_Allreduce(error, dangling)");
        communication += MPI_Wtime() - t1;

        result.iterations = iteration;
        result.error = global_sums[0];
        previous.swap(current);
        dangling_mass = global_sums[1];
        if (global_sums[0] < tolerance) {
            result.converged = true;
            break;
        }
    }
    const double local_elapsed = MPI_Wtime() - loop_start;

    result.local_ranks = std::move(previous);  // newest vector after the last swap

    double local_times[3] = {local_elapsed, communication, computation};
    double max_times[3] = {0.0, 0.0, 0.0};
    CheckMpi(MPI_Allreduce(local_times, max_times, 3, MPI_DOUBLE, MPI_MAX, comm), "MPI_Allreduce(times)");
    result.solver_seconds = max_times[0];
    result.communication_seconds = max_times[1];
    result.computation_seconds = max_times[2];

    double local_sum = 0.0;
    for (double value : result.local_ranks) local_sum += value;
    CheckMpi(MPI_Allreduce(&local_sum, &result.rank_sum, 1, MPI_DOUBLE, MPI_SUM, comm),
             "MPI_Allreduce(rank_sum)");
    return result;
}

std::vector<double> GatherGlobalRanks(const MpiPageRankResult& result,
                                      std::size_t global_node_count,
                                      MPI_Comm comm,
                                      int root) {
    int size = 0;
    int rank = 0;
    CheckMpi(MPI_Comm_size(comm, &size), "MPI_Comm_size");
    CheckMpi(MPI_Comm_rank(comm, &rank), "MPI_Comm_rank");
    CheckedInt(global_node_count, "global node count");

    int local_count = CheckedInt(result.local_ranks.size(), "local rank count");
    std::vector<int> counts(rank == root ? static_cast<std::size_t>(size) : 0U);
    CheckMpi(MPI_Gather(&local_count, 1, MPI_INT, counts.data(), 1, MPI_INT, root, comm), "MPI_Gather");

    std::vector<int> displs;
    std::vector<double> global;
    if (rank == root) {
        displs.assign(static_cast<std::size_t>(size), 0);
        for (int p = 1; p < size; ++p) {
            displs[static_cast<std::size_t>(p)] =
                displs[static_cast<std::size_t>(p - 1)] + counts[static_cast<std::size_t>(p - 1)];
        }
        const std::size_t total = static_cast<std::size_t>(displs.back() + counts.back());
        if (total != global_node_count) {
            // Still join the Gatherv below with a correctly sized buffer to avoid a
            // hang, then report the mismatch.
            global.resize(total);
        } else {
            global.resize(global_node_count);
        }
    }
    CheckMpi(MPI_Gatherv(result.local_ranks.data(), local_count, MPI_DOUBLE,
                         global.data(), counts.data(), displs.data(), MPI_DOUBLE, root, comm),
             "MPI_Gatherv");
    if (rank == root && global.size() != global_node_count) {
        throw std::runtime_error("Gathered rank count does not match the global node count");
    }
    return global;
}

}  // namespace mpi
}  // namespace sw401
