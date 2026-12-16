# Submission execution lives in handlers/, transport in crossclient/

Date: 2026-10-17

Executing a **Submission contract** lives in the top-level `handlers/` package: the
**Submission handler** and the file readers that turn a delivered file into a **Bundle**.
`crossclient/` keeps transport only; its per-contract submission resource validates and
submits bundles by delegating to the handler, and `CrossSubmitter` passes through by
name. That `CrossSubmitter` is the **Data provider**'s entry point is ADR 0007's.

## Why

The low-level client is the central service layer, the same way a contract's resource
validates and uploads data for a **Contract**. So validating and submitting a bundle
belongs on the resource, and everything the resource calls must sit at or below
`crossclient/`. Inside `crossclient/`, execution would give the transport package a
second job, though it runs offline and needs only a contract and a **Contract resolver**;
a sibling package keeps the two apart.

`handlers/` sits below `crossclient/` and must not import it, so the handler cannot raise
exceptions defined there. Every exception class therefore lives in one top-level
`exceptions/` package, which imports nothing from the rest of the package. It does depend
on pandas and pandera, because the schema validation error carries the report parser.
Only the factory that turns an HTTP response into a client error stays in `crossclient/`.

## The full validation is a method on the handler

The handler runs the whole **Submission validation**: the bundle against its own
**Schema**, then its **Unclaimed rows**, then every **Target**, stopping at the first step
that fails. A failed bundle stops the run, and unclaimed rows are an error. A method
keeps the handler the one public element for executing a submission, since it already
binds the contract and the bundle, and taking any **Contract resolver** keeps a local
contract checkable without the client. The two bundle steps also run on their own, with
no resolver: a **Submission contract** declares no keys, so nothing is compared against
stored values, and the platform checks a bundle this way at upload, before any target is
validated.

Two choices follow the platform's ingest pipeline:

- **Stored primary keys are not compared by default; stored foreign keys are.** The
  stored keys include the rows a resubmission replaces under its **Replace key**, so
  comparing against them would reject every correction. Duplicated or missing key values
  within a target are caught either way (ADR 0006); collisions with rows stored by
  *other* submissions are not. The foreign-key comparison is off by default elsewhere
  only because a resolver is optional there; a submission always has one.
- **No reference pre-check.** A target contract the resolver cannot supply surfaces in
  the target step as an error of its own, not among the collected failures. The platform
  checks that every target contract declares the **Replace key** columns when the
  submission contract is created.

## Submitting

Submitting validates with the handler's defaults, then uploads the bundle exactly as
delivered, as parquet. There are no per-check flags on submit: validation is on or off as
a whole, and custom checks run as a separate validation followed by a submit without
validation. A bundle file is read into a frame and goes the same way, so every upload
reaches the platform as parquet.
