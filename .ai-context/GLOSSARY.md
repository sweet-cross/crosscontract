# CrossContract

The shared language of the `crosscontract` package: data **Contracts** that describe
tabular datasets for the CROSS data platform, and the read layer that consumes them.
This file is a glossary, not a spec — it defines what terms mean, not how they are
implemented.

## Language

### The contract

**Contract**:
A formal, documented agreement describing a tabular dataset — a blueprint shared between
a **Data provider** and a **Data consumer**. It is **Metadata** + **Schema**, and
carries no data itself. Every contract has a **contract type** (**ValueVariable**,
**Dimension**, **FlexibleDimension**, **Submission**, or **General**).
_Avoid_: spec, model, definition (when meaning the whole Contract)

**Metadata**:
The descriptive and operational half of a **Contract** — title, description, tags,
ownership, versioning. For CROSS contracts the entries are fixed by the CROSS team;
custom contracts may define their own set.

**Schema**:
The structural half of a **Contract** — field names, data types, mandatory/optional,
constraints, and the primary/foreign keys. *Is* a Frictionless Table Schema, more
strictly defined (typed **table types**, mandatory fields, dimension invariants) and
slightly extended (**Field descriptors**). Describes logical content only, independent of
file format. The correspondence is tight at this level only — a **Contract** above it is
*not* a Frictionless Data Resource, which would bind to a physical file.

**BaseContract** vs **CrossContract**:
A **BaseContract** is the minimal contract (name + schema) for use *outside* the CROSS
platform — bilateral exchange or another platform. A **CrossContract** is the full
CROSS-platform contract, adding the CROSS metadata. "Contract" unqualified means the
concept; reach for these names only when the platform boundary matters.

**Field descriptor**:
Extra semantic information attached to a **Schema** field beyond its type and
constraints — e.g. unit information — enriching the Frictionless standard.

**Contract type**:
The kind of a **Contract** — what the contract is *for*: **ValueVariable**,
**Dimension**, **FlexibleDimension**, **Submission**, or **General**. It selects, but is
not the same thing as, the **Table type** that shapes the contract's **Schema**.

**Table type**:
The kind of a **Schema** — which structural template the **Schema** follows. Each
**Contract type** maps to exactly one table type, but several contract types may share
one: there are five contract types and four table types, and **Submission** maps onto
the **General** table type because a submission bundle needs its own contract type but
not its own schema. The mapping is therefore *not* the identity — never assume the two
strings are equal, and never mint an empty schema class just to give a contract type a
name of its own. Go through the mapping.

### The platform and its access layers

**CROSS platform**:
The central server that stores **Contracts** and their data, enforces the lifecycle, and
validates submitted data against its contract.
_Avoid_: server, backend, API (when meaning the platform as a whole)

**Reader**:
The consumer-facing, **read-only** access layer: name a **Contract** and get a
**Variable** back with its **Dimensions** resolved, labelled, and ready to aggregate.
`CrossReader` in code.
_Avoid_: Registry (the former name; `CrossRegistry` remains as a subclass of `CrossReader`)

**Client**:
The lower-level access layer to the **CROSS platform**, and currently the *only* write
path — creating contracts, changing status, and submitting data go through it.

**Submitter**:
The provider-facing access layer, and the mirror of the **Reader** on the write side:
name a **Submission contract** stored on the platform and hand it a delivered bundle,
and it runs the whole **Submission validation** or submits the bundle. It does neither
itself: it fetches the submission contract through the **Client** and passes through,
and the **Client** in turn runs the **Submission handler** against a **Contract
resolver** that reads from the platform. Like the **Reader** it stands *on* a
**Client**; unlike the **Submission handler** it is connected by definition — that is
what distinguishes it from every other `Submission*` term, all of which run offline.
_Avoid_: submission client (the word **Client** names the layer beneath it), uploader,
ingest client

**Project**:
The owner of submitted data on the **CROSS platform**. A caller acts *on behalf of* one
project when writing or deleting data — named explicitly, or inferred by the platform
when the caller belongs to exactly one. Reads are not narrowed this way: they span every
project the caller may read. A **Contract** itself belongs to no project; only the rows
stored under it do.
_Avoid_: workspace, tenant, organisation, group

