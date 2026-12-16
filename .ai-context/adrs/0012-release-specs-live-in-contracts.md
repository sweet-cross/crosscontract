# Release specs live in contracts/, their execution stays in release/

The **Release spec** moves out of `release/data_package/` into `contracts/release/`:
`CrossDataPackageReleaseSpec`, `CrossDataResourceReleaseSpec` and `DataInstructions` now
live in `contracts/release/release_specification.py`. The `FetchSpec` they build on lives,
with the aggregation specs, in `contracts/fetching/`. The **Release adapter** (`create_data_package`,
`_resolve_resource.py`, `_resolve_package.py`) stays in `release/data_package/` and keeps
running against a `CrossReader`.

`contracts/` thereby becomes the declarative layer: contracts plus the specs that name
them. It already held the submission specs (ADR 0010); the release specs follow the same
rule.

## Why

cross_back has to parse, validate and store release specs. With the specs in `release/`,
it would have to import a package that depends on `registry/` and so on `crossclient/`,
just to read a YAML file. The spec module never needed any of that: it imports only
`_helpers`, `_standards` and `constants`, all of which sit below `contracts/`, and
`contracts/fetching/` beside it. So the move closes no cycle and changes no direction in the
import graph.

The execution does not move with it. It fetches through the **Reader** and shapes data
with the Reader's variables (filters, dimension aggregation, labels), so it cannot sit
in `handlers/`, which must not depend on `crossclient/` (ADR 0011). Moving it there means
running it against a `ContractResolver` and pulling the data shaping out of
`registry/variables/` first. That is a separate issue, opened once cross_back needs
server-side data packages.

## Consequences worth knowing

- **The old module path is gone.** `crosscontract.release.data_package.release_specification`
  is removed with no shim. Both specs are importable from `crosscontract.contracts` and
  `crosscontract.contracts.release`, not from the root `crosscontract`. `DataInstructions`
  is exported only from `crosscontract.contracts.release`.
- **`release/` still imports `registry/`.** Only the spec became independent of the client;
  building a **Data Package** still needs a live **Reader**.
