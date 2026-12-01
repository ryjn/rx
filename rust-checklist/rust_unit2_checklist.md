# Unit 2 Progress Checklist: Reading, Cleaning & Profiling 10.6M SDUD Rows

> **Goal:** Build an `rx inspect` command that streams, cleans, and aggregates your real local Medicaid datasets ([sdud_2024.csv](data/raw/sdud/download_on=2026-11-25/sdud_2024.csv) and [sdud_2025.csv](data/raw/sdud/download_on=2026-11-25/sdud_2025.csv) — **10.6M rows / ~971 MB**) in constant memory, then optimize it using borrowing and lifetimes.
>
> **Prerequisite:** [Unit 1 Checklist](rust_unit1_checklist.md)

---

## Lesson 2.1 — Streaming CSVs & Handling Messy Real-World Fields
*Concepts: `csv` crate, streaming iterators, `FromStr`, `Option<T>`, preserving string codes*
*Companion reading: The Rust Book Ch. 8.2 (Strings), Ch. 13.2 (Iterators)*

- [ ] Add the `csv` crate to `Cargo.toml`
- [ ] Add an `inspect <path>` subcommand to your CLI (`clap`)
- [ ] Inspect the exact header and edge cases in `sdud_2024.csv`:
  - [ ] CRLF line endings (`\r\n`)
  - [ ] Leading zeros that must remain strings (`NDC: 00002143380`, `Labeler Code: 00002`, `Package Size: 09`)
  - [ ] Trailing whitespace (`TRULICITY `)
  - [ ] Zero-padded numeric fields (`00000000226.000`, `000000106607.76`)
  - [ ] Suppressed rows (`Suppression Used = true` with empty numeric columns `,,,,,`)
- [ ] Define an owned `SdudRow` struct and stream `sdud_2024.csv` row-by-row using `csv::Reader` (never reading the full file into memory)
- [ ] Print total row count, suppressed row count, and the first 5 parsed rows
- [ ] **Verify:** Running `cargo run --release -- inspect data/raw/sdud/download_on=2026-11-25/sdud_2024.csv` completes in constant RAM and reports ~5,308,407 data rows

---

## Lesson 2.2 — Modeling Suppressed Rows & Safe Money Arithmetic
*Concepts: Enums with struct payloads, integer cents (`i64`) vs floating-point pitfalls, custom parsers*
*Companion reading: The Rust Book Ch. 6*

- [ ] Replace loose `Option<f64>` metric fields with a tagged enum:
  ```rust
  pub enum UtilizationMetrics {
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
- [ ] Write a helper `parse_dollars_to_cents(s: &str) -> Result<i64, RxError>` that parses zero-padded dollar strings (e.g., `"000000106607.76"` → `10_660_776`, `"0000000000.00"` → `0`) without floating-point precision loss
- [ ] Write unit tests for `parse_dollars_to_cents` covering:
  - [ ] Leading zeros, zero value, negative values (if present), missing/extra decimal places, and invalid input
- [ ] Write a helper `format_cents(cents: i64) -> String` for readable dollar output (e.g., `$106,607.76`)
- [ ] **Verify:** `cargo test` passes all money-parsing and row-parsing unit tests (including both suppressed and reported sample CSV lines)

---

## Lesson 2.3 — Aggregating 5.3M Rows with `HashMap` & Iterators
*Concepts: `HashMap`, `.entry().and_modify().or_insert()`, iterator combinators, debug vs release builds*
*Companion reading: The Rust Book Ch. 8.3 (HashMaps), Ch. 13.1–13.2*

- [ ] Define a `StateSummary` struct tracking: `row_count`, `suppressed_count`, `total_prescriptions`, and `medicaid_reimbursed_cents`
- [ ] Aggregate all rows in `sdud_2024.csv` into:
  - [ ] `HashMap<String, StateSummary>` (by state)
  - [ ] `HashMap<String, i64>` (Medicaid spend by NDC, plus product name lookup)
- [ ] Print a formatted summary table:
  - [ ] Per-state row count, suppression rate (%), and total Medicaid spend (sorted by spend descending)
  - [ ] Top 20 NDCs by total Medicaid reimbursement
- [ ] **Benchmark lab (Debug vs Release):** Time `cargo run -- inspect ...` vs `cargo run --release -- inspect ...` and record both wall times
- [ ] **Verify:** Suppression rates are between 0% and 100%, and top spend states/drugs look sensible

---

## Lesson 2.4 — Performance Lab: Reusing `ByteRecord` to Eliminate Allocations
*Concepts: Stack vs heap allocation, `&[u8]` byte slices, `csv::ByteRecord` buffer reuse, `std::str::from_utf8`*
*Companion reading: The Rust Book Ch. 4.3 (Slices)*

- [ ] Read `sdud_2024.csv` using `reader.read_byte_record(&mut record)` inside a `while` loop, reusing a **single** `csv::ByteRecord` across all 5.3M rows
- [ ] Parse numeric fields directly from `&[u8]` / `&str` column slices without deserializing owned `String`s on every row
- [ ] Only allocate an owned `String` key when inserting a *brand-new* state or NDC into your `HashMap` (hint: check `if let Some(val) = map.get_mut(key)` before calling `key.to_owned()`)
- [ ] **Benchmark lab (Owned vs Reused Buffer):** Compare wall time and peak memory (`/usr/bin/time -v` or `hyperfine`) of Lesson 2.3 vs Lesson 2.4 on `sdud_2024.csv`
- [ ] **Verify:** Output totals match Lesson 2.3 **to the exact cent** while running noticeably faster

---

## Lesson 2.5 — Lifetimes (`'a`) & Zero-Copy Borrowed Views
*Concepts: Lifetime annotations (`'a`), borrowing from a buffer, `Cow<'a, str>`*
*Companion reading: The Rust Book Ch. 10.3 (Validating References with Lifetimes)*

- [ ] Define a zero-copy view struct borrowing directly from a `ByteRecord`:
  ```rust
  pub struct SdudView<'a> {
      pub state: &'a str,
      pub ndc: &'a str,
      pub product_name: &'a str,
      pub year: u16,
      pub quarter: Quarter,
      pub metrics: UtilizationMetrics,
  }
  ```
- [ ] Write `SdudView::parse<'a>(record: &'a csv::ByteRecord) -> Result<SdudView<'a>, RxError>` that trims whitespace on `&'a str` without allocating
- [ ] Refactor your fast aggregator to consume `SdudView<'a>` cleanly
- [ ] **Verify:** All tests pass, `cargo clippy` is clean, and you can explain why `SdudView<'a>` cannot outlive the `ByteRecord` it borrows from

---

## Lesson 2.6 — Streaming Gzipped JSONL (`.jsonl.gz`) with `BufRead`
*Concepts: `flate2::read::GzDecoder`, `BufReader`, `BufRead::lines()`, streaming JSONL*

- [ ] Implement a reader for `.jsonl.gz` files downloaded in Unit 1 using `BufReader::new(GzDecoder::new(file))`
- [ ] Define a `NadacRow` (or generic `ApiRecord`) struct with `#[derive(Deserialize)]`
- [ ] Stream lines one at a time, parse each JSON object, and compute summary stats (total rows, unique NDCs, min/max `as_of_date`)
- [ ] Update `rx inspect` to handle both `.csv` and `.jsonl.gz` inputs automatically based on file extension
- [ ] **Verify:** `rx inspect` works on both `sdud_2024.csv` and a real `.jsonl.gz` file from Unit 1

---

## Next Up
- Continue to [Unit 3: Traits, Generics, RAII & Testable Architecture](rust_unit3_checklist.md)