### Validation

Three checks, distinguished by what must be fetched from outside the **Contract**:
nothing, other **Contracts**' definitions, or the values already stored.

**Well-formedness**:
A **Schema** satisfying its own structural rules — field types, mandatory fields,
dimension invariants, key definitions. Established when a **Contract** is loaded and
needs nothing beyond the contract itself.
_Avoid_: validation (unqualified), schema check

**Reference validation**:
A **Contract** checked against the **Contracts** it names — they exist, and the
referenced fields line up. Definition against definition; no data is read. Needs a
**Contract resolver**. For a **Submission contract**, the **Contracts** it names are those
its **Targets** name.
_Avoid_: foreign key validation (that is the row-level check inside **Data
validation**), dependency check

**Data validation**:
Tabular data checked against a **Contract** — types, constraints, and keys. Meaningful
without a **Contract resolver**, which is required only to check against **Existing
values**; without one, keys are still checked *within* the data at hand.
_Avoid_: schema validation, dataframe validation

**Contract resolver**:
The single supplier of everything a **Contract** cannot know alone — the definitions of
other **Contracts**, and the **Existing values** stored under them. It says nothing about
access control: each implementation reads through whatever its environment allows, and a
**Data validation** is only as complete as what that read returns.
_Avoid_: reference source, lookup, repository

**Existing values**:
The already-stored values a **Data validation** is checked against — the **Contract**'s
own primary keys, and the referenced fields of the **Contracts** it points to. Distinct
from the values in the data being validated.
_Avoid_: reference values (overloads **Reference validation**), existing keys

**Check**:
A single named rule applied to data during a **Data validation** — that a set of columns
holds unique values, that their values all appear in a given set, that a **Dimension**'s
levels line up. A check names the *rule*, not the reason for it: the same uniqueness rule
serves a primary key on one **Schema** and a single-column unique constraint on another,
so what it means here is recorded alongside it as a label.
_Avoid_: task, validator, constraint (a constraint is declared on a **Schema** field; the
check is the rule derived from it)

**Check description**:
The plain-English sentence a failure report gives for a failed **Check**, read from the
string that identifies the check; where none is known, that string itself.
_Avoid_: error message (ambiguous with the identifying string and the exception's own
message)

**Base check**:
A **Check** performing one operation, whatever it is about — jointly unique columns,
membership in a set, absence of nulls, a foreign key. Base checks carry no domain meaning
of their own; what a rule means on a particular **Schema** is its label.
_Avoid_: primitive check, simple check

**Composite check**:
A **Check** combining several base checks and naming what they mean together, such as a
valid primary key. A composite is warranted only when its parts produce distinct,
actionable messages, so a report can say which of them broke. A foreign key is not one:
"value not in the referenced set" is a single message.
_Avoid_: compound check, aggregate check

**Derivation**:
Turning a **Schema** into the checks a **Data validation** runs, in one place, taking the
**Existing values** as optional inputs. A caller supplies values, never checks, so it can
inform a check but cannot weaken one it has asked for. Supplying nothing for a group of
keys leaves those checks out entirely; supplying an empty collection runs them with
nothing to compare against.
_Avoid_: assembly, check building

### Roles and lifecycle

**Data provider**:
The party that delivers data conforming to a **Contract** and runs **Data validation**
against that contract before submission.

**Data consumer**:
The party that reads data described by a **Contract**, relying on it to know the
structure and meaning without inspecting the data first.

**Draft / Active / Suspended / Retired**:
The four lifecycle statuses of a **Contract** on the platform.
- **Draft** — exists but not yet in force; not accepting data, freely editable.
- **Active** — in force; data may be submitted and read.
- **Suspended** — submissions stopped but the contract is not yet ready for deletion; a
  reversible pause that may later return to **Active**. Existing data stays readable.
- **Retired** — permanently decommissioned; terminal state and the only one from which
  the stored data may be dropped.

### Naming — name, label, title

