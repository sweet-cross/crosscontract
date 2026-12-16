# Submission specs live in contracts/, their execution above it

The declarative parts of a **Submission contract** live below the client: the contract and
its extraction specs (`SubmissionContract`, `ExtractionInstructions`, `Target`) in
`contracts/submission/`, and the Excel layout declaration (`ExcelProcessor`, `ExcelSheet`,
`WideLayout`) in `contracts/readers/`. What executes them sits above: the **Submission
handler** and the file readers in `handlers/` (ADR 0011), `CrossSubmitter` in
`services/submitter/` (ADR 0013). `CONTRACT_NAME_PATTERN` lives in the dependency-free
`constants.py`. What a submission contract is, and that it carries its extraction
instructions, is ADR 0004's.

## Why

A client-side `SubmissionService` has to parse a `SubmissionContract`. With the specs in the
package that executes them, and that package importing `crossclient` for the submitter, the
two packages would import each other. Python would fail on the half-loaded `crossclient` as
soon as either side was imported first.

The read side already shows the shape that avoids this. The **Reader** sits on top of a
`CrossClient`, which works on `CrossContract`s defined in `contracts/`, below both. Keeping
the submission specs in `contracts/` gives the write side the same layers, and the import
graph runs one way (AGENTS.md, *Import graph*).

Extraction in `contracts/` imports `transformations`, so `transformations` must import
nothing from `contracts`. That is why `CONTRACT_NAME_PATTERN` lives in `constants.py` and
not with the contracts.

The Excel layout splits the same way as the contract itself: the declaration sits with the
specs in `contracts/readers/`, and the reader that carries it out with the other file
readers in `handlers/readers/`. The reader needs only the declaration and the field names,
not the contract.

## Consequences worth knowing

- **The Excel reader has two layers.** `read_excel_workbook_bytes(processor, field_names,
  data)` does the work. `read_excel_bundle_bytes(contract, data)` and
  `read_excel_bundle(contract, filename)` pass the contract's `excel_processor` sheets and `tableschema` field names on; without an `excel_processor`,
  they read the workbook's first sheet as one long sheet.

