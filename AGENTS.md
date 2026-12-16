# AGENTS.md

Guidance for coding agents working in this repository.

## Repository profile

- `CONTEXT_FOLDER`: `.ai-context`: AI working context (plans, work packages,
  glossary, ADRs). Skills read this entry.

## Where to look

- **Before naming** a new domain concept, model or field, read
  `.ai-context/GLOSSARY.md`, if it exists, and use its terms.
- **Before an architectural change**, check the ADRs in `.ai-context/adrs/`, if
  any. If the change conflicts with an accepted ADR, say so and ask.
- **When a change makes an ADR, the glossary or this file untrue**, update it in the
  same change. Search all three for the concept.
- **Python and test conventions** are in `.agents/rules/python.md` (`.py` files) and
  `.agents/rules/tests.md` (test files, `conftest.py`). Read the matching one before
  you edit such a file, unless your tool has already loaded it.
- **Before changing the Frictionless mirror** (`_standards/frictionless/`) or anything
  that claims Frictionless compliance, check the upstream JSON Schemas in
  `.ai-context/additional_info/` (Table Schema, Data Resource, Tabular Data Resource,
  Data Package).

**One fact, one home:** what a term means lives in the glossary, what was decided and
why in an ADR, what code does in its docstrings, a rule a linter enforces in the
linter's configuration, and how to work in the code in this file. Elsewhere, point to
the home instead of restating it.

## Project overview

`crosscontract` is a Python library for data contracts on the CROSS data platform. Data
providers use it to validate and submit data bundles; data consumers use it to read
variables and build Frictionless data packages. It is distributed on PyPI, with its
documentation on GitHub Pages.

## Commands

You may run these without asking, as a subagent too, with exactly these flags:

```bash
uv run pytest -q --no-header --tb=short --disable-warnings <node IDs>   # tests you wrote or changed, or the ones a task names
uv run ruff check --output-format concise <files you changed>           # lint
uv run ruff check --fix --output-format concise <files you changed>     # lint, fixing what ruff can
uv run ruff format <files you changed>                                  # formatting
```

Run them directly, not through `make` or `pre-commit`. "Files you changed" means the
files you created or edited for the current request. Ask before running anything
else, such as the full test suite or these commands on other files; a subagent
reports it as still to do. Permission the user gives covers only their current
request.

### Dependencies

Don't install, add, remove or upgrade dependencies, and never use `pip`: `uv run`
syncs the environment by itself. If a change needs a new dependency, say which and why.

## Working rules

- **Commit only when asked**, and only what was asked; never as a subagent. Don't
  stage before that, unless a command you were asked to run needs it; then say what
  you staged.
- **Branch off `dev` and open PRs into `dev`.** The PR title must be a conventional
  commit, because it becomes the squash commit that versioning reads.
- **Implement exactly the requested change**, nothing adjacent. Acceptance criteria in
  a plan or task file (including `.ai-context`) and findings from your own
  earlier review are not authorization. State the change in one line before editing;
  anything else you notice goes in the reply, not the code. If the change needs
  adjacent work, ask.
- **Keep it simple.** Add no helper functions, module constants, curated error messages
  or defensive branches unless the change can't be expressed without them: a one-line
  change lands as one line. The house style is deliberately plain: pure function plus
  thin pydantic model, `apply()` a single delegating call. Match the existing style;
  propose an abstraction instead of adding it.
- **Nothing committed names a working document.** Plans and work packages
  (`.ai-context/wps/`) are deleted once the work ships; the glossary and the
  ADRs stay. Code, docs and durable documents never name a plan, work package or task
  ("WP5", "task 07"): describe the rule or design itself.

## Architecture

### Packages

| Package | Holds | ADRs |
| --- | --- | --- |
| `contracts/` | The declarative layer: the contract classes (`BaseContract`, `CrossContract`, `SubmissionContract`), the schema with its fields, adapters (pandera, pydantic) and validation checks, and the specs that name contracts — `submission/` (extraction), `release/`, `fetching/`, `readers/` (Excel layout) | 0001, 0002, 0004, 0006, 0008, 0009, 0010, 0012, 0014 |
| `_standards/frictionless/` | Internal, permissive mirror of the upstream Frictionless models; no CROSS logic | 0003 |
| `transformations/` | Self-running DataFrame operations, each a thin model whose `apply` delegates to a pure function | |
| `crossclient/` | The HTTP transport: `CrossClient`, with `client.contracts` and `client.submissions` and their per-item resources | 0005 |
| `handlers/` | Offline execution of the specs: the file readers and `SubmissionHandler` | 0011 |
| `exceptions/` | Every exception class of the package | 0011, 0015 |
| `services/` | The high-level entry points: `reader/` (`CrossReader`), `submitter/` (`CrossSubmitter`), `package_creator/` (`create_data_package`) | 0003, 0007, 0013 |
| `_helpers/` | Internal, dependency-free helpers | |