These follow the Frictionless table standard.

**name**:
The unique, schema-defined machine identifier — of a **Contract**, a **Schema** field,
or (as `id`) a **Dimension** member. Stable, used in code and foreign keys; not a display
string.
_Avoid_: id (except the literal Dimension-member `id` field), key, slug

**label**:
The human-readable display string of a **Dimension** member, used in graphs and tables.
Exists only on Dimensions (`label_map` maps member name → label).
_Avoid_: title (at member level), caption

**title**:
The human-readable title of a **Contract** / **Variable** as a whole — never of an
individual member.
_Avoid_: label (at contract level), heading

### Datasets and what they hold

**Variable**:
A measured dataset — observations/numbers that reference one or more **Dimensions**.
The thing a data consumer actually wants.
_Avoid_: indicator, time series, fact, value (when meaning the whole dataset)

**ValueVariable**:
The **contract type** that declares a **Variable**: a primary key identifying the row,
plus one or more **Measures**. Names the schema flavour, not the data itself. Every field
is one or the other, so an attribute that is not a **Measure** is part of the row's
identity or does not belong in the contract at all.

**Measure**:
A field of a **ValueVariable** outside its primary key — the measured quantity itself,
always numeric and meant to be aggregated across **Dimensions**. A **ValueVariable** has
at least one.
_Avoid_: value, metric, observation (an observation is the whole row, not one field)

**Qualifier**:
A non-numeric key column of a **ValueVariable** that references no **Dimension**. It is
part of the row's identity — two rows differing only in a qualifier are two observations,
not a conflict — but it is not an axis: summing across it is meaningless.
_Avoid_: attribute, tag, descriptor (a **Field descriptor** is a different thing)

**General**:
The legacy fallback **contract type**, predating the typed contracts. Any tabular
contract that isn't a **Variable** or a **Dimension** (e.g. a mapping/bridge or lookup
table). Should no longer be chosen for new contracts; its long-term fate (deprecate vs.
keep as a generic escape hatch) is undecided while existing contracts migrate to the
typed forms. **Submission** was added rather than reusing it, precisely to avoid
deepening a dependency on a type whose deprecation is open.

The **General** *table type* is not legacy in the same way, and this is the one place
the two vocabularies visibly come apart: **Submission** maps onto it, so the structural
template outlives the contract type that shares its name. "General is legacy" is a
statement about the contract type only.

### Dimensions — the anchors of the model

**Dimension**:
A categorical axis that a **Variable** is measured against, and an anchor of the star
schema. Unqualified, "Dimension" means the strict **hierarchical** form: members carry a
`level` and a `parent_id`, so leaf values roll up to totals. A Dimension may only
reference itself (its own `parent_id`) — it cannot reference another Dimension.
_Avoid_: category, axis, lookup (when meaning a hierarchical Dimension)

**FlexibleDimension**:
The flat form of a **Dimension** — members with no parent/child hierarchy (e.g.
scenarios, model variants), so values are *not* aggregatable across it. Still carries
human-readable `label` and `description` so it behaves like a Dimension for labelling.

**Level**:
The depth of a member within a (hierarchical) **Dimension**, starting at 0 for the top.
A member at level N references a parent at level N−1.

**Aggregation**:
Collapsing a **Variable**'s rows by rolling its **Dimension** members up to a coarser
level, a target set of ids, or a custom grouping.

**Sum invariant**:
The load-bearing property of every hierarchical **Dimension**: each leaf rolls up to
exactly one parent and the **"other" entries** absorb the remainder, so summing leaf
values equals the totals with no double-counting and no loss — at any mix of levels.
(Our coined term; the property predates the name.)

**Member**:
A single entry (row) of a **Dimension** — one value of that categorical axis, identified
by its **name** (`id`) and shown by its **label**.
_Avoid_: entry, element, category value (pick "member")

**"other" entry**:
The catch-all sentinel **member** every hierarchical **Dimension** carries — `other` at
the root, `<parent_id>_other` at each sub-level — so uncategorised data has a home and the
**Sum invariant** still holds.

### Release and distribution

