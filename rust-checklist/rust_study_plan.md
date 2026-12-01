# Rust Study Plan Using `rx`

## 1. Codebase Review & Why `rx` Fits Rust Well

Right now, `rx` is a clean, early-stage Python data engineering project (`Python 3.12`, `uv`) designed to ingest and analyze Medicaid drug datasets (**SDUD** — State Drug Utilization Data, and **NADAC** — National Average Drug Acquisition Cost) from `data.medicaid.gov`.

### What Exists Today
- [pyproject.toml](pyproject.toml): Declares `httpx`, `pyarrow`, and `duckdb`—signaling a raw-ingestion → columnar-storage → analytical-SQL pipeline.
- [src/rx/config.py](src/rx/config.py): Centralizes API endpoints, source titles (`sdud`, `nadac`), and `data/raw` paths.
- [src/rx/pipelines/ingestion/import_raw.py](src/rx/pipelines/ingestion/import_raw.py): ~240 lines implementing:
  - Medicaid catalog lookup (`data.json`)
  - Streaming CSV download with atomic temp-file replacement
  - Paginated POST API queries writing gzipped JSONL (`.jsonl.gz`)
  - CLI argument parsing & cross-field validation
- **Real, Non-Trivial Data Already on Disk**:
  - `data/raw/sdud/download_on=2026-11-25/sdud_2024.csv` (486 MB, ~5.31M rows)
  - `data/raw/sdud/download_on=2026-11-25/sdud_2025.csv` (486 MB, ~5.31M rows)
  - **Total: 10.6 million rows (~971 MB)** with messy real-world quirks: CRLF line endings, leading-zero string IDs (`00002143380`, `09`), trailing spaces (`TRULICITY `), zero-padded decimals (`000000106607.76`), and suppressed rows (`Suppression Used=true` with empty numeric fields `,,,,,`).

### Existing Python Pain Points That Teach Core Rust Ideas
Inspecting [import_raw.py](src/rx/pipelines/ingestion/import_raw.py) highlights exact problems Rust's type system and ownership model solve cleanly:

