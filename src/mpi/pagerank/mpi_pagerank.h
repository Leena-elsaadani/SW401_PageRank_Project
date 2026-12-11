#pragma once

// Distributed PageRank over MPI (Phase 2, Member 2).
//
// Input: one Partition per rank, built by Member 1's BuildPartition
// (src/mpi/partitioning). Each rank owns the contiguous vertex block
// [local_start, local_end) and stores the incoming-edge CSR rows of those
// vertices. Sources of those edges that are owned by another rank are listed in
// ghost_vertices / ghost_owner_ranks / ghost_out_degree.
//
// Per iteration, each rank:
//   1. exchanges the previous ranks of ghost vertices point-to-point
//      (MPI_Irecv / MPI_Isend / MPI_Waitall, only between ranks that share edges),
//   2. computes the new ranks of its own vertices,
//   3. joins one MPI_Allreduce of {global L1 error, next dangling mass}.
// All ranks see the same reduced error, so they agree on termination.
//
// The update rule, convergence test and returned vector match Phase 1
// sequential::ComputePageRank (same formula, L1 error < tolerance, same
// iteration count, same vector returned on convergence and at max_iterations).

#include <mpi.h>

#include <cstddef>
#include <vector>

#include "partition.h"

namespace sw401 {
namespace mpi {

// Point-to-point plan for ghost exchange, derived once from a Partition.
struct GhostExchangePlan {
    // Peers this rank receives ghost ranks from; the values for recv_peers[i]
    // land in ghost slots [recv_offsets[i], recv_offsets[i] + recv_counts[i]).
    std::vector<int> recv_peers;
    std::vector<int> recv_counts;
    std::vector<int> recv_offsets;
    // recv_ghost_indices[k] is the Partition ghost index stored in received slot k.
    std::vector<int> recv_ghost_indices;
    // Peers this rank sends owned ranks to; send_local_indices lists local
    // vertex indices (0-based within the block) in the order each peer wants.
    std::vector<int> send_peers;
    std::vector<int> send_counts;
    std::vector<int> send_offsets;
    std::vector<int> send_local_indices;
};

// Collective over comm. Builds the plan with MPI_Alltoall (counts) and
// MPI_Alltoallv (requested vertex IDs).
GhostExchangePlan BuildGhostExchangePlan(const Partition& partition, MPI_Comm comm);

struct MpiPageRankResult {
    std::size_t local_start = 0;
    std::size_t local_end = 0;
    std::vector<double> local_ranks;  // ranks of [local_start, local_end)
    int iterations = 0;               // identical on every rank
    double error = 0.0;               // final global L1 difference
    bool converged = false;           // error < tolerance
    double rank_sum = 0.0;            // global sum of final ranks
    double solver_seconds = 0.0;      // max across ranks, iteration loop only
    double communication_seconds = 0.0;  // max across ranks (exchange + collectives)
    double computation_seconds = 0.0;    // max across ranks (local work)
};

// Collective over comm. partition.rank / process_count must match comm.
// Throws std::invalid_argument on invalid parameters (same rules as Phase 1);
// every rank receives identical arguments, so every rank throws together.
MpiPageRankResult ComputeMpiPageRank(const Partition& partition,
                                     MPI_Comm comm,
                                     double damping_factor = 0.85,
                                     double tolerance = 1e-8,
                                     int max_iterations = 100);

// Collective over comm (MPI_Gatherv). Returns the full global rank vector on
// root and an empty vector on every other rank.
std::vector<double> GatherGlobalRanks(const MpiPageRankResult& result,
                                      std::size_t global_node_count,
                                      MPI_Comm comm,
                                      int root = 0);

}  // namespace mpi
}  // namespace sw401