**Data Resource**:
A **Contract** bound to a physical data file — the contract's descriptive metadata *plus*
a **Data specification**, so it is self-contained and ships alongside its file. There is no
bespoke CROSS class for this: a Data Resource *is* a Frictionless resource descriptor,
emitted by the **Release adapter**.
_Avoid_: file descriptor, dataset (when meaning the bound resource)

**Data specification**:
The file-binding part a bare **Contract** lacks — `path`, `format` (`csv` | `parquet`),
`encoding`, and the derived `profile` — that turns a **Contract** into a **Data Resource**.
The **Release adapter** owns it: `format` is chosen, the rest derived (so the file
description is correct by construction).

**Data Package**:
A bundle of **Data Resources** plus package-level metadata, distributed as a single zip
archive. The realized output of the **Release adapter**: a Frictionless package descriptor
plus its data files, written to disk as a zip.

**Release adapter**:
The translation from CROSS **Contracts** to a Frictionless **Data Package**, parameterised
by how each resource's data is obtained. It fetches through the **Reader**, overlays the
**Release spec**, and emits Frictionless descriptors directly — there is no parallel CROSS
descriptor hierarchy. Resource descriptive metadata **overrides** the contract's defaults
field-by-field; package metadata is **authored** wholesale (a package has no contract to
default from).
_Avoid_: export, dump, builder (when meaning the whole adapter)

**Release spec**:
The **Build spec** for a release — a **CrossDataPackageReleaseSpec** (authored package metadata) plus a
list of **CrossDataResourceReleaseSpec** (per-resource metadata overrides, the chosen `format`, and the
**fetch** instructions). Names the resources to pull and how; the **Release adapter**
consumes it. Declarative like the **Submission contract**: it lives with the **Contracts**
and can be parsed and validated without the platform.
_Avoid_: release specification, descriptor (the spec is the recipe, not the output)

**Frictionless descriptor** (the permissive mirror):
A faithful, permissive model of the *upstream* Frictionless `Data Resource` / `Data
Package` — accepts unknown keys, imposes no CROSS rules. This *is* the **Release adapter**'s
output type (so the release is Frictionless-compliant by construction) and also serves
interop / round-tripping of arbitrary descriptors. The CROSS restriction lives upstream in
the **Contract** and in the adapter's file-binding guard, not in a separate strict
descriptor class.

### Transformations and build specs

**Transformation**:
A named, parameterised operation applied to a **Variable**'s tabular data — e.g.
renaming or dropping columns, or remapping values — declared rather than coded, and
applied in declared order. Schema-agnostic: it knows DataFrames, not **Contracts**,
**Schema**, or **Dimensions**.
_Avoid_: spec, block (for a single transformation — those name a **Build spec**)

**Build spec**:
A declarative description (YAML) of an artifact to assemble from platform data — which
**Variable**(s) to load and the ordered **Transformations** to apply to each. Concrete
forms (the **Release spec** for a data package, a plot spec, …) each admit their own
permitted set of **Transformations**. Distinct from a **Data specification**, which is the
file-binding part of a single **Data Resource**, not a build recipe.
_Avoid_: spec (unqualified — ambiguous with **Data specification**)

### Submission and extraction

**Submission contract**:
A **Contract** describing a delivered *bundle* — one file carrying rows for many
datasets at once — together with the **Extraction instructions** for splitting it. Its
**Schema** describes the bundle itself, not any dataset extracted from it, and declares
neither a primary key nor foreign keys: a bundle is not stored as a table, so structural
claims about it cannot be honoured. They belong to the **Contracts** its **Targets** name.
Contract type **Submission**.
_Avoid_: extractor (the legacy hand-written Python form; the thing that *executes* a
submission contract is the **Submission handler**), submission spec

**Extraction instructions**:
The declarative half of a **Submission contract**: a **Routing column**, reusable
**Transformation profiles**, and one **Target** per dataset to extract. They *name* their
target **Contracts** and never resolve them — extraction is a pure bundle → tabular data
function, and validating each result against its target contract happens downstream.
_Avoid_: extractor (say **Submission handler** for the executor), mapping, rules

