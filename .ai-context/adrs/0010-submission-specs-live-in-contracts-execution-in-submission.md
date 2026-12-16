# Submission specs live in contracts/, their execution above it

Date: 2026-10-13

The declarative parts of a **Submission contract** live below the client: the contract
and its **Extraction instructions** in `contracts/submission/`, and the **Excel layout**
in `contracts/readers/`. What executes them sits above: the **Submission handler** and
the file readers in `handlers/` (ADR 0011), `CrossSubmitter` in `services/submitter/`
(ADR 0013). What a submission contract is, and that it carries its extraction
instructions, is ADR 0004's.

## Why

The client has to parse a `SubmissionContract`. With the specs in the package that
executes them, and that package importing `crossclient` for the submitter, the two
packages would import each other, and Python fails on the half-loaded module as soon as
either is imported first.

The read side already has the shape that avoids this: the **Reader** stands on a
`CrossClient`, which works on contracts defined in `contracts/`, below both. Keeping the
submission specs in `contracts/` gives the write side the same layers, and the import
graph runs one way (AGENTS.md, *Import graph*).

Extraction in `contracts/` imports `transformations`, so `transformations` must import
nothing from `contracts`. That is why `CONTRACT_NAME_PATTERN` lives in the
dependency-free `constants.py`.

## Consequences

- **The Excel layout splits like the contract.** The declaration sits with the specs, and
  the reader that carries it out with the other file readers in `handlers/readers/`. That
  reader needs only the layout and the field names, not the contract; the readers that
  take a contract pass both on, and without a layout read the first sheet as one long
  sheet.