| Pattern in `import_raw.py` | Rust Concept It Teaches |
| :--- | :--- |
| Duplicate runtime checks for `quarter` & `as_of_date` ([L128-L139](src/rx/pipelines/ingestion/import_raw.py#L128-L139) and [L211-L219](src/rx/pipelines/ingestion/import_raw.py#L211-L219)) | **Algebraic Data Types (`enum`)**: making invalid states unrepresentable at compile time |
| Latent bug on [L67](src/rx/pipelines/ingestion/import_raw.py#L67) (`import_type.upper` missing `()`) & unvalidated `source` lookup on [L30](src/rx/pipelines/ingestion/import_raw.py#L30) | **Exhaustive `match` & static typing**: entire error branches disappear |
| Manual `try / finally` temp-file cleanup ([L93-L102](src/rx/pipelines/ingestion/import_raw.py#L93-L102), [L156-L186](src/rx/pipelines/ingestion/import_raw.py#L156-L186)) | **RAII & the `Drop` trait**: deterministic cleanup guaranteed by ownership |
| Ad-hoc nested JSON indexing (`data["results"]`, `d["distribution"]`) | **`serde` typed deserialization**: schema-checked JSON parsing |
| 10.6M CSV rows with suppressed/empty fields | **Borrowing, zero-copy parsing, `Option<T>`, iterators & `rayon`**: tangible speedups you can benchmark |

> [!TIP]
> You already have `rustc 1.100.1` and `cargo 1.100.1` installed locally, so you can start building immediately.

---

## 2. Recommended Project Layout

Start with a **standalone Cargo crate** inside the repo (e.g., `rust/` or `crates/rx-rs/`) alongside your Python code so you can learn Rust fundamentals without FFI friction, while reading/writing the exact same `data/` directory. Later (Phase 6), you can optionally expose your Rust library to Python via `pyo3` + `maturin`.

```mermaid
flowchart LR
    P1["Phase 1\nTypes, Enums & CLI"] --> P2["Phase 2\nErrors, HTTP & RAII"]
    P2 --> P3["Phase 3\nIterators & 10M-Row CSV"]
    P3 --> P4["Phase 4\nTraits, Generics & Testing"]
    P4 --> P5["Phase 5\nAsync I/O & Rayon"]
    P5 --> P6["Phase 6\nParquet/Arrow or PyO3"]
```

---

## 3. Six-Phase Study Plan

### Phase 1: Domain Modeling, Enums & CLI
**Goal:** Port [config.py](src/rx/config.py) and `get_args()` ([import_raw.py](src/rx/pipelines/ingestion/import_raw.py#L191-L221)) into an idiomatic Rust CLI where invalid argument combinations cannot even be constructed.

- **Rust concepts to study:**
  - `cargo new`, modules (`mod`, `pub`), project structure (`lib.rs` + `main.rs`)
  - `struct`, `enum` with payloads, `match` exhaustiveness
  - `String` vs `&str`, `PathBuf` vs `&Path`
  - Standard traits: `Debug`, `Display`, `FromStr`, `PartialEq`
  - Unit tests (`#[cfg(test)]`, `#[test]`)
- **Hands-on exercises in `rx`:**
  1. Model `Source` (`Sdud`, `Nadac`), `Quarter` (`Q1..Q4`), and `ImportRequest` as enums so `Sdud` API imports *require* a `Quarter` and `Nadac` API imports *require* an `as_of_date` (eliminating all the `if ... is None` checks from Python).
  2. Build the CLI using `clap` (with `#[derive(Parser, Subcommand, ValueEnum)]`).
  3. Write path-builder functions returning `PathBuf` for `data/raw/{source}/download_on={YYYY-MM-DD}/...` (using `chrono` or `jiff`) and write unit tests covering every variant.
- **Companion reading:** *The Rust Programming Language* (The Book) Ch. 1–7.

---

### Phase 2: Error Handling, Serde & RAII (`Drop`)
**Goal:** Port the full ingestion pipeline (`get_download_url`, `download_csv`, `download_api`) from [import_raw.py](src/rx/pipelines/ingestion/import_raw.py#L14-L188).

- **Rust concepts to study:**
  - Ownership, moves, and references (`&T`, `&mut T`)
  - `Result<T, E>`, the `?` operator, and error design (`thiserror` for your library crate, `anyhow` in `main.rs`)
  - `serde` & `serde_json` (deserializing partial JSON schemas into structs)
  - Buffered I/O (`std::io::{Read, Write, BufWriter, copy}`)
  - The `Drop` trait and RAII resource guards
- **Hands-on exercises in `rx`:**
  1. Define a custom `RxError` enum (`Http`, `Io`, `DatasetNotFound`, `MissingCsvDistribution`, `Json`, etc.) using `thiserror`.
  2. Model the Medicaid `data.json` response (`Catalog { dataset: Vec<Dataset> }`, `Dataset`, `Distribution`) using `#[derive(Deserialize)]` and `#[serde(rename = "downloadURL")]`.
  3. **RAII exercise:** Write your own small `AtomicFile` struct holding a temp `PathBuf` and target `PathBuf`. Implement `Drop` so the temp file is automatically removed if an error occurs before `.commit()` is called (replacing Python's `try/finally`). Compare it with the `tempfile` crate afterward.
  4. Implement `download_csv` using blocking `reqwest` + `std::io::copy` streaming straight to disk, and `download_api` writing paginated JSONL through `flate2::write::GzEncoder` wrapped in `BufWriter`.
- **Companion reading:** The Book Ch. 9, 15.3 (`Drop`).

---

### Phase 3: Iterators, Borrowing & High-Speed CSV Processing
**Goal:** Build a brand-new `rx inspect` / `rx profile` command that crunches your local 10.6M-row SDUD CSVs (`sdud_2024.csv` and `sdud_2025.csv`) in constant memory.

- **Rust concepts to study:**
  - Iterators (`map`, `filter`, `fold`, `try_fold`) and closures
  - Lifetimes (`'a`), borrowing from buffers, and `Cow<'a, str>`
  - Stack vs heap allocation; avoiding unnecessary `String` allocations in hot loops
  - Modeling money/quantities safely (`i64` cents or `rust_decimal` vs `f64`)
  - `HashMap` entry API (`entry(key).and_modify(...).or_insert(...)`)
- **Hands-on exercises in `rx`:**
  1. Parse SDUD rows with the `csv` crate. Preserve leading zeros on `ndc` (`00002143380`), trim `product_name` (`"TRULICITY "`), and represent suppressed vs reported rows with an enum:
     ```rust
     enum UtilizationMetrics {
         Suppressed,
         Reported {
             units: f64,
             prescriptions: u64,
             total_reimbursed_cents: i64,
             medicaid_reimbursed_cents: i64,
             non_medicaid_reimbursed_cents: i64,
         },
     }
     ```
  2. Compute summary analytics across all 5.3M rows of `sdud_2024.csv`: total Medicaid spend by state, suppression percentage per state, and top 20 NDCs by total reimbursement.
  3. **Optimization lab:**
     - *Pass 1:* Deserialize each row into an owned `SdudRow` struct (`csv::Reader::deserialize`). Measure wall time and peak RSS in `--release` mode.
     - *Pass 2:* Reuse a single `csv::ByteRecord` buffer across iterations (`read_byte_record`), parse slices directly without allocating `String`s per row, and re-benchmark. Notice the dramatic speedup and near-zero allocation profile!
- **Companion reading:** The Book Ch. 10 (Lifetimes), Ch. 13 (Iterators & Closures).

---

### Phase 4: Traits, Generics & Testable Architecture
**Goal:** Generalize your code cleanly across both `sdud` and `nadac` and make every component unit- and integration-testable without hitting the live Medicaid API.

- **Rust concepts to study:**
  - Traits, default methods, associated types
  - Static dispatch (`impl Trait` / `<T: Trait>`) vs dynamic dispatch (`Box<dyn Trait>`)
  - Newtype pattern (e.g., `struct Ndc(String)` or `[u8; 11]` enforcing 11-digit validity at construction)
  - Integration tests (`tests/`) and dependency injection without heavy mocking frameworks
- **Hands-on exercises in `rx`:**
  1. Create a `Ndc` newtype with validation (11 ASCII digits) + helpers to extract `labeler()`, `product()`, and `package()` slices (`&str`) with zero allocation.
  2. Extract a `MedicaidClient` trait with methods like `fetch_catalog(&self)` and `post_query(&self, ...)`. Implement `HttpMedicaidClient` for production and `FakeMedicaidClient` in tests to verify pagination, empty-result handling, and error paths offline.
  3. Build a streaming validator that collects structured `RowError { line, column, reason }` diagnostics (capped at N samples) instead of aborting on the first malformed row.
- **Companion reading:** The Book Ch. 10 (Generics & Traits), Ch. 11 (Testing), Ch. 17/18 (Trait Objects).

---

### Phase 5: Concurrency — Async I/O (`tokio`) & Data Parallelism (`rayon`)
**Goal:** Learn the crucial distinction in Rust between **async concurrency for I/O** and **thread-pool parallelism for CPU work**, using real workloads from `rx`.

- **Rust concepts to study:**
  - `Send` and `Sync` marker traits
  - `async` / `await`, `Future`, `tokio` runtime, bounded concurrency (`Semaphore` or `futures::stream::buffer_unordered`)
  - Data parallelism with `rayon` (`par_iter`, `fold` + `reduce`)
  - Channels (`std::sync::mpsc` / `tokio::sync::mpsc`)
- **Hands-on exercises in `rx`:**
  1. **Async I/O (`tokio` + async `reqwest`):** Add a command to download all 4 SDUD quarters for a year concurrently (bounded to e.g. 2–4 in-flight requests with exponential backoff on HTTP 429/5xx).
  2. **CPU Parallelism (`rayon`):** Process `sdud_2024.csv` and `sdud_2025.csv` in parallel—and then take it a step further by splitting a single 486 MB CSV on newline byte boundaries across CPU cores, aggregating per-thread `HashMap`s, and merging them. Benchmark 1 thread vs all cores!
- **Companion reading:** The Book Ch. 16 (Fearless Concurrency) + [Tokio Tutorial](https://tokio.rs/tokio/tutorial).

---

### Phase 6: Data Engineering Capstone (Pick One or Both)
**Goal:** Connect your Rust work directly back to `rx`'s end-to-end data pipeline (`pyarrow` / `duckdb`).

- **Option A — Pure Rust ETL to Parquet (`arrow` + `parquet` crates):**
  - Stream raw SDUD CSVs (and NADAC `.jsonl.gz`), clean/validate/normalize them in Rust, and write strongly-typed, Zstd-compressed Parquet files (`data/staged/sdud/year=2024/...`).
  - Query your Rust-produced Parquet files from DuckDB (via Python `duckdb` or the Rust `duckdb` crate) to join SDUD utilization with NADAC unit acquisition costs.
- **Option B — Rust Extension Module for Python (`pyo3` + `maturin`):**
  - Expose your Phase 3/5 Rust SDUD parser & aggregator as a native Python module inside this `uv` project.
  - Benchmark your Rust function called from Python against pure Python `csv` and `pyarrow.csv`.

---

## 4. Daily Practice Habits & Tooling

- **Run `cargo clippy -- -W clippy::pedantic`** after every feature. Clippy acts as an interactive Rust mentor—it will teach you idiomatic slice patterns, iterator combinators, and unnecessary clones.
- **Don't fear `.clone()` in Phases 1–2, then refactor it out in Phase 3.** Getting compiling code first builds intuition; removing clones later teaches borrowing deeply.
- **Benchmark everything on real data.** With 10.6M rows sitting in `data/raw/sdud/`, compare your Rust debug (`cargo run`) vs release (`cargo run --release`) builds—you'll often see a **10–30×** difference—and measure with `hyperfine` or `std::time::Instant`.
- **Keep a small `NOTES.md` or commit messages** explaining each compiler error that surprised you and how you solved it.

---

## 5. Quick-Reference Checklist

- [ ] **Phase 1:** Initialize Cargo crate; model `Source`, `Quarter`, `ImportRequest`; build `clap` CLI + unit tests
- [ ] **Phase 2:** Typed `data.json` catalog lookup (`serde` + `reqwest`); custom RAII `AtomicFile` (`Drop`); streaming CSV & gzipped JSONL API ingestion
- [ ] **Phase 3:** `rx inspect` streaming 10.6M SDUD rows; naive vs zero-copy `ByteRecord` benchmark
- [ ] **Phase 4:** Validated `Ndc` newtype; `MedicaidClient` trait + offline mock tests; multi-source normalization
- [ ] **Phase 5:** Concurrent quarter downloads (`tokio` + rate limit); parallel multi-file / chunked CSV aggregation (`rayon`)
- [ ] **Phase 6:** Staged Parquet writer (`arrow`/`parquet`) and/or `pyo3` Python extension benchmarked against `pyarrow`/`duckdb`