**Transformation profile**:
A named, ordered list of **Transformations** defined once in **Extraction instructions**
and referenced by several **Targets**. A target's own transformations run *after* its
profile's. Profiles do not compose and do not inherit from one another.
_Avoid_: template, base, mixin (each implies composition, which is deliberately absent)

**Target**:
One entry in **Extraction instructions**, identified by its **name**: which rows to take
from the bundle, the **Transformations** to apply to them, and the name of the
**Contract** the result is validated against. Where the rows to take are not stated
explicitly, they default to those whose **Routing column** holds the target's name — the
one place in this language where an identifier doubles as data. A target's name carries
no pattern and no maximum length, unlike a **Contract**'s: it identifies the target
inside its own spec and never leaves it. Exactly one target per contract — a contract is
never fed twice — though several targets may take the same rows and reshape them
differently.
_Avoid_: output, destination, extractor (say **Submission handler** for the executor)

**Routing column**:
The bundle column whose value selects a **Target**, conventionally `variable`, required
and string-typed. When a **Target** omits its `filters`, they default to a single filter
on this column. Its permitted values are *not* derivable from the targets — a target may
constrain other columns entirely and never mention this one — so no `enum` is derived and
an authored one is an ordinary field constraint. Whether every row actually reaches a
target is answered against data instead; see **Unclaimed rows**.
_Avoid_: discriminator (reserved for the `type` / `table_type` tags of the pydantic
unions), variable column

**Unclaimed rows**:
The rows of a submitted bundle that no **Target**'s filters match, and which extraction
would therefore silently drop. A property of the **bundle**, not of any one **Target** —
so it is asked for on its own and is no part of the target step of a **Submission
validation**. The **Submission handler** reports them on their own, and its full
**Submission validation** treats them as an error that stops the run. Filters
are matched against the column's string form, which can only under-match, so a filter
that fails to match surfaces here rather than passing unnoticed. Rows claimed by *more*
than one target are legal and a separate question; they have no term yet.
_Avoid_: leftover, unpacked, orphan rows, unrouted, uncovered

**Submission handler**:
The executor that applies a **Submission contract**'s **Extraction instructions** to a
delivered bundle. For one target, it selects the rows the target claims, applies its
**Transformation profile** and then its own **Transformations**, and checks the result
against the **Contract** it names. It answers for one target or for every target, and
across targets it collects every failure rather than stopping at the first — the same
posture the row-level checks take within one dataset. It reports **Unclaimed rows**. It
also runs the full **Submission validation** and owns its policy: a bundle that fails its
own **Schema**, and **Unclaimed rows**, each stop the run before the next step. It
obtains a target's **Contract** from the caller, either handed over directly or through a
**Contract resolver**, and never reaches for one itself, so it runs offline.
_Avoid_: extractor, processor, pipeline

**Submission validation**:
The two-step check of a delivered bundle: first the bundle as a whole against the
**Submission contract**'s own **Schema**, then each extracted **Target** against the
**Contract** it names. The first step is an ordinary **Data validation** of the
**Submission contract** against the bundle, so it needs nothing new — the contract
already answers it, and answers it without reaching the platform, since a bundle schema
declares no keys to look up; the second is the **Submission handler**'s. Between them,
the bundle's **Unclaimed rows** are checked. The **Submission handler** runs all three
and stops at the first that fails. By default it does not compare the targets' primary
keys with the **Existing values**, because a submission replaces the rows stored under
its `replace_key`; keys duplicated or missing within the data are caught either way.
_Avoid_: bundle validation for the whole (it names only the first step — which is the
right name for that step alone), submission check

## Relationships

- A **Contract** is **Metadata** + **Schema**, and has exactly one **Contract type**.
- Each **Contract type** maps to exactly one **Table type**, which fixes the shape of
  the **Schema**. Several contract types may map to the same table type.
- A **ValueVariable** contract declares a **Variable**; a **Dimension** /
  **FlexibleDimension** contract declares a **Dimension**.
