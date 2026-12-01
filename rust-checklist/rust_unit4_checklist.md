# Unit 4 Progress Checklist: Concurrency — Async I/O (`tokio`) & CPU Parallelism (`rayon`)

> **Goal:** Learn the difference between **CPU-bound parallelism** (`std::thread` / `rayon`) and **I/O-bound concurrency** (`async` / `tokio`) by speeding up both your 10.6M-row CSV analysis and multi-quarter Medicaid downloads.
>
> **Prerequisite:** [Unit 3 Checklist](rust_unit3_checklist.md)

---

## Lesson 4.1 — OS Threads, `move` Closures & Channels
*Concepts: `std::thread::spawn`, `std::thread::scope`, `move` closures, `std::sync::mpsc`, `Send` & `Sync`*
*Companion reading: The Rust Book Ch. 16 (Fearless Concurrency)*

- [ ] Make your `SdudStats` aggregation struct mergeable by implementing `fn merge(&mut self, other: SdudStats)`
- [ ] Write a small experiment using `std::thread::scope` to process `sdud_2024.csv` and `sdud_2025.csv` simultaneously on 2 OS threads
- [ ] Try passing results back with `std::sync::mpsc::channel` (and compare it with returning values directly from scoped thread join handles)
- [ ] **Verify:** Combined 2024 + 2025 totals match sequential processing to the exact cent, and wall time drops noticeably

---

## Lesson 4.2 — Data Parallelism Across Files with `rayon`
*Concepts: Work-stealing thread pools, `rayon::prelude::*`, `.par_iter()`, `.fold()` + `.reduce()`*

- [ ] Add `rayon` to `Cargo.toml`
- [ ] Allow `rx inspect` to accept multiple CSV paths (e.g., `rx inspect data/raw/sdud/download_on=2026-11-25/*.csv`)
- [ ] Process all input files in parallel using `.par_iter().try_fold(...).try_reduce(...)` (or `.par_iter().map(...).collect::<Result<Vec<_>>>()?` then merge)
- [ ] Add a `--threads <N>` flag (or compare 1 thread vs all cores) and benchmark across both 486 MB files
- [ ] **Verify:** `cargo test` passes unit tests for `SdudStats::merge`, and parallel multi-file results match single-threaded results exactly

---

## Lesson 4.3 — Parallel Chunking Inside a Single 486 MB CSV
*Concepts: File seeking (`Seek`, `SeekFrom`), byte-range splitting on `\n` boundaries, parallel map-reduce*

- [ ] Write a helper `split_csv_byte_ranges(path: &Path, num_chunks: usize) -> Result<Vec<(u64, u64)>>` that:
  - [ ] Skips the header row on chunk 0
  - [ ] Seeks near each chunk boundary and advances to the next `\n` byte so no row is ever cut in half
  - [ ] Handles small files gracefully (returning 1 chunk when the file is tiny)
- [ ] Parse each `(start, end)` byte range in parallel using `rayon` (`File::open` + `seek(SeekFrom::Start(start))` + `.take(end - start)`), building a per-thread `SdudStats` and merging at the end
- [ ] Write unit tests on a small multi-line CSV with `num_chunks = 1, 2, 4, 8` verifying that chunking never drops or duplicates a single row
- [ ] **Benchmark lab:** Time single-threaded vs multi-core chunked parsing on `sdud_2024.csv` (5.3M rows) and record your speedup (e.g., rows/sec and MB/sec!)
- [ ] **Verify:** Parallel chunked totals on `sdud_2024.csv` match Lesson 2.4's single-threaded totals **to the exact row and cent**

---

## Lesson 4.4 — Async Foundations (`async` / `await` & `tokio`)
*Concepts: `Future`, `async fn`, `.await`, `#[tokio::main]`, async `reqwest`, never blocking the async executor*
*Companion reading: [Tokio Tutorial](https://tokio.rs/tokio/tutorial) (Hello Tokio, Spawning, Async in Depth)*

- [ ] Add `tokio` (`features = ["full"]`) and `futures` to `Cargo.toml`
- [ ] Switch `reqwest` from `blocking` to async (`features = ["json", "stream"]`)
- [ ] Convert `fetch_catalog`, `download_csv`, and `download_api` into `async fn`s:
  - [ ] For `download_csv`, stream chunks asynchronously (`response.chunk().await?` or `bytes_stream()`) and write with `tokio::fs::File` + `tokio::io::BufWriter` (or `spawn_blocking` for gzip compression!)
- [ ] Update `main()` to `#[tokio::main] async fn main()`
- [ ] **Verify:** Single CSV and API downloads still work end-to-end, and `#[tokio::test]` tests pass

---

## Lesson 4.5 — Bounded Concurrent Downloads & Retry with Backoff
*Concepts: `futures::stream::buffer_unordered` / `tokio::sync::Semaphore`, `tokio::time::sleep`, retries, `tokio::signal::ctrl_c`*

- [ ] Add a `download-year` subcommand (e.g., `rx download-year sdud 2025 --concurrency 2`) that downloads all 4 quarters concurrently
- [ ] Enforce bounded concurrency (e.g., max 2–4 simultaneous requests) using `stream::iter(...).buffer_unordered(concurrency)` or `Arc<tokio::sync::Semaphore>` so you don't overwhelm `data.medicaid.gov`
- [ ] Implement a small retry helper with exponential backoff (e.g., 3 retries on HTTP 429 / 5xx / transient network errors, NOT on 400/404)
- [ ] Wire `tokio::select!` with `tokio::signal::ctrl_c()` (or drop guards) so interrupting a download cleanly removes any in-progress `.tmp` files
- [ ] **Verify:**
  - [ ] Unit test your retry helper against a fake client that fails twice and succeeds on attempt 3
  - [ ] Run `download-year` for a real SDUD year and verify all 4 `.jsonl.gz` files pass `gunzip -t`

---

## Next Up
- Continue to [Unit 5: Data Engineering Capstone — Parquet/Arrow & Python/DuckDB](rust_unit5_checklist.md)
