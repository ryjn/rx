# Unit 3 Progress Checklist: Traits, Generics, RAII & Testable Architecture

> **Goal:** Turn your working `rx` CLI into a well-architected, strongly typed, fully tested Rust library—introducing newtypes, custom RAII (`Drop`), traits, generics, and offline integration tests.
>
> **Prerequisite:** [Unit 2 Checklist](rust_unit2_checklist.md)

---

## Lesson 3.1 — The Newtype Pattern (`Ndc` & `StateCode`)
*Concepts: Newtype wrapper structs, `TryFrom<&str>`, `Display`, `AsRef<str>`, enforcing invariants at construction*
*Companion reading: The Rust Book Ch. 19.3 / 20.3 (Newtype Pattern)*

- [ ] Define a validated `Ndc` newtype (e.g., `pub struct Ndc([u8; 11])` or `pub struct Ndc(String)`) that guarantees every `Ndc` instance is exactly 11 ASCII digits
- [ ] Implement `TryFrom<&str>` (or `FromStr`), `Display`, `Debug`, `Clone`, `PartialEq`, `Eq`, and `Hash` for `Ndc`
- [ ] Add zero-allocation component accessors on `Ndc`:
  - [ ] `labeler(&self) -> &str` (first 5 digits)
  - [ ] `product(&self) -> &str` (next 4 digits)
  - [ ] `package(&self) -> &str` (last 2 digits)
- [ ] *(Bonus)* Add a `StateCode([u8; 2])` newtype validating 2 uppercase ASCII letters (including `"XX"` for national totals in SDUD!)
- [ ] Update your SDUD parser and aggregator to use `Ndc` instead of raw `String`
- [ ] **Verify:** Unit tests cover valid 11-digit NDCs (including leading zeros), too-short/too-long inputs, and non-digit characters

---

## Lesson 3.2 — Custom RAII Resource Guard (`impl Drop` for `AtomicFile`)
*Concepts: `Drop` trait, `Option::take()` (solving `E0509`), implementing standard traits (`std::io::Write`)*
*Companion reading: The Rust Book Ch. 15.3 (Running Code on Cleanup with `Drop`)*

- [ ] Create `src/atomic_file.rs` with an `AtomicFile` struct holding:
  - [ ] `file: Option<std::fs::File>`
  - [ ] `tmp_path: PathBuf`
  - [ ] `final_path: PathBuf`
  - [ ] `committed: bool`
- [ ] Implement `AtomicFile::create(final_path: PathBuf) -> Result<Self>` (creates parent dirs and opens a sibling `.tmp` file)
- [ ] Implement `std::io::Write` for `AtomicFile` (delegating to the inner `File`)
- [ ] Implement `commit(mut self) -> Result<PathBuf>` using `self.file.take()` to flush and close the file before calling `fs::rename`, then setting `self.committed = true`
- [ ] Implement `Drop for AtomicFile`: if `!self.committed`, remove `self.tmp_path` (ignoring `ErrorKind::NotFound`)
- [ ] Refactor `download_csv` and `download_api` from Unit 1 to use `AtomicFile`
- [ ] **Verify:** Unit tests using a temporary directory prove:
  - [ ] Dropping `AtomicFile` without `.commit()` deletes the `.tmp` file and never creates `final_path`
  - [ ] Calling `.commit()` moves `.tmp` → `final_path` and leaves no `.tmp` behind

---

## Lesson 3.3 — Traits, Associated Types & Generic Streaming Validation
*Concepts: Defining `trait`s, associated types (`type Row`), generic bounds (`<T: Trait>` / `where` clauses)*
*Companion reading: The Rust Book Ch. 10.1–10.2 (Generics & Traits)*

- [ ] Define a `RowError` struct (`line_number: usize`, `column: Option<&'static str>`, `message: String`) and a `ValidationReport` struct (`total_rows`, `valid_rows`, `error_count`, `sample_errors: Vec<RowError>`)
- [ ] Define a `RecordParser` trait with an associated `type Output` and a `parse_record` method (implemented for both SDUD and NADAC)
- [ ] Write a generic validation function `validate_csv<R: std::io::Read, P: RecordParser>(reader: R, max_errors: usize) -> Result<ValidationReport>` that keeps going past bad rows instead of crashing on the first error
- [ ] Add an `rx validate <path>` CLI subcommand using your generic validator
- [ ] **Verify:** Feed a synthetic test CSV with 2 intentionally malformed rows and confirm `ValidationReport` captures the exact line numbers and reasons without aborting

---

## Lesson 3.4 — Dependency Injection with Traits (Offline Mockable HTTP Client)
*Concepts: Trait abstraction for I/O boundaries, static dispatch (`<C: Trait>`) vs dynamic dispatch (`&dyn Trait`)*
*Companion reading: The Rust Book Ch. 17/18 (Trait Objects)*

- [ ] Define a `MedicaidClient` trait abstracting all network calls:
  - [ ] `fetch_catalog(&self) -> Result<Catalog>`
  - [ ] `download_to(&self, url: &str, writer: &mut dyn std::io::Write) -> Result<u64>`
  - [ ] `post_query(&self, url: &str, query: &ApiQuery) -> Result<ApiResponse>`
- [ ] Implement `HttpMedicaidClient` wrapping `reqwest::blocking::Client`
- [ ] Refactor `download_csv` and `download_api` to accept `&impl MedicaidClient` (or `&dyn MedicaidClient`) instead of `&reqwest::blocking::Client`
- [ ] **Verify:** Your existing CLI downloads still work identically against live `data.medicaid.gov`

---

## Lesson 3.5 — Integration Tests (`tests/`) Using a Fake Client
*Concepts: `tests/` integration test directory, `dev-dependencies` (`tempfile`), testing full workflows offline*
*Companion reading: The Rust Book Ch. 11.3 (Test Organization)*

- [ ] Add `tempfile` under `[dev-dependencies]` in `Cargo.toml`
- [ ] Create `tests/ingestion_tests.rs` with an in-memory `FakeMedicaidClient`
- [ ] Write offline integration tests verifying:
  - [ ] `download_csv` writes the expected CSV into `TempDir` with no leftover `.tmp`
  - [ ] `download_csv` cleans up `.tmp` when the simulated HTTP download fails mid-stream
  - [ ] `download_api` paginates across multiple pages (`offset` advances properly) and produces a valid `.jsonl.gz`
  - [ ] `download_api` skips creating the output file when `count == 0` / `results` is empty
- [ ] **Verify:** `cargo test` runs all unit + integration tests in milliseconds with **no network access required**

---

## Lesson 3.6 — Documentation, Doc Tests & Pedantic Clippy
*Concepts: `///` doc comments, runnable doc tests (`cargo test --doc`), `clippy::pedantic`*
*Companion reading: The Rust Book Ch. 14.2 (Documentation Comments)*

- [ ] Add `///` doc comments to your public modules, structs, enums, and functions in `src/lib.rs`
- [ ] Add at least 2 runnable doc-test examples (e.g., parsing an `Ndc` and extracting `.labeler()`)
- [ ] Run `cargo clippy --all-targets -- -W clippy::pedantic` and review/fix the warnings (note which suggestions genuinely improved your code)
- [ ] Run `cargo doc --no-deps` and inspect your generated API docs
- [ ] **Verify:** `cargo test` (including doc tests) and `cargo clippy --all-targets` pass cleanly

---

## Next Up
- Continue to [Unit 4: Concurrency — Async I/O (`tokio`) & CPU Parallelism (`rayon`)](rust_unit4_checklist.md)