The root `crosscontract/__init__.py` exposes only `CrossClient`, `CrossReader`,
`CrossRegistry`, `CrossSubmitter`, `CrossContract` and `SubmissionContract`; everything
else is imported from its subpackage, and each `services/` subpackage exports only its
own names (ADR 0013). `_standards/` and `_helpers/` are not re-exported. `CrossRegistry`
is the former name of `CrossReader`, kept as a plain subclass; code inside the package
uses `CrossReader` only.

### Import graph

The import graph runs one way — `constants`, `exceptions` ← `transformations` ← `contracts` ← `handlers` ← `crossclient` ← `services`. Inside `services/`, `package_creator/` imports `reader/`.

- Never import `services/` from any other package (only the root `__init__.py` re-exports it), never import `crossclient/` from `handlers/`, and never import any other package from `exceptions/`.
- Code inside the package never imports from the root `crosscontract/__init__.py`.
- Exceptions are imported only from `crosscontract.exceptions`.
- Sibling modules import the Frictionless models from `crosscontract._standards.frictionless`.
- `handlers/` reaches the platform only through the `ContractResolver` protocol.

### Design rules

- **Contract type ≠ table type.** `contract_type` selects the schema's `table_type`
  through `CONTRACT_TYPE_TO_TABLE_TYPE`; the mapping is not the identity (see **Table
  type** in the glossary). Never compare the two strings, and never add an empty schema
  class to give a contract type a target.
- **Checks come from one place.** `PanderaAdapter._derive_checks` is the only place a
  schema becomes checks; callers pass existing values, never checks (ADR 0006).
- **Adapters are stateless class methods**: call `Adapter.convert_schema(schema, ...)`
  without instantiating.
- **Only the empty cell is missing.** The CSV and Excel readers use `NA_VALUES` from
  `handlers/readers/constants.py`, so text such as `"NA"` stays a string.
- **No output from the library** (`python.md`, *Logging*): the one `print` is
  `CrossSubmitter`'s opt-in `verbose` progress.
- **List requests send no `limit`.** The platform pages list endpoints, and a request
  without `limit` returns every item; list reads go through `CrossClient.get_items`.

### Naming pitfalls

- **Two `name` patterns**: `CONTRACT_NAME_PATTERN` (in `constants.py`) is the strict
  contract/field identifier, without `/`; `FRICTIONLESS_NAME_PATTERN` (in
  `_standards/frictionless/metadata.py`) is the looser resource/package identifier that
  permits `/`.
- **Two `TableSchema` classes**: the permissive one in `crosscontract._standards.frictionless.table_schema`
  and the strict contract one in `contracts/schema/`; disambiguate by module.
- **Two `submission` packages**: `crosscontract.contracts.submission` (the specs) and
  `crosscontract.crossclient.services.submission` (the HTTP transport). Name the full path.
- **Two `services` packages**: `crosscontract.crossclient.services` (the transport,
  reached as `client.contracts` / `client.submissions`) and `crosscontract.services`
  (the entry points). Name the full path.

## Workflow reminders

- **Root exports change** (`crosscontract.__all__`) → update `src/tests/test_exports.py`, which pins the exact set of root exports.
- **A module is moved or renamed** → update its `::: crosscontract.…` line in `docs/reference/*.md`; the API reference pages name module paths directly.
- **The public API changes** → check the user guide pages in `docs/` and the tutorial notebooks in `notebooks/`; `scripts/copy_notebooks_to_docs.py` copies the notebooks into the docs site.
- **A new check is added** → make the string it reports identify it and carry its values, and add a rule for that string to `describe_check` in `exceptions/check_descriptions.py`, with a test; a check without a rule reaches users as its raw string. For a `pa.Check` in a field convertor, that string is its `name`, in pandera's `name(args)` form (a bare lambda reports as `<lambda>`). For a check class in `contracts/schema/validation/checks/`, it is the `failure_message()`, in the `Columns '<cols>' in check '<label>' …` form; the class's `name` field is the discriminator and is not reported.
- **The check message format changes** → change the checks' `failure_message()`, `CHECK_COLUMNS_PATTERN` in `exceptions/schema_exceptions.py` and `describe_check` together; both readers parse that format.

## Temporary rules

Rules that hold only while some work runs. Each names its end condition and issue;
remove it in the work's last change.

<!-- init-repo-for-agents template: 969d8ee -->
