# One Contract resolver supplies both definitions and stored values

Date: 2026-08-29

Validating data against a **Contract** needs what the contract cannot know by itself: what
the contracts it references look like, and which values are already stored. One protocol,
`ContractResolver`, supplies both, and the contract itself works out what to ask for.

## Why one protocol and not two

A definitions-only protocol for **Reference validation** and a values-only one for **Data
validation** were rejected. Both lookups are one job, what a contract needs to know about
the world outside itself, and every real implementor carries both anyway. The cost:
reference validation takes a resolver with a method it never calls, and test doubles
grow a stub.

## Why the contract works out what to ask for

Which contract to read, which columns, and how to key the result is schema knowledge, and
confusing the referring fields with the referenced ones is silently wrong rather than a
crash, so it must not be copied into every consumer. Referring and referenced fields
correspond by position, so the library reorders what it gets back by the columns it asked
for; otherwise a composite foreign key compares `(a, b)` against `(b, a)` and rejects
every row. It sits on the contract, not the schema: the primary key and a self-reference
target the contract's own table, and a schema has no name.

## Why the protocol says nothing about access control

Each implementation reads through what its environment allows: the client through an
HTTP read the platform may refuse, a server-side resolver from its database. This package
has no notion of the access model behind either, so promising rows regardless of the
caller's permissions would be a promise it cannot express, enforce or test. A **Data
validation** through the client therefore sees what the caller can read and is advisory;
the platform re-validates on ingest.

## Why the flags name the stored-value half, positively

The contract's data validation takes `check_existing_primary_key` and
`check_existing_foreign_key`. Negative "skip" names with `False` defaults contradicted
each other: "do not skip foreign keys" without a resolver raises for every contract with
an external reference, which is every **ValueVariable**. With positive names a caller
sees on their own call site what they did not ask for, so a weaker validation is never a
silent one.

## Why the resolver is optional

`BaseContract` serves use outside the CROSS platform, where there is nothing to pass.
Asking for a check without a resolver raises, naming both remedies. A null resolver
returning empty frames is no substitute: an empty result means the referenced table
exists and is empty, which fails every referring row.

## Why `None` and `[]` differ

`None` means "not checking this": the check is left out, for the primary key, for the
foreign keys as a whole, or for an external reference whose values the caller leaves out.
A self-reference without supplied values is checked against the data's own rows. An
empty list is a result: the referenced table is empty, so every non-null referring row
fails; for a primary key it means no stored keys (ADR 0006).

## Why a Protocol with abstract methods, not an ABC

Real implementors inherit the protocol, so a missing method fails at construction rather
than deep inside a submission. Test doubles satisfy it structurally without inheriting.
An ABC would force the doubles to inherit; a plain Protocol would let a stale subclass
inherit an empty body that returns `None`.

## Consequences

- **`ContractResolver` is public API.** Changing it breaks implementors outside this
  repository; `CrossContractResolver` and cross_back's resolver both inherit it.
- **The client fetches nothing by default.** Its data validation leaves both flags off
  and uses the library's names for them.
- **Bridging async to a synchronous resolver is the implementor's problem.** This package
  has no async code.
- **The foreign-key flag governs the whole check**, so self-referencing foreign keys go
  unchecked on the default path. The primary key is different (ADR 0006).
