# Release specs live in contracts/, their execution in services/

Date: 2026-10-18

The **Release spec** lives in `contracts/release/`, and the fetch spec it builds on, with
the aggregation specs, in `contracts/fetching/`. The **Release adapter** lives in
`services/package_creator/` and runs against a **Reader**. `contracts/` is thereby the
declarative layer: contracts plus the specs that name them, as for the submission specs
(ADR 0010).

## Why

cross_back has to parse, validate and store release specs. With the specs beside the
adapter, it would import a package that depends on the **Reader** and so on
`crossclient/`, just to read a YAML file. The spec needs none of that: it imports only
packages below `contracts/` and the fetch spec beside it, so the split closes no cycle.

The execution does not sit with the specs. It fetches through the **Reader** and shapes
data with the Reader's variables (filters, dimension aggregation, labels), so it cannot
sit in `handlers/`, which must not depend on `crossclient/` (ADR 0011). Moving it there
would mean running it against a **Contract resolver** and taking the data shaping out of
the Reader first.

## Consequences

- **The specs are imported from `contracts`.** ADR 0013 says what the root exports.
- **The adapter still needs the Reader.** Only the spec is independent of the client;
  building a **Data Package** needs a live **Reader**.
