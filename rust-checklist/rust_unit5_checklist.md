# Unit 5 Progress Checklist: Capstone — Parquet/Arrow & Python/DuckDB Integration

> **Goal:** Connect your Rust engine back to `rx`'s end-to-end analytics stack ([pyproject.toml](pyproject.toml)'s `pyarrow` & `duckdb`) by converting raw 971 MB Medicaid CSVs into typed, Zstd-compressed Parquet files—and optionally exposing your Rust code directly to Python via `pyo3`.
>
> **Prerequisite:** [Unit 4 Checklist](rust_unit4_checklist.md)

---

## Lesson 5.1 — Columnar Thinking & Building Apache Arrow `RecordBatch`es
*Concepts: Row-oriented vs columnar memory, Apache Arrow `Schema`, `Field`, `DataType`, typed array builders, null bitmaps*

- [ ] Add `arrow` and `parquet` crates to `Cargo.toml`
- [ ] Design the typed Arrow `Schema` for staged SDUD:
  - [ ] `utilization_type: Utf8`, `state: Utf8`, `ndc: Utf8`, `labeler_code: Utf8`, `product_code: Utf8`, `package_size: Utf8`
  - [ ] `year: Int16`, `quarter: Int8`, `suppression_used: Boolean`, `product_name: Utf8`
  - [ ] Nullable metric columns (`units_reimbursed: Float64`, `prescriptions: Int64`, `total_reimbursed_cents: Int64`, `medicaid_reimbursed_cents: Int64`, `non_medicaid_reimbursed_cents: Int64`)
- [ ] Build a `SdudBatchBuilder` wrapping Arrow builders (`StringBuilder`, `Int64Builder`, `BooleanBuilder`, etc.) with `.append(&SdudView)` and `.finish() -> Result<RecordBatch>`
- [ ] **Verify:** Unit test building a `RecordBatch` from 3 sample rows (including 1 suppressed row) and assert column lengths, types, and null counts

---

## Lesson 5.2 — Streaming CSV → Compressed Parquet (`rx stage`)
*Concepts: `parquet::arrow::ArrowWriter`, `WriterProperties` (Zstd compression, row-group sizing), bounded-memory batch flushing*

- [ ] Add an `rx stage sdud <input_csv> --out <output_dir>` subcommand
- [ ] Stream the raw CSV in fixed-size batches (e.g., 65,536 rows per `RecordBatch`), flushing each batch to `ArrowWriter` with `Compression::ZSTD`
- [ ] Write via your `AtomicFile` guard so partial/corrupt Parquet files are never left behind on error
- [ ] Run `rx stage` on both [sdud_2024.csv](data/raw/sdud/download_on=2026-11-25/sdud_2024.csv) and [sdud_2025.csv](data/raw/sdud/download_on=2026-11-25/sdud_2025.csv) into `data/staged/sdud/`
- [ ] **Benchmark & compare:**
  - [ ] Record total conversion time and peak RAM
  - [ ] Compare disk size: raw CSV (~971 MB) vs Zstd Parquet!
- [ ] **Verify:** Open the resulting Parquet files in Python (`pyarrow.parquet` or `duckdb`) and confirm row count = 10,616,954 and totals match `rx inspect`

---

## Lesson 5.3 — Staging NADAC & Analytical Join in DuckDB
*Concepts: Multi-dataset ETL, Parquet interoperability, validating pipeline output with analytical SQL*

- [ ] Download a matching NADAC dataset (using your Rust CLI from Unit 1/4!)
- [ ] Implement `rx stage nadac <input> --out data/staged/nadac/` to write typed NADAC Parquet (preserving 11-digit `ndc`, `nadac_per_unit`, `effective_date`, `as_of_date`, `pricing_unit`)
- [ ] Write a DuckDB query (in Python via `src/rx/` or using the Rust `duckdb` crate) joining `data/staged/sdud/*.parquet` with `data/staged/nadac/*.parquet` on `ndc`
- [ ] Produce at least 2 real analytical answers (e.g., Top 20 drugs by Medicaid spend with estimated acquisition cost vs reimbursed amount, or spend trends 2024 → 2025)
- [ ] **Verify:** End-to-end query runs in under a second directly over your Rust-generated Parquet files

---

## Lesson 5.4 — Specialization Track (Pick Track A, Track B, or Both!)

### Track A: Expose Rust to Python via `pyo3` + `maturin`
*Concepts: Rust ↔ Python FFI (`#[pyfunction]`, `#[pymodule]`), releasing the GIL (`py.allow_threads`), `maturin` builds*

- [ ] Create a small `rx-py` crate using `pyo3` (configured as a `cdylib`) and build it into your `uv` virtualenv with `maturin develop --release`
- [ ] Expose at least one Rust function to Python (e.g., `rx_native.summarize_sdud(csv_path)` or `rx_native.stage_sdud_to_parquet(csv_path, out_path)`)
- [ ] Release the Python GIL with `py.allow_threads(|| ...)` so multi-threaded Rust (`rayon`) runs at full speed
- [ ] Benchmark your Rust-backed Python function against pure Python `csv` and `pyarrow.csv` on `sdud_2024.csv`
- [ ] **Verify:** A Python script in `src/rx/` imports your Rust module cleanly and matches expected outputs

### Track B: Production Profiling, Observability & UX Polish
*Concepts: `criterion` benchmarks, `cargo flamegraph`, `tracing` structured logging, `indicatif` progress bars*

- [ ] Add `tracing` + `tracing-subscriber` (`RUST_LOG=info`) replacing ad-hoc `println!` diagnostics
- [ ] Add `indicatif` progress bars for CSV downloads and `rx stage` batch conversion
- [ ] Write a `criterion` micro-benchmark for your `SdudView::parse` and `parse_dollars_to_cents` hot path
- [ ] Profile `rx stage` or `rx inspect` on `sdud_2024.csv` with a profiler (`cargo flamegraph` or `perf`), identify one real hotspot, optimize it, and measure the before/after delta
- [ ] **Verify:** Benchmark numbers are reproducible and documented

---

## Lesson 5.5 — Capstone Demo & Year-End Retrospective
*Concepts: End-to-end verification, documentation, engineering reflection*

- [ ] Run the full `rx` pipeline from scratch (`download` → `validate` → `stage` → `inspect` / DuckDB query)
- [ ] Confirm `cargo fmt --check`, `cargo clippy --all-targets`, and `cargo test` all pass with zero warnings
- [ ] Populate [README.md](README.md) with:
  - [ ] Architecture overview (raw → staged Parquet → DuckDB)
  - [ ] CLI usage examples
  - [ ] Performance numbers you measured across Units 2, 4, and 5 (debug vs release, owned vs zero-copy, 1 thread vs `rayon`, CSV vs Parquet size)
- [ ] Write a short reflection note on the 3 hardest Rust concepts you overcame this year and what finally made them click!
