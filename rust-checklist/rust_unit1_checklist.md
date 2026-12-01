# Unit 1 Progress Checklist: Medicaid CSV & API Downloader (Beginner Rust)

> **Goal:** Build a Rust CLI with feature parity to [src/rx/config.py](src/rx/config.py) and [src/rx/pipelines/ingestion/import_raw.py](src/rx/pipelines/ingestion/import_raw.py) while learning Rust from scratch.
>
> **Guiding rule for Unit 1:** Keep everything in a single `src/main.rs` until Lesson 1.9, use owned `String`s freely while learning, and run `cargo test` + `cargo clippy` after every lesson.

---

## Lesson 1.1 — Hello Cargo, Variables & Functions
*Concepts: `cargo new`, `cargo run`, `let` / `let mut`, `const`, `u16`, `&str`, `String`, `println!`, `format!`*
*Companion reading: The Rust Book Ch. 1, Ch. 3.1–3.3*

- [ ] Create a new Rust crate inside this repo (e.g., `cargo new rx-rs`)
- [ ] Add `target/` (or `rx-rs/target/`) to `.gitignore`
- [ ] Define URL constants matching [config.py](src/rx/config.py): `BASE_URL`, `CATALOG_URL`, `API_URL`, and `PAGE_SIZE`
- [ ] Write a function `build_title(source: &str, year: u16) -> String` that returns `"State Drug Utilization Data 2025"` or `"NADAC (National Average Drug Acquisition Cost) 2025"`
- [ ] Call `build_title` from `main()` and print the result with `println!`
- [ ] **Verify:** `cargo run` prints the expected title; `cargo clippy` reports no warnings

---

## Lesson 1.2 — Ownership & Borrowing Basics
*Concepts: Moves, shared references (`&T`), `String` vs `&str`, reading borrow-checker compiler errors*
*Companion reading: The Rust Book Ch. 4.1–4.2*

- [ ] Write a helper `build_api_url(identifier: &str) -> String` returning `"{BASE_URL}{API_URL}/{identifier}/0"`
- [ ] Write a helper `build_csv_filename(source: &str, year: u16) -> String` returning `"{source}_{year}.csv"`
- [ ] **Lab exercise:** Intentionally pass a `String` by value to a function, try to `println!` it afterward to see a move error (`E0382`), then fix it by borrowing (`&str`)
- [ ] **Verify:** `cargo run` prints sample URLs and filenames cleanly

---

## Lesson 1.3 — Enums, `match` & `Option`
*Concepts: `enum`, exhaustive `match`, `Option<T>` (`Some`/`None`), `impl` methods*
*Companion reading: The Rust Book Ch. 6*

- [ ] Define `enum Source { Sdud, Nadac }`
- [ ] Implement methods on `Source`:
  - [ ] `slug(&self) -> &'static str` (`"sdud"` / `"nadac"`)
  - [ ] `title_prefix(&self) -> &'static str`
  - [ ] `dataset_title(&self, year: u16) -> String`
- [ ] Define `enum Quarter { Q1, Q2, Q3, Q4 }` with a method returning `"1"`..`"4"`
- [ ] Write a helper `parse_source(s: &str) -> Option<Source>` (case-insensitive) and handle both `Some` and `None` with `match`
- [ ] **Verify:** `cargo run` exercises both `Source::Sdud` and `Source::Nadac` and handles an invalid source string without panicking

---

## Lesson 1.4 — Structs, `Result`, `?` & File Paths
*Concepts: `struct`, `Result<T, E>`, the `?` operator, `PathBuf` / `&Path`, `std::fs`*
*Companion reading: The Rust Book Ch. 5, Ch. 9*

- [ ] Define `enum ImportTarget` with variants that make invalid combinations impossible:
  - [ ] `Csv { source: Source, year: u16 }`
  - [ ] `SdudApi { year: u16, quarter: Quarter }`
  - [ ] `NadacApi { year: u16, as_of_date: String }`
- [ ] Write `raw_output_path(raw_dir: &Path, target: &ImportTarget, today: &str) -> PathBuf` matching the `download_on={YYYY-MM-DD}` layout in [import_raw.py](src/rx/pipelines/ingestion/import_raw.py)
- [ ] Write a small function returning `Result<(), Box<dyn std::error::Error>>` that:
  - [ ] Creates parent directories with `fs::create_dir_all`
  - [ ] Writes dummy content to a `.tmp` sibling file
  - [ ] Atomically renames `.tmp` → final path with `fs::rename`
- [ ] **Verify:** Running your function creates the expected nested file and leaves no `.tmp` file behind

---

## Lesson 1.5 — Collections, Iterators & Your First Unit Tests
*Concepts: `Vec<T>`, `.iter().find(...)`, closures, `#[cfg(test)]`, `#[test]`, `assert_eq!`*
*Companion reading: The Rust Book Ch. 8.1, Ch. 11.1*

- [ ] Define simple in-memory structs `Catalog`, `Dataset`, and `Distribution`
- [ ] Write pure lookup functions (no networking yet):
  - [ ] `resolve_csv_url(catalog: &Catalog, source: Source, year: u16) -> Result<String, String>`
  - [ ] `resolve_api_url(catalog: &Catalog, source: Source, year: u16) -> Result<String, String>`
- [ ] Add a `#[cfg(test)] mod tests` block in `src/main.rs` with unit tests for:
  - [ ] `dataset_title` and `raw_output_path` for all `ImportTarget` variants
  - [ ] `resolve_csv_url`: found, missing dataset, and missing CSV distribution
  - [ ] `resolve_api_url`: found and missing dataset
- [ ] **Verify:** `cargo test` passes all unit tests

---