- A **ValueVariable**'s fields partition into its primary key and its **Measures**, both
  non-empty and neither overlapping. A key column is not necessarily a **Dimension**
  reference: it may be a **Qualifier**, so "in the key" does not imply "safe to aggregate
  over".
- A **Variable** references one or more **Dimensions** (star schema: Variable = fact,
  Dimensions = axes).
- A **Dimension** references only itself (member → parent member); it never references
  another Dimension.
- A hierarchical **Dimension** is a strict tree of **Members** across **Levels**, with an
  **"other" entry** per level — together these give the **Sum invariant**.
- The **CROSS platform** stores **Contracts** and data and runs the lifecycle
  (**Draft → Active ⇄ Suspended → Retired**).
- The **Reader** reads **Variables** from the platform; the **Client** is the write
  path. **Data providers** write, **Data consumers** read.
- The **Reader** and the **Submitter** are the two role-facing layers over one
  **Client** — **Data consumer** and **Data provider** respectively.
- A **Data Resource** is a **Contract** + a **Data specification**; a **Data Package**
  bundles many **Data Resources** for distribution.
- The **Release adapter** consumes a **Release spec** (a **CrossDataPackageReleaseSpec** + many
  **CrossDataResourceReleaseSpec**) and a **Reader**, fetches each **Variable**'s data and **Contract**
  through a **ContractResource**, and emits a Frictionless **Data Package** (zip) — overriding
  contract metadata per resource and authoring package metadata wholesale.
- A **Build spec** names one or more **Variables** and an ordered list of
  **Transformations** per variable; each kind of **Build spec** permits its own subset of
  **Transformations**. A **Transformation** touches tabular data only — never
  **Contracts**, **Schema**, or **Dimensions**.
- A **Contract** is checked three ways: **Well-formedness** when it is loaded,
  **Reference validation** against the **Contracts** it names, and **Data validation**
  against actual rows. Only the first needs nothing from outside the contract.
- **Reference validation** consumes a **Contract resolver**'s definitions; **Data
  validation** consumes its **Existing values**. One resolver answers both, because both
  questions are about the world outside the **Contract**.
- The **Client** and the **CROSS platform** each provide a **Contract resolver**. A
  **Data provider** validates through the client before submitting; the platform
  re-validates authoritatively on ingest.
- A **Data validation** runs the checks a single **Derivation** produces from the
  **Schema**. The caller passes **Existing values**, never checks, so it can inform a
  check but cannot weaken one it has asked for.
- A **Contract resolver** supplies Contracts that hold data; it never supplies a
  **Submission contract**, which is stored apart and holds no data of its own.
- Validating a **Contract**'s data always checks its primary key within the data: data
  with a duplicated or missing key is never valid. Comparing the key against **Existing
  values** is opt-in. The foreign-key checks are opt-in as a whole: a caller that supplies
  no values for them leaves them out. A **Dimension**'s invariants and the field
  constraints run either way, needing nothing from outside the data.
- A **Submission contract** is a **Contract** whose **Schema** describes a delivered
  bundle, plus **Extraction instructions**. Its **Contract type** is **Submission**,
  which maps to the **General** **Table type** — the first contract type not backed by a
  table type of its own name. Because nothing is stored under a bundle's name, its
  **Schema** must declare neither a primary key nor foreign keys; field constraints
  still apply.
- **Extraction instructions** hold a **Routing column**, zero or more **Transformation
  profiles**, and one **Target** per extracted dataset. Each **Target** names the
  **Contract** its output is validated against and never resolves it; one contract is fed
  by exactly one target.
- Submission is the ingress mirror of the **Release adapter**: release turns
  **Contracts** into a **Data Package** for distribution, submission describes a
  delivered bundle and how it splits back into per-contract datasets. Both name
  **Contracts** without resolving them. Executing the instructions against actual data is
  a separate concern from the spec that describes them.
- The **Submission handler** is that execution: it holds a **Submission contract** and a
  bundle, and answers per **Target**. **Unclaimed rows** are a property of the pairing —
  the bundle against the instructions — not of either alone, which is why the handler
  rather than the contract reports them.
