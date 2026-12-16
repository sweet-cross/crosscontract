# Release specs live in contracts/, their execution in services/

The **Release spec** lives in `contracts/release/`: `CrossDataPackageReleaseSpec`,
`CrossDataResourceReleaseSpec` and `DataInstructions`. The `FetchSpec` they build on lives,
with the aggregation specs, in `contracts/fetching/`. The **Release adapter**
(`create_data_package`) lives in `services/package_creator/` and runs against a
`CrossReader`.

`contracts/` thereby becomes the declarative layer: contracts plus the specs that name
them. It already held the submission specs (ADR 0010); the release specs follow the same
rule.

## Why

cross_back has to parse, validate and store release specs. With the specs beside the
adapter, it would have to import a package that depends on the **Reader** and so on
`crossclient/`, just to read a YAML file. The spec module never needed any of that: it
imports only `_helpers`, `_standards` and `constants`, all of which sit below `contracts/`,
and `contracts/fetching/` beside it. So the split closes no cycle and changes no direction
in the import graph.

The execution does not sit with the specs. It fetches through the **Reader** and shapes data
with the Reader's variables (filters, dimension aggregation, labels), so it cannot sit
in `handlers/`, which must not depend on `crossclient/` (ADR 0011). Moving it there means
running it against a `ContractResolver` and pulling the data shaping out of
`services/reader/variables/` first. That is a separate issue, opened once cross_back needs
server-side data packages.

## Consequences worth knowing

- **Import the specs from `contracts`.** Both specs are importable from
  `crosscontract.contracts` and `crosscontract.contracts.release`, `DataInstructions` only
  from the latter; ADR 0013 says what the root exports.
- **The adapter still needs the Reader.** Only the spec is independent of the client;
  building a **Data Package** still needs a live **Reader**.