## Lesson 1.6 — External Crates: `serde` & Blocking `reqwest`
*Concepts: `Cargo.toml` dependencies & features, `#[derive(Deserialize)]`, `#[serde(rename = "...")]`, HTTP `GET`*
*Companion reading: The Rust Book Ch. 14 (Cargo crates)*

- [ ] Add `serde` (`features = ["derive"]`), `serde_json`, and `reqwest` (`features = ["blocking", "json"]`) to `Cargo.toml`
- [ ] Derive `Deserialize` on `Catalog`, `Dataset`, and `Distribution` (using `Option<String>` for optional fields and `#[serde(rename = "downloadURL")]`)
- [ ] Add a unit test that deserializes a small inline JSON snippet of `data.json` with `serde_json::from_str`
- [ ] Write `fetch_catalog(client: &reqwest::blocking::Client) -> Result<Catalog, Box<dyn std::error::Error>>` fetching `https://data.medicaid.gov/data.json`
- [ ] **Verify:** `cargo run` fetches the live catalog and prints the resolved CSV and API URLs for `sdud 2025`

---

## Lesson 1.7 — Streaming CSV Download
*Concepts: `std::io::Read`, `std::io::Write`, `BufWriter`, `std::io::copy`, cleanup on error*

- [ ] Add `chrono` (or `jiff`) to get today's UTC date formatted as `YYYY-MM-DD`
- [ ] Implement `download_csv(client, raw_dir, source, year) -> Result<PathBuf, Box<dyn std::error::Error>>`:
  - [ ] Resolve the CSV download URL from the catalog
  - [ ] Create parent directories and open a `.tmp` file wrapped in `BufWriter`
  - [ ] Stream the HTTP response body to disk with `std::io::copy` (constant memory!)
  - [ ] Flush the writer and rename `.tmp` → final `.csv` path
  - [ ] Delete the `.tmp` file if the download or write fails
- [ ] **Verify:** Download a real CSV (e.g., NADAC or SDUD), check that it lands in `data/raw/.../download_on=YYYY-MM-DD/`, and confirm no `.tmp` file remains

---

## Lesson 1.8 — Paginated API Download & Gzipped JSONL
*Concepts: `#[derive(Serialize)]`, `loop` / `break`, `serde_json::Value`, `flate2::write::GzEncoder`*

- [ ] Add `flate2` to `Cargo.toml`
- [ ] Define serializable request structs (`QueryCondition`, `ApiQuery`) and deserializable `ApiResponse { results: Vec<serde_json::Value>, count: usize }`
- [ ] Implement `download_api` mirroring [import_raw.py](src/rx/pipelines/ingestion/import_raw.py#L107-L188):
  - [ ] Build the condition (`quarter = "..."` for SDUD, `as_of_date >= "..."` for NADAC)
  - [ ] Open `.tmp` wrapped in `GzEncoder` + `BufWriter`
  - [ ] Loop POSTing `ApiQuery` with `limit = 8_000`, incrementing `offset` by `results.len()`
  - [ ] Write each row with `serde_json::to_writer` + `b"\n"`
  - [ ] Stop when `results.is_empty()` or `offset >= response.count`
  - [ ] Finalize the gzip stream cleanly (`.flush()` / `.finish()`)
  - [ ] If `total_rows == 0`, skip renaming and remove `.tmp`; otherwise rename `.tmp` → `.jsonl.gz`
- [ ] **Verify:** Download a real SDUD quarter or NADAC date slice, then check:
  - [ ] `gunzip -t <output.jsonl.gz>` exits `0`
  - [ ] `gunzip -c <output.jsonl.gz> | head -n 3` outputs valid JSON objects

---

## Lesson 1.9 — Refactor & Polish: Modules, `clap` CLI & `thiserror`
*Concepts: `lib.rs` + modules (`mod`, `pub`), `clap` derive CLI, custom error enums with `thiserror`*
*Companion reading: The Rust Book Ch. 7*

- [ ] Split `src/main.rs` into `src/lib.rs` + focused modules (`config.rs`, `error.rs`, `catalog.rs`, `download.rs`, `cli.rs`)
- [ ] Add `thiserror` and replace `Box<dyn std::error::Error>` / `String` errors with a typed `RxError` enum
- [ ] Add `clap` (`features = ["derive"]`) and implement the full CLI matching [get_args()](src/rx/pipelines/ingestion/import_raw.py#L191-L221)
- [ ] Validate CLI arguments into `ImportTarget` (with unit tests for valid and invalid CLI flag combinations)
- [ ] **Verify:**
  - [ ] `cargo run -- --help` prints clean usage instructions
  - [ ] `cargo run -- sdud api 2025` fails with a helpful message requiring `--quarter`
  - [ ] `cargo test` passes all unit tests
  - [ ] `cargo clippy` passes with zero warnings

---

## Looking Ahead: Rest of the Year
*(Check off as you move beyond Unit 1)*

- [ ] **[Unit 2: Reading, Cleaning & Profiling 10.6M SDUD Rows](rust_unit2_checklist.md)** — deep borrowing, lifetimes, zero-copy `ByteRecord`, iterators
- [ ] **[Unit 3: Traits, Generics, RAII & Testable Architecture](rust_unit3_checklist.md)** — newtypes, custom `Drop` guard, mocking HTTP clients, integration tests
- [ ] **[Unit 4: Concurrency — Async I/O (`tokio`) & CPU Parallelism (`rayon`)](rust_unit4_checklist.md)** — parallel CSV chunking & concurrent downloads
- [ ] **[Unit 5: Capstone — Parquet/Arrow & Python/DuckDB Integration](rust_unit5_checklist.md)** — columnar Parquet staging and `pyo3` / profiling tracks
