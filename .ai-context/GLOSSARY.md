# CrossContract

The shared language of the `crosscontract` package: data **Contracts** describing tabular
datasets on the CROSS data platform, and the layers that read and submit data under them.

## Language

### The contract

**Contract**:
A formal agreement describing a tabular dataset, shared between a **Data provider** and a
**Data consumer**: **Metadata** plus **Schema**, carrying no data itself. Each has exactly
one **Contract type**.
_Avoid_: spec, model, definition (when meaning the whole Contract)

**Metadata**:
The descriptive and operational half of a **Contract**: title, description, tags,
ownership, provenance and licensing. For CROSS contracts the CROSS team fixes the
entries; see ADR 0002.

**Schema**:
The structural half of a **Contract**: field names, types, constraints and keys,
describing logical content independent of file format. It is a Frictionless Table Schema,
more strictly defined and extended with **Field descriptors**.

**BaseContract**:
The minimal **Contract**, a name plus a **Schema**, for use outside the CROSS platform.
Name it only when the platform boundary matters; "Contract" unqualified means the concept.
_Code_: `BaseContract`

**CrossContract**:
The full CROSS-platform **Contract**: a **BaseContract** plus the CROSS **Metadata**.
_Code_: `CrossContract`

**Field descriptor**:
Semantic information attached to a **Schema** field beyond its type and constraints, such
as its unit.

**Contract type**:
What a **Contract** is for: **ValueVariable**, **Dimension**, **FlexibleDimension**,
**Submission** or **General**. It selects the **Table type** but is not the same thing.

**Table type**:
The structural template a **Schema** follows. Each **Contract type** maps to one table
type, but not one-to-one: **Submission** maps onto the **General** table type.

### The platform and its access layers

**CROSS platform**:
The central server that stores **Contracts** and their data, and validates submitted data
against its contract.
_Avoid_: server, backend, API (when meaning the platform as a whole)

**Client**:
The lower-level access layer to the **CROSS platform**, offering every platform operation,
including managing **Contracts**. The **Reader** and the **Submitter** stand on it.
_Code_: `CrossClient`

**Reader**:
The **Data consumer**'s read-only access layer: name a **Contract** and get its
**Variable** back, with its **Dimensions** resolved, labelled and ready to aggregate.
_Avoid_: Registry
_Code_: `CrossReader`

**Submitter**:
The **Data provider**'s access layer and the write-side mirror of the **Reader**: name a
stored **Submission contract** and hand it a **Bundle** to validate or submit. Unlike
every other `Submission*` term, it is connected to the platform; see ADR 0007.
_Avoid_: submission client (**Client** names the layer beneath), uploader, ingest client
_Code_: `CrossSubmitter`

**Project**:
The owner of submitted data on the **CROSS platform**: a caller writes or deletes data on
behalf of one project, while reads span every project it may read. A **Contract** belongs
to no project, except a **Submission contract**, owned by the project that submits
through it.
_Avoid_: workspace, tenant, organisation, group

### Validation

**Well-formedness**:
A **Schema** satisfying its own structural rules (field types, mandatory fields, dimension
invariants, key definitions), established when a **Contract** is loaded and needing
nothing beyond it.
_Avoid_: validation (unqualified), schema check

**Reference validation**:
A **Contract** checked against the **Contracts** it names: they exist, and the referenced
fields line up, with no data read. For a **Submission contract**, these are the contracts
its **Targets** name.
_Avoid_: foreign key validation (the row-level check inside **Data validation**),
dependency check

**Data validation**:
Tabular data checked against a **Contract**: types, constraints and keys. It needs a
**Contract resolver** only to compare with **Existing values**; see ADR 0005 and ADR 0006.
_Avoid_: schema validation, dataframe validation

**Contract resolver**:
The single supplier of what a **Contract** cannot know alone: the definitions of other
**Contracts**, and the **Existing values** stored under them. The **Client** and the
**CROSS platform** each provide one; see ADR 0005.
_Avoid_: reference source, lookup, repository
_Code_: `ContractResolver`

**Existing values**:
The values already stored that a **Data validation** compares with: the **Contract**'s own
primary keys and the referenced fields of the contracts it points to.
_Avoid_: reference values (overloads **Reference validation**), existing keys

**Check**:
A single named rule applied to data in a **Data validation**, such as unique columns or
values within a given set. It names the rule, not its reason; see ADR 0006.
_Avoid_: task, validator, constraint (a constraint is declared on a field; the check is
derived from it)

