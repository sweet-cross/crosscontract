# Submission contracts carry their extraction instructions

Date: 2026-08-21

A **Submission contract** is a **Contract** whose **Schema** describes a **Bundle** and
which also carries its **Extraction instructions**: a **Routing column**, reusable
**Transformation profiles**, and one **Target** per dataset to extract. It is authored as
one YAML file. Where it lives is ADR 0010's, how it is executed ADR 0011's.

## The contract carries the spec

This is the deliberate asymmetry with ADR 0003: a **Release spec** names contracts and is
not one; on ingress the artifact *is* a contract, with the instructions inside. A bundle
has a schema of its own, and that schema and the instructions for splitting it are two
halves of one authored thing. Kept apart, they would be two files that must agree about
the bundle's shape, with nothing enforcing it. Together, the routing column is checked
against real fields at load time, and a bundle can be checked against the targets that
claim its rows.

The cost: a submission contract is not interchangeable with a plain contract on the wire;
it carries keys a plain `CrossContract` rejects.

## Extraction names its target contracts and never resolves them

A **Target** carries a contract name and nothing more. Extraction is a pure function from
bundle to tabular data, and validating each result against its contract is a separate
step whose contracts come from the caller, directly or through a **Contract resolver**.
No spec needs a platform connection to load, validate or execute, and no part of the
package, the handler included, looks a target contract up on its own.

The accepted cost is redundancy: column drops and type casts are authored in the spec
rather than derived from the target schema, so the same facts appear twice and can drift.
Deriving them would be less code; it is rejected because it would make every spec
unloadable without the platform.

## Transformation profiles are append-only and do not compose

A **Target** may name one **Transformation profile** and add its own transformations; the
profile's run first. Profiles do not reference each other, and there is no `extends`.

The shared steps are the *tail* of a pipeline and the varying part is its *head*: a
profile renames `timestamp` to `year` and casts it, and a target then adjusts values in
the renamed columns. Base-first composition would run steps on columns that do not exist
yet. If composition is ever wanted, the order that fits is own steps first, then the
base: the inverse of the usual `extends`, so adding `extends` with its usual meaning
would be a silent bug.

## Consequences

- **The routing column's permitted values are not derived from the targets.** A target's
  filters may constrain any columns, so the set is underivable. Whether every row is
  consumed can only be decided against data: that is **Unclaimed rows**. An authored
  `enum` on the routing field is an ordinary field constraint.
- **A target is identified by its name, not by its contract.** The name is spec-local,
  unique across targets, and carries no pattern or length limit; the contract name carries
  `CONTRACT_NAME_PATTERN` because it ends up in a URL. Results are keyed by target name.
- **One target per contract is a guard, not an identity.** Feeding a contract twice makes
  the merged rows collide on its primary key once the routing column is dropped. Kept
  apart from the name, the rule stays relaxable. Two targets may take the same rows for
  different contracts.
- **A bundle's schema makes no structural claims**: no primary key, no foreign keys.
  Nothing is stored under a bundle's name, so a key on it is a claim nothing can honour.
  The cost: duplicated bundle rows are caught only by the target contract's own primary
  key (the routing column is part of any identifying key, so duplicates land in one
  target), and not at all for a target without one.
- **`SubmissionContract` inherits `CrossContract`**, so it is accepted wherever a
  `CrossContract` is. Its contract type, Submission, maps to the General table type: a
  bundle needs its own contract type, not its own schema. Its reference validation checks
  that every target contract resolves and declares the **Replace key** columns.
- **Failures are collected across targets** and reported together, one per target, with
  no fail-fast option. A wiring error, an unresolvable or mismatched contract, raises at
  once instead. A target claiming no rows is valid: unlike an empty release resource, an
  empty target is a submission that carried nothing this round.
- **The handler is pandas, settled.** Every transformation maps a DataFrame to a
  DataFrame, and the client serializes a DataFrame; another engine would mean
  reimplementing the transformations or converting back to pandas per target.
- **Filters have one form, a mapping.** An omitted `filters` is filled in on load as a
  filter on the routing column by the target's name. There is no scalar shorthand: it
  would do the same job by a second route.
