# Validation is a set of check objects, derived in one place

A **Check** is an object: a pydantic model holding what it needs, callable on a
DataFrame, able to render itself as one or more `pa.Check`s. `PanderaAdapter._derive_checks`
is the only place that turns a **Schema** into checks, and it takes the **Existing values**
as optional arguments, so the same derivation serves a bare conversion and a full
**Data validation**. See the *Validation* section of [GLOSSARY.md](../GLOSSARY.md) for the
terms.

This replaces three differently-shaped, differently-gated blocks in the old adapter, each
building a `pa.Check` around a closure that delegated back to a module-level helper.

## Why base checks name mechanics, not meanings

`IsUnique(columns)`, `IsIn(columns, existing)` — not `PrimaryKeyUniqueness`. The evidence
is in the schema: `fields/base.py` carries a `unique: bool` constraint, so a single-column
unique constraint and a multi-column primary key are the same rule at different arities. A
name like `PrimaryKeyUniqueness` would either duplicate that logic or lie about half its
uses. What a rule *means* on a particular schema is a `label` supplied at derivation.

Negation is a second class, not a flag: `IsIn` and `IsNotIn` rather than
`IsIn(expected=False)`. The two are not exact complements once nulls are in play, and a
flag would leave two opposite rules sharing one `name` — which is the discriminator when
checks are read from a specification, so it has to name the rule.

## Why composites may name a meaning, and a foreign key is not one

`IsValidPrimaryKey` is `IsNotNull` and `IsUnique` and `IsNotIn` taken together, and it is
allowed to say so. The test is whether the sub-rules produce distinct, actionable
messages: for a primary key they do — "not unique" and "already exists" are different
problems, fixed differently — and `to_pandera()` returns a *list* precisely so each is
reported as itself rather than as one opaque `PrimaryKeyError`.

A foreign key fails that test. "Value not in the referenced set" is one message, and a
null row passing is not a failure to report, so it is a single base check,
`IsSubsetOf(columns, allowed, within)`, carrying the SQL `MATCH SIMPLE` semantics itself.
It is a sibling of `IsIn` rather than an extension: a general-purpose membership check
where nulls silently pass is a trap for whoever reaches for one next.

## Why one derivation, and why it sits in the adapter

An earlier design had two lists — checks the schema requires, and checks the caller
supplies carrying existing values — merged by rule so the informed one replaced the
uninformed one. It needed an identity function to recognise "the same rule", and getting
that wrong was silently harmful: a self-reference whose parent was already stored failed
the schema-derived check while passing the caller's, because "parent is in this frame" is
*unsound* once data arrives in batches, not merely weaker.

One derivation taking optional values removes the problem rather than solving it. There is
one check per schema construct, carrying whatever information reached it, so nothing needs
reconciling and no identity is required. A caller supplies **values, never checks**.

It lives in the adapter rather than on `TableSchema` because that leaves one dependency
edge (`schema → adapter → checks`) instead of two, keeps `TableSchema` a description of a
table, and puts all pandera knowledge behind one door. Deriving *a primary key implies a
uniqueness check* is conversion, not deciding.

For the same reason there is no `IsSubsetOf.from_foreign_key`: it would make `checks/`
import from `contracts/schema/reference/`, and that package depends on nothing but pandas,
pandera and pydantic. `checks/` knows *how* to check; the adapter knows *which* checks and
*which values*.

## Why the key checks are opt-in

`None` for a group of values means "do not check this"; an empty collection means "check
it, with nothing to compare against". So `validate_dataframe(df)` checks column
constraints and, for a **Dimension**, the hierarchy — but not the primary key and not the
foreign keys.

This **reverses** the goal the design started from, which was that checks needing nothing
from outside the data should be impossible to switch off. What survives is narrower: the
caller can no longer *weaken* a check it has asked for — supplying values adds strictness
and never removes any — but it can decline to ask.