- A **Submission validation** is two **Data validations** at different grains: the bundle
  against the **Submission contract**, then each **Target**'s extracted rows against the
  **Contract** that target names. The handler runs the second grain itself and asks the
  **Submission contract** for the first.

## Example dialogue

> **Consumer:** "I pulled the emissions **Variable** and summed it by region — can I
> trust the national total if some rows are at city level and some at country level?"
> **Domain expert:** "Yes. Region is a hierarchical **Dimension**, so the **Sum
> invariant** holds — every leaf rolls up to exactly one parent, and anything
> uncategorised lands in the **`other` entry**. Mixed levels still sum correctly."
> **Consumer:** "And the scenario column?"
> **Domain expert:** "That's a **FlexibleDimension** — flat, no hierarchy. You can group
> by it but there's nothing to roll up, so don't sum *across* scenarios."

## Flagged ambiguities

- **`use_titles` is a misnomer.** The reader's `use_titles=True` swaps in **labels**
  (via `label_map`), not **titles**. In our language a **title** belongs to a
  **Contract**, a **label** to a **Dimension member** — the parameter crosses that line.
  Conceptually it is "use_labels"; renaming is a separate code decision.
- **"Variable" was overloaded.** Resolved: **Variable** = the dataset concept,
  **ValueVariable** = the contract type that declares it, and the reader's runtime
  object is just the in-memory handle to a Variable — not a third meaning.
- **"Dimension" — umbrella vs. strict.** Resolved: "Dimension" unqualified means the
  strict hierarchical form; **FlexibleDimension** is the flat sibling. Both share a
  common base, but the default meaning is the hierarchical one.
- **Dimension schema on release egress — resolved.** The **Release adapter** fetches every
  **Contract** through the **Reader**, i.e. through the trusted-source path
  (`from_server`), which strips and regenerates a **Dimension**'s rigid schema from its
  template. The adapter embeds *that* trusted schema directly, so the old `from_contract`
  round-trip — which fed a materialized dimension schema back through the constructor and
  tripped the rigidity guard — never happens on this path. The rigidity guard remains a
  **feature** on ingest; do not loosen it.
- **`ContractResource` vs `CrossDataResource` — resolved.** One word apart, two layers:
  **`ContractResource`** is the **Reader**/**Client** per-contract fetch handle (wraps a
  **Contract**, exposes `get_data()`) and is untouched by release work; `CrossDataResource`
  was the bespoke release descriptor and is **retired** (the **Release adapter** emits a
  **Frictionless descriptor** instead). When someone says "the release resource", they mean
  the Frictionless resource descriptor, never the fetch handle.
- **The three validations have no distinct names in code.** **Well-formedness** is
  `validate_structural_integrity` on the schema, **Reference validation** is
  `validate_references` on the contract, and **Data validation** appears as
  `validate_data` / `validate_dataframe` at three layers. The language distinguishes
  them; the code does not yet. Renaming is a separate decision — use the terms in prose
  regardless.
- **"reference" is load-bearing twice.** A foreign key *is* a reference, so both
  **Reference validation** (do the named contracts line up?) and the foreign-key check
  inside **Data validation** (do these row values exist?) concern references. Resolved:
  **Reference validation** is definition-only; anything concerning values is **Data
  validation**, and its inputs are **Existing values** — never "reference values".
- **"spec" was overloaded.** Resolved: a single **Transformation** is *not* "a spec"; the
  declarative manifest that lists variables and transformations is a **Build spec**
  (data-package spec, plot spec). Unqualified "spec" is banned because it also collides
  with **Data specification** (the file-binding part of a **Data Resource**).
- **"registry" for transformation dispatch — not the read layer.** When transformations were
  proposed, "registry" was meant only in the dict/dispatch-pattern sense, not the read
  layer (then `CrossRegistry`, now the **Reader**, `CrossReader`). Resolved: there is no transformation
  "registry"; each **Build spec** holds a discriminated union of **Transformation** models
  that dispatch on a `type` tag (the same discriminator key as the `fields/` and `schema/`
  unions).
