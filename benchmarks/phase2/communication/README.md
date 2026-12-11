# Member 3 — MPI Communication Experiments

## 1. Overview

This directory contains the communication benchmarks for Phase 2 of the SW401 PageRank project.

The experiments evaluate:

1. MPI message latency and effective bandwidth using a ping-pong benchmark.
2. Blocking versus nonblocking MPI communication while performing independent computation.

These are standalone experiments. They do not modify or form part of the production PageRank implementation.

## 2. Requirements

- C++17 compiler
- MPI implementation (tested with Open MPI 4.1.6)
- Python 3
- Python Matplotlib (for plots)

## 3. Files

| File | Description |
|---|---|
| `ping_pong.cpp` | Two-rank MPI ping-pong benchmark |
| `overlap.cpp` | Blocking/nonblocking communication experiment |

The runner and analysis scripts are located in `scripts/phase2/`.

## 4. Ping-Pong Benchmark

### Method

Exactly two MPI ranks participate:

- Rank 0 sends a message to rank 1.
- Rank 1 receives and returns the message.
- Rank 0 measures the complete round-trip time using `MPI_Wtime()`.

Warm-up iterations are performed before measurements are recorded. Each message size is then measured repeatedly.

### Message sizes

The default message sizes are:

`0, 1, 8, 64, 256, 1024, 4096, 16384, 65536, 262144, 1048576` bytes.

The benchmark records one CSV row per measured repetition.

### Metrics

Round-trip time:

`RTT = time_after_receive - time_before_send`

Estimated one-way latency:

`One-way latency = RTT / 2`

Effective bandwidth:

`Bandwidth = (2 × message_bytes) / RTT`

Bandwidth is reported in bytes per second in the raw CSV. The analysis script converts it to GB/s for plotting.

The one-way latency is an estimate based on the assumption that the two directions have approximately symmetric communication costs.

## 5. Blocking vs. Nonblocking Experiment

### Method

Two MPI ranks exchange messages in both directions.

Two communication modes are compared:

**Blocking baseline**
- Uses `MPI_Sendrecv()`.
- Performs independent computation after communication completes.

**Nonblocking mode**
- Posts `MPI_Irecv()` and `MPI_Isend()`.
- Performs independent computation while requests are outstanding.
- Calls `MPI_Waitall()` before accessing the received data.

The independent computation does not depend on the incoming message.

Received payloads are validated after communication completes.

### Measurements

The experiment records:

- Communication-only time for the blocking baseline.
- Independent computation time.
- Nonblocking post-to-completion time.
- Time spent waiting after independent computation.
- Total elapsed time.

Nonblocking communication-only time is intentionally not reported as an isolated measurement because communication and computation are allowed to proceed concurrently.

### Interpretation

Using nonblocking MPI calls does not automatically establish communication/computation overlap or guarantee a speedup.

The experiment compares measured total execution times and remaining wait times. Any performance conclusions must account for timing variability and the execution environment.

## 6. Running the Experiments

From the repository root:

```bash
./scripts/phase2/run_communication.sh
```

The script compiles both benchmarks using C++17 and `-O3`, then runs them with exactly two MPI ranks.

The script uses Open MPI's `--oversubscribe` option to support environments that expose fewer MPI execution slots than requested.

### Configurable parameters

The runner supports environment-variable overrides.

For example:

```bash
PING_PONG_REPETITIONS=2000 \
OVERLAP_REPETITIONS=200 \
COMPUTE_ITERATIONS=1000000 \
./scripts/phase2/run_communication.sh
```

Other available settings:

- `PING_PONG_SIZES`
- `PING_PONG_WARMUP`
- `PING_PONG_REPETITIONS`
- `OVERLAP_SIZES`
- `OVERLAP_WARMUP`
- `OVERLAP_REPETITIONS`
- `COMPUTE_ITERATIONS`
- `MPICXX`
- `MPIRUN`

## 7. Analyzing Results

After running the benchmarks:

```bash
python3 scripts/phase2/analyze_communication.py
```

The analysis script calculates medians and 90th-percentile total execution times where applicable, produces summary CSV files, and generates plots.

## 8. Results

Raw measurements and generated analysis files are stored in:

`results/phase2/communication/`

### Ping-pong observations

The measured median effective bandwidth increased with message size up to 256 KiB, reaching approximately 13.22 GB/s. At 1 MiB, it decreased to approximately 8.75 GB/s.

The estimated one-way latency varied across message sizes. Small-message results were not perfectly monotonic.

### Blocking vs. nonblocking observations

The initial experiment showed broadly comparable blocking and nonblocking median execution times, except for a substantial nonblocking slowdown at 64 KiB.

A separate validation experiment repeated 16 KiB, 64 KiB, and 256 KiB messages with 500 repetitions per mode. The 64 KiB slowdown was not reproduced.

The validation results showed nearly identical blocking and nonblocking medians:

| Message size | Blocking median | Nonblocking median |
|---:|---:|---:|
| 16 KiB | 1.159377 ms | 1.161271 ms |
| 64 KiB | 1.165671 ms | 1.162723 ms |
| 256 KiB | 1.187621 ms | 1.185936 ms |

Overall, these measurements did not demonstrate a consistent performance advantage for nonblocking communication.

## 9. Limitations

- Measurements were collected in a shared Codespaces environment using Open MPI 4.1.6.
- Background system activity can affect timing measurements.
- The ping-pong one-way latency is estimated as half the round-trip time.
- Effective bandwidth is a benchmark metric, not a guarantee of application-level PageRank throughput.
- Nonblocking communication does not guarantee asynchronous progress or actual communication/computation overlap on every MPI implementation.
- Results should be interpreted in the context of the execution environment and measurement variability.