The cost is real and worth stating: `to_pandera_schema()` called bare returns a schema
that permits duplicate keys, and `BaseContract.validate_data(df)` with no resolver
validates types and dimension structure only. Whoever wants the key checked must say so,
including when there is nothing stored to compare against.

> **Amended 2026-09-13.** For the primary key, the original goal returns at the contract
> level. `BaseContract.validate_data` now always passes `[]` when stored keys are not
> requested, so a **Contract**'s data is checked for duplicated and missing key values
> whatever `check_existing_primary_key` says; the flag governs only the comparison with
> stored keys. Checking a key within the data needs nothing from outside it, and data
> with a duplicated key is never valid.
>
> The trigger was server-side submission validation: each target's rows must be unique
> within themselves but are never compared against stored data, a combination the flag
> could not express. The consequence is that a bare `validate_data(df)` — and with it the
> client's `add_data(df)` — now rejects duplicate keys.
>
> The schema-level entry points are unchanged: `TableSchema.validate_dataframe(df)` and
> `to_pandera_schema()` called bare still leave the primary key unchecked, and the
> `None` / empty-collection distinction above still holds there. Foreign keys stay opt-in
> everywhere — an external reference needs outside values to mean anything.

## Why a check is identified by its failure message

Pandera puts exactly one string per check into `failure_cases`: the `error` if one is set,
the check's name otherwise. There is no room for a human message *and* a machine-readable
tag, so `failure_message()` carries the identification, and `SchemaValidationError` parses
the columns back out of it to collapse a violation into one row. That coupling is
acknowledged rather than liked: the report parser depends on the exact wording of every
`failure_message()`, so the two change together.

> **Amended 2026-11-29.** A failure report now also gives each failed check a **Check
> description**, a plain-English sentence for submitters. It does not compete with the
> identifier for pandera's one string: `describe_check` derives it from the `check` string
> when the report is parsed, and falls back to that string when no description is known.
> The `check` string stays the stable identifier.
>
> Attaching a description when the check is built was rejected. `error=` would replace
> the identifier, `description=` never reaches `failure_cases`, and pandera adds checks
> of its own (dtype, nullability, uniqueness, column presence) that no derivation in this
> package builds, so a mapping from the check string was needed either way.
>
> The consequence is a rule for every new check: its string must identify it and carry its
> values, which for a pandera check means a `name` in pandera's `name(args)` form. A bare
> lambda reports as `<lambda>`, which identifies nothing and cannot be described. A new
> check also gets a description rule; without one it reaches users as its raw string. The
> key checks' descriptions read the `label` set at **Derivation** and the closing phrase of
> each `failure_message()`, adding a third party to the coupling above.

## Consequences

- **An unchecked external reference is silent.** With no supplied values a foreign key
  naming another contract yields no check, and the frame validates exactly like one where
  the reference held. This retires the `ValueError` that
  [ADR 0005](0005-one-contract-resolver-supplies-definitions-and-values.md) kept.
- **One mistake, one message, where the rules allow it.** Where two rules could both fire
  on one defect, the rule that does not own it should stay silent. `IsValidPrimaryKey`
  achieves this by unpacking into one check per sub-rule. The dimension hierarchy does
  not: a row below the root naming no parent is reported by `NonRootElementHasParent`,
  which owns the defect, *and* by the catch-all rule, which groups by parent and so has
  no answer for a row with none. That second report is accepted, not designed.
- **The ported dimension rule changed behaviour once.** `_check_other_entries` wrote its
  grouped answer back over the whole non-root slice, so a frame whose non-root rows all
  lacked a parent produced an empty answer and raised
  `ValueError: cannot set using a list-like indexer…`. Writing the answer back by its own
  index retires the crash and lets that frame pass. It does not change the mixed case: a
  parentless row sitting alongside grouped rows still fails, per the point above.
- **`checks/` is reusable beyond pandera.** The predicate is `__call__(df) -> pd.Series`;
  `to_pandera()` is one rendering of it.
