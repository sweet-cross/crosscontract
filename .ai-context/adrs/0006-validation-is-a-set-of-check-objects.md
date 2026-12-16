# Validation is a set of check objects, derived in one place

Date: 2026-08-30

A **Check** is an object: a pydantic model holding what it needs, callable on a
DataFrame, and renderable as one or more pandera checks. One **Derivation**, in the
pandera adapter, turns a **Schema** into checks and takes the **Existing values** as
optional inputs, so the same derivation serves a bare conversion and a full **Data
validation**.

## Why base checks name mechanics, not meanings

`IsUnique(columns)`, not `PrimaryKeyUniqueness`: a single-column unique constraint and a
multi-column primary key are the same rule at different arities. What a rule means on a
schema is a label set at derivation. Negation is a second class (`IsIn`, `IsNotIn`), not
a flag: the two are not complements once nulls are in play, and the class name is the
discriminator when checks are read from a specification.

## Why composites may name a meaning, and a foreign key is not one

A **Composite check** is allowed when its parts produce distinct, actionable messages: a
primary key's "missing", "not unique" and "already exists" are different problems, each
reported as itself. A foreign key fails that test, "value not in the referenced set"
being one message, so it is one base check with SQL `MATCH SIMPLE` semantics. It is a
sibling of `IsIn` rather than an extension, so that no general membership check lets
nulls pass silently.

## Why one derivation, in the adapter

Two lists, checks the schema requires and checks the caller supplies with existing
values, would need merging by an identity of "the same rule", and getting that wrong is
silently harmful: a self-reference whose parent was already stored failed the schema's
check while passing the caller's, because "parent is in this frame" is unsound once data
arrives in batches. One derivation taking optional values leaves nothing to reconcile. A
caller supplies **values, never checks**, so it can inform a check but never weaken one
it asked for.

The derivation sits in the adapter, not on the schema: that leaves one dependency edge
(schema → adapter → checks) instead of two, keeps the schema a description of a table,
and puts all pandera knowledge behind one door. The check classes know *how* to check
and depend on nothing but pandas, pandera and pydantic; the adapter knows *which* checks,
with *which* values.

## Why the key checks are opt-in, except a Contract's primary key

`None` for a group of values means "do not check this"; an empty collection means "check
it, with nothing to compare against". So a schema validated bare checks field
constraints and a **Dimension**'s hierarchy, but no keys.

A **Contract**'s data is always checked for duplicated and missing primary-key values:
that needs nothing from outside the data, and data with a duplicated key is never valid.
Comparing the key with stored keys is opt-in. Foreign keys stay opt-in everywhere, since
an external reference needs outside values to mean anything.

## Why a check is identified by its failure message

Pandera reports one string per check: the error if one is set, the check's name
otherwise. There is no room for a human message *and* a machine-readable tag, so the
failure message carries the identification, and the report parser reads the columns
back out of it. The parser therefore depends on the exact wording of every failure
message (AGENTS.md, *Workflow reminders*). The sentence a submitter reads is added on
top (ADR 0015).

## Consequences

- **An unchecked external reference is silent.** With no values supplied it yields no
  check, and the data validates as if the reference held.
- **One mistake, one message, where the rules allow it.** The primary-key composite
  reports each sub-rule as itself. The dimension hierarchy does not: a non-root row
  naming no parent is reported both by the rule that owns it and by the "other"-entry
  rule, which groups by parent. That second report is accepted.
- **The checks are reusable beyond pandera.** Each is a predicate on a DataFrame, and
  pandera is one rendering of it.
