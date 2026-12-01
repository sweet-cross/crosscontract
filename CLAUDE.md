# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository profile

- `PROJECT_NAME`: `crosscontract`
- `PACKAGE_DIR`: `src/crosscontract`
- `TEST_DIR`: `src/tests`
- `CONTEXT_FOLDER`: `.ai-context` — the folder holding AI working context (plans, work packages, glossary, ADRs). Skills read this entry, so keep it.
- Dependency groups: `test`, `dev` (includes `test`), `docs`

## Where to look

Each kind of fact has one home. Put it there, and don't restate it elsewhere:

| Fact | Home |
| --- | --- |
| What a domain term means | `.ai-context/GLOSSARY.md` |
| A decision and why it was made | `.ai-context/adrs/` |
| What code does: arguments, defaults, errors | docstrings (rendered as the API reference) |
| Where things live, and the rules for changing them | this file |

- **Before naming** a new domain concept, model, or field, read the glossary and use its terms.
- **Before proposing or making an architectural change**, check the ADRs. If the change
  conflicts with an accepted ADR, say so and ask; don't silently deviate.
- **Python and test conventions** are in `.claude/rules/python.md` and
  `.claude/rules/tests.md`; they load automatically when you work on matching files.

Glossary and ADRs are durable documents.

## Project overview

`crosscontract` is a Python library for data contracts on the CROSS data platform. Data
providers use it to validate and submit data bundles; data consumers use it to read
variables and build Frictionless data packages. It is distributed on PyPI, with its
documentation on GitHub Pages.

## Commands and workflow

The project is managed with **uv**. Never suggest `pip`.

```bash
uv sync --group dev                                    # install dependencies
uv run pytest src/tests/path/test_file.py::test_name   # run a single test
uv run ruff check src/ && uv run ruff format src/      # lint and format
uv run mypy src/crosscontract/                         # type-check
uv run --group docs mkdocs build --strict              # build the docs
```

**Add a dependency:**
```bash
uv add <package>                  # runtime dependency
uv add --group test <package>     # test-only (the dev group includes test)
uv add --group dev <package>      # development-only
uv add --group docs <package>     # documentation
```

Branch off `dev` and open PRs into `dev`; the PR title must be a conventional commit,
because it becomes the squash commit that versioning reads. Branching, releases and the
`make` shortcuts are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Working rules

### Do not run broad validation automatically

You may run specific tests by node ID: the tests you wrote or changed, or the ones a
task names. Run them with `uv run pytest <node IDs>`.

**Ask first** before anything broader: the full suite or a whole test file, linting,
formatting (it changes files), type-checking, coverage, pre-commit, `make` targets
(`ruff`, `mypy`, `coverage`, `pre-commit`, `make`, ...). Skip asking only when the user
has explicitly asked for it or granted permission in the current exchange. Permission
is per request and does not carry over to the next one.

### Implement only what was asked, as simply as possible

When handed a scoped change, implement **exactly** that change and nothing adjacent.
Acceptance criteria in a task or plan file you happened to read (including anything in
`.ai-context`), and findings from your own earlier review, are **not** authorization:
they stay open until handed over separately. State the requested change in one line
before editing, and let only that line justify each edit; everything else you noticed
goes in the reply as a note, never into the code. If a fix seems to require adjacent
work, say so and ask rather than bundling it in.

Prefer the simplest implementation that satisfies the request. Do not add helper
functions, module constants, curated error messages, or defensive branches unless the
change cannot be expressed without them — a one-line change should land as a one-line
change. The house style is deliberately plain: pure function plus thin pydantic model,
`apply()` a single delegating call. Match the existing style. If you think an
abstraction is warranted, propose it and let the user decide.

### Durable documents never reference working documents

`.ai-context` holds both working documents (plans, work packages in
`.ai-context/wps/` — deleted once the work ships or is dropped; git history is the
archive) and durable ones: the glossary, the ADRs, and `.ai-context/additional_info/`
(the vendored Frictionless JSON Schemas, the reference the schema layer must stay
compatible with), which must not be deleted. Code,
docstrings, comments, committed documentation, and durable documents must never
reference working documents: no plan or work-package file names, task numbers ("task 07"),
work-package labels, or phrases like "the Step 3 draft". Once the working document
is deleted, such references dangle. Describe the superseded design or the rule itself
instead. If it is unclear whether a document in `.ai-context` is durable, ask.

## Architecture

### Packages

| Package | Holds | ADRs |
| --- | --- | --- |
| `contracts/` | The declarative layer: the contract classes (`BaseContract`, `CrossContract`, `SubmissionContract`), the schema with its fields, adapters (pandera, pydantic) and validation checks, and the specs that name contracts — `submission/` (extraction), `release/`, `fetching/`, `readers/` (Excel layout) | 0001, 0002, 0004, 0006, 0008, 0009, 0010, 0012, 0014 |
| `_standards/frictionless/` | Internal, permissive mirror of the upstream Frictionless models; no CROSS logic | 0003 |
| `transformations/` | Self-running DataFrame operations, each a thin model whose `apply` delegates to a pure function | |
| `crossclient/` | The HTTP transport: `CrossClient`, with `client.contracts` and `client.submissions` and their per-item resources | 0005 |
| `handlers/` | Offline execution of the specs: the file readers and `SubmissionHandler` | 0011 |
| `exceptions/` | Every exception class of the package | |
| `services/` | The high-level entry points: `reader/` (`CrossReader`), `submitter/` (`CrossSubmitter`), `package_creator/` (`create_data_package`) | 0003, 0007, 0013 |
| `_helpers/` | Internal, dependency-free helpers | |

The root `crosscontract/__init__.py` exposes only `CrossClient`, `CrossReader`,
`CrossRegistry`, `CrossSubmitter`, `CrossContract` and `SubmissionContract`; everything
else is imported from its subpackage, and each `services/` subpackage exports only its
own names. `_standards/` and `_helpers/` are not re-exported. `CrossRegistry` is the
former name of `CrossReader`, kept as a plain subclass; code inside the package uses
`CrossReader` only.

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
- **No output from the library.** The one `print` is `CrossSubmitter`'s opt-in
  `verbose` progress; `crossclient/` only logs.
- **List requests send no `limit`.** The platform pages list endpoints, and a request
  without `limit` returns every item.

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