**Base check**:
A **Check** performing one operation, such as jointly unique columns, set membership, no
nulls or a foreign key, with no domain meaning of its own.
_Avoid_: primitive check, simple check

**Composite check**:
A **Check** combining base checks and naming what they mean together, such as a valid
primary key. See ADR 0006.
_Avoid_: compound check, aggregate check

**Check description**:
The plain-English sentence a failure report gives for a failed **Check**. See ADR 0015.
_Avoid_: error message (ambiguous with the identifying string and the exception's own
message)

**Derivation**:
Turning a **Schema** into the checks a **Data validation** runs, in one place, taking the
**Existing values** as optional inputs. See ADR 0006.
_Avoid_: assembly, check building

### Roles

**Data provider**:
The party that delivers data conforming to a **Contract** and validates it before
submission.

**Data consumer**:
The party that reads data described by a **Contract**, relying on it for the data's
structure and meaning.

### Naming: name, label, title

**name**:
The unique machine identifier of a **Contract**, a **Schema** field or (as `id`) a
**Member**: stable, used in code and foreign keys, never for display.
_Avoid_: id (except a Member's `id` field), key, slug

**label**:
The display string of a **Member**, used in graphs and tables; only Dimensions have
labels.
_Avoid_: title (for a member), caption

**title**:
The display title of a **Contract** or **Variable** as a whole, never of a **Member**.
_Avoid_: label (for a contract), heading

### Datasets and what they hold

**Variable**:
A measured dataset: observations that reference one or more **Dimensions**, the thing a
**Data consumer** wants.
_Avoid_: indicator, time series, fact, value (when meaning the whole dataset)

**ValueVariable**:
The **Contract type** that declares a **Variable**: a primary key identifying the row,
plus one or more **Measures**. See ADR 0008.

**Measure**:
A field of a **ValueVariable** outside its primary key: the measured, numeric quantity,
meant to be aggregated across **Dimensions**.
_Avoid_: value, metric, observation (an observation is the whole row)

**Qualifier**:
A non-numeric key column of a **ValueVariable** that references no **Dimension**: part of
the row's identity but not an axis, so summing across it is meaningless.
_Avoid_: attribute, tag, descriptor (a **Field descriptor** is a different thing)

**General**:
The fallback **Contract type** for a tabular contract that is neither a **Variable** nor a
**Dimension**, such as a mapping or lookup table. New contracts should name a typed
contract type; see ADR 0008.

### Dimensions

**Dimension**:
A categorical axis a **Variable** is measured against, an anchor of the star schema.
Unqualified, it means the hierarchical form: a strict tree of **Members** across
**Levels** that references only itself; see ADR 0001.
_Avoid_: category, axis, lookup (when meaning a hierarchical Dimension)

**FlexibleDimension**:
The flat form of a **Dimension**: **Members** with no hierarchy, such as scenarios or
model variants, labelled like a Dimension but not aggregatable across.

**Member**:
One entry of a **Dimension**, identified by its **name** and shown by its **label**.
_Avoid_: entry, element, category value

**Level**:
The depth of a **Member** in a hierarchical **Dimension**, 0 at the top; a member at level
N has its parent at level N−1.

**Branch**:
A **Member** of a hierarchical **Dimension** together with all its descendants, at every
**Level** below it.
_Avoid_: subtree, descendants (they exclude the member itself)

**"other" entry**:
The catch-all **Member** each sibling group of a hierarchical **Dimension** carries,
`other` among the roots and `<parent_id>_other` below, so uncategorised data has a home.
See ADR 0001.

**Sum invariant**:
The property of every hierarchical **Dimension** that leaf values sum to the totals at any
mix of levels, with no double-counting and no loss. See ADR 0001 and ADR 0009.

**Aggregation**:
Collapsing a **Variable**'s rows by rolling its **Dimension** members up to a coarser
level, a set of ids, or a custom grouping.

### Release and distribution

**Data Resource**:
A **Contract**'s descriptive metadata plus a **Data specification**, so it ships
self-contained beside its file; a Frictionless resource descriptor.
_Avoid_: file descriptor, dataset (when meaning the bound resource)

**Data specification**:
The file binding a bare **Contract** lacks (`path`, `format`, `encoding`, `profile`),
which turns it into a **Data Resource**. See ADR 0003.

**Data Package**:
A set of **Data Resources** plus package-level metadata, written with their data files as
one zip: the output of the **Release adapter**.

**Release adapter**:
The translation from **Contracts** to a **Data Package**, fetching each resource's data
through the **Reader** as the **Release spec** says. See ADR 0003.
_Avoid_: export, dump, builder

**Release spec**:
The **Build spec** for a release: package metadata plus, per resource, metadata
overrides, a `format` and fetch instructions (which **Variable**, filtered and aggregated
how). It is declarative and needs no platform; see ADR 0012.
_Avoid_: release specification, descriptor (the spec is the recipe, not the output)
_Code_: `CrossDataPackageReleaseSpec`

**Frictionless descriptor**:
A faithful, permissive model of an upstream Frictionless resource or package descriptor,
accepting unknown keys and imposing no CROSS rules. See ADR 0002 and ADR 0003.

### Transformations and build specs

**Transformation**:
A named, parameterised operation on tabular data, such as renaming or dropping columns,
declared rather than coded and applied in order. It knows DataFrames only, not
**Contracts** or **Dimensions**.
_Avoid_: spec, block (those name a **Build spec**)

**Build spec**:
A declarative YAML description of an artifact to assemble from platform data: which
**Variables** to load and how to shape each, as in the **Release spec**.
_Avoid_: spec (unqualified, ambiguous with **Data specification**)

### Submission and extraction

**Bundle**:
The single file a **Data provider** delivers, carrying rows for many datasets at once. A
**Submission contract** describes it and says how to split it.
_Avoid_: submission file, upload

**Submission contract**:
A **Contract** of type Submission describing a **Bundle**, together with the **Extraction
instructions** for splitting it. Its **Schema** describes the bundle itself and declares
no keys; see ADR 0004.
_Avoid_: extractor (the executor is the **Submission handler**), submission spec

**Extraction instructions**:
The declarative half of a **Submission contract**: a **Routing column**, reusable
**Transformation profiles**, and one **Target** per dataset to extract. They name their
target **Contracts** and never resolve them; see ADR 0004.
_Avoid_: extractor, mapping, rules

**Transformation profile**:
A named list of **Transformations**, defined once in **Extraction instructions** and
shared by several **Targets**, which run their own transformations after it. See ADR 0004.
_Avoid_: template, base, mixin (each implies composition, which is absent)

**Target**:
One entry in **Extraction instructions**, identified by its **name**: which rows to take
from the **Bundle**, the **Transformations** to apply to them, and the **Contract** the
result is validated against. See ADR 0004.
_Avoid_: output, destination, extractor

**Routing column**:
The **Bundle** column, conventionally `variable`, whose value selects a **Target** that
states no filters of its own. See ADR 0004.
_Avoid_: discriminator (reserved for the type tags of the pydantic unions), variable
column

**Replace key**:
The columns of a **Submission contract**'s target data whose values identify the slice a
resubmission replaces, or all of it. See ADR 0011.
_Code_: `replace_key`

**Excel layout**:
The part of a **Submission contract** that says which sheets of an Excel **Bundle** to
read and which of them are laid out wide. See ADR 0010.
_Avoid_: Excel processor, Excel specs
_Code_: `ExcelProcessor`

**Unclaimed rows**:
The rows of a **Bundle** that no **Target**'s filters match, so extraction would silently
drop them: a property of the bundle, not of any one target. See ADR 0011.
_Avoid_: leftover, unpacked, orphan rows, unrouted, uncovered

**Submission handler**:
The offline executor of a **Submission contract** on a **Bundle**: it extracts and checks
each **Target**, reports **Unclaimed rows** and runs the **Submission validation**. See
ADR 0011.
_Avoid_: extractor, processor, pipeline
_Code_: `SubmissionHandler`

**Submission validation**:
The check of a delivered **Bundle**: the bundle against the **Submission contract**'s own
**Schema**, its **Unclaimed rows**, and each extracted **Target** against the **Contract**
it names. The first two steps are the **Bundle validation**, which also runs on its own.
See ADR 0011.
_Avoid_: bundle validation for the whole (it names only the first two steps), submission
check

**Bundle validation**:
The first two steps of the **Submission validation**: the **Bundle** against the
**Submission contract**'s own **Schema**, then its **Unclaimed rows**. It needs no
**Contract resolver**, as a submission contract declares no keys to compare against
stored values. See ADR 0011.
_Code_: `SubmissionHandler.validate_bundle`

## Flagged ambiguities

- The **Reader**'s `use_titles` swaps in **labels**, not **titles**; conceptually it is
  `use_labels`.
- The three validations have no distinct names in code: **Well-formedness**, **Reference
  validation** and **Data validation** appear under different method names at several
  layers.
- Rows claimed by more than one **Target** are legal; whether they need a rule and a name
  of their own is open.
