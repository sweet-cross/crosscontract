# CHANGELOG

## v0.49.0 (2026-12-17)

### Features


- **deprecate CrossReader.add_variable in favour of get_variable(refresh=...)** ([`2f6952a`](https://github.com/sweet-cross/crosscontract/commit/2f6952afe77ae1a36323412f0a6f25856014c69b))

  ## Summary `CrossReader` had two public ways to load a variable. `add_variable(name)` raised a `ValueError` on a second load unless `overwrite=True` was given. `get_variable(name)`, behind `reader.x` and `reader[name]`, returns a variable that is already loaded. This PR makes `get_variable` the only public way to load a variable. `add_variable` now emits a `FutureWarning`. `get_variable` gains a keyword-only `refresh=True`, which replaces `overwrite=True` one for one and gives long-running consumers a public way to fetch a contract definition again. Closes #187.

  ## Changes
  - **Private loader:** `CrossReader._add_variable(name)` is a plain loader. It always fetches the contract and stores the variable under `name`, replacing any variable already there. It reuses dimensions that are already loaded. `get_variable` and the foreign-key walk call it directly, so loading a variable or its dimensions raises no warning.
  - **Deprecated `add_variable(name, overwrite=False)`:** each call emits one `FutureWarning`. The method then applies its old rules and delegates to the private loader. The rules: a dimension can't be overwritten, and a variable that is already loaded needs `overwrite=True`; both raise `ValueError`. These checks live only in the deprecated method, so they go away when it is removed.
  - The message names the replacements (`get_variable(name)` or `reader[name]`, and `get_variable(name, refresh=True)` in place of `overwrite=True`) and names no version.
  - It uses `FutureWarning` rather than `DeprecationWarning`, as the `CrossRegistry` alias does, so the warning shows in notebooks.
  - **`get_variable(name, *, refresh=False)`:** with `refresh=True`, a loaded data variable is fetched again and the reader returns a new variable object. The dimensions it references are not reloaded; the new variable gets the same dimension objects. On a variable that isn't loaded yet, `refresh=True` simply loads it. `refresh` is keyword-only, so `get_variable("gdp", True)` is rejected.
  - **Dimensions still can't be refreshed.** `refresh=True` on a loaded dimension raises a `ValueError`. The check happens before the `try`, so the error isn't turned into the misleading "Could not load variable" `KeyError`.
  - **Docs:** in `docs/reader/index.md`, the `add_variable` paragraph is replaced by one on `get_variable`, `refresh=True` and its limits.

  ## Testing
  - `src/tests/services/reader/test_reader.py`:
  - `TestAddVariable` and `TestGetVariable` were merged into `TestLoadVariable`. These tests and the `__dir__` test now call `get_variable`.
  - The test that a second load raises an error became a test that the loaded variable is returned without a second fetch.
  - New test: `get_variable`, attribute access, item access and the foreign-key walk raise no `FutureWarning`.
    - New `TestRefreshVariable` covers four cases:
      - a data variable is fetched again and a new object is returned;
  - refreshing a data variable with a foreign key fetches only that variable and keeps the same dimension object;
      - a variable not yet loaded is simply loaded;
      - a dimension raises `ValueError`.
    - New `TestAddVariableDeprecated`:
      - one `FutureWarning`, and the variable is loaded;
      - `overwrite=True` replaces a loaded data variable;
  - a parametrized test for the two `ValueError`s (already loaded without `overwrite`, and a dimension). These are the only calls to `add_variable` in the tests.
  - At the head commit: `uv run pytest src/tests/services/reader/test_reader.py` gives 31 passed. Ruff check and format are clean on the changed Python files, and the pre-commit hooks passed on every commit.
  - At `1a78253`, before the last commit, the author ran the full suite, the coverage report and mypy, and all passed. They have not been re-run since `refresh` became keyword-only and the refresh test was added.

  ## Notes for reviewer
  - **Refresh is shallow:** `refresh=True` replaces the entry in the reader. A reference held to the old variable keeps the old contract and data. The referenced dimensions are not reloaded, because data variables hold them through `add_dimension` and replacing them would leave those references stale. Refreshing dimensions, and caching in general, is a separate question outside this PR.
  - **Partly wired variable after a failed refresh:** this predates the PR, but `refresh=True` makes it more likely to matter. `_add_variable` stores the new variable before it resolves its foreign keys. If a refreshed contract references a dimension that fails to load, the old variable has already been replaced by one that is only partly wired. This is left for a follow-up.
  - **The deprecated method behaves as before:** `add_variable` warns first, so a call that then raises `ValueError` still warns.
  - **Caller outside this repository:** `cross2025_dashboard_draft/main_app.py` still calls `add_variable` and will see the warning.

  <!-- described-head: ce893b9022e6b57f05ca773f715539bc844af9b1 -->


### Continuous integration


- **version on main and enforce typing and coverage** ([`6b5cff4`](https://github.com/sweet-cross/crosscontract/commit/6b5cff427ae89207fbf253ca1843091f590dddfb))

  ## Summary Closes the CI part of #186 and implements its versioning decision. Until now, python-semantic-release (PSR) cut a version on every push to `dev`, while only `main` published to PyPI, and it published whichever release GitHub called "latest". As a result, GitHub and PyPI disagreed, some versions never reached PyPI, and `main` could publish a tag it did not contain. Versions are now cut on `main` only: one release PR produces exactly one version, tag, GitHub release and PyPI upload. CI also gains a required mypy job and a 98% coverage floor.

  ## Changes
  - **Versioning on `main`.**
  - `[tool.semantic_release.branches.main]` now matches `main` instead of `dev`.
  - `release_main_branch.yml` runs tests, then `versioning.yml`, then publish and docs, but only if PSR released something. Both use the tag PSR just created; the `gh release view` lookup of the "latest" release is gone.
  - PSR's own version commit carries `[skip release]`, so its push to `main` does not start another run.
  - A manual run now requires a `version` input and publishes that existing tag, skipping tests and versioning.
  - **`dev` is unversioned.**
  - `release_dev_branch.yml` is removed. PRs into `dev` are still tested by `check_pr.yml`.
  - The version commits stay on `main`, with no merge back into `dev`, so the version in `pyproject.toml` on `dev` is not the released one. Release PRs still merge cleanly as long as `dev` doesn't edit the version lines or the lines right next to them, such as `description` under `version` in `pyproject.toml`.
  - **Type check.** `test_and_coverage.yml` has a new `Type check` job that runs `uv run mypy src/crosscontract`.
  - **Coverage floor.**
    - `fail_under = 98` in `[tool.coverage.report]`.
  - A new `Check coverage threshold` step enforces it on Python 3.13 only.
  - The per-version coverage summary runs with `--fail-under=0`, so it reports without failing.
  - **Comments and docs.**
  - The stale "fast-forward" comments are corrected in `release_main_branch.yml`, `check_pr_main.yml` and `check_pr.yml`, and the `test_and_coverage.yml` header now lists what the workflow runs.
  - `CONTRIBUTING.md` and `docs/contributing.md` describe the new flow, including why release PRs into `main` must be merge commits.

  ## Testing
  - Pre-commit hooks (`check-yaml`, `trailing-whitespace`) passed on both commits.
  - Nothing else has run. The `Type check` job and the coverage step first run on this PR's CI. The versioning workflow can only be tested by the next release PR into `main`.

  ## Notes for reviewer
  - **Settings this change depends on.** These are listed in a comment on #186 and must be made by hand in the rulesets.
  - **Before the next release PR into `main`:** in the "Main branch protection" ruleset, give the GitHub App a bypass, so PSR can push the version commit. Without it, the first release fails and nothing is published.
  - **Already in place:** "Main branch protection" allows merge commits only. That matters now, because a squashed release PR would leave PSR a single non-conventional `Release: …` commit, so it would make no release and nothing would fail.
  - **After this PR's CI has run:** add `Test (Python 3.14)`, `Test (Python 3.15)` and `Type check` as required checks on both rulesets.
  - **Job conditions in `release_main_branch.yml`.** `publish` and `deploy_docs` use `always()`, so a manual run, where tests and versioning are skipped, still reaches them. On a push, they are gated on `needs.versioning.outputs.released == 'true'`.
  - **First release.** The first release after this change starts from `v0.48.0`, which is reachable from `main`. If it contains only `ci:` commits, no version is created and nothing is published.

  <!-- described-head: 6ca23e63800dc9588aa86351487541632e992bc9 -->



## v0.48.0 (2026-12-17)

### Features


- **keep whole branches of a hierarchical dimension in get_data and release specs** ([`df1dcc2`](https://github.com/sweet-cross/crosscontract/commit/df1dcc234fd253dfc49e0858e06b0f53b06660e0))

  ## Summary Closes #175. Until now, `get_data(filters=...)` could only match exact values, so keeping everything under a parent such as `thermal` meant listing all of its descendants by hand. This branch adds a `branches` argument to `CrossDataVariable.get_data`. It keeps each listed member together with every member below it, at any depth. The same option is added to the release spec's `FetchSpec`, so the issue's YAML case also works in a release. On the way, the checks for a hierarchical dimension are moved into one helper, which the aggregation code now uses too.

  ## Changes
  - **`CrossDataVariable.get_data(branches=...)`**:
  - **Shape:** `dict[str, list[Any]]` keyed by column. It is added as the last parameter, so existing positional calls keep working.
  - **What it keeps:** each listed member and its whole branch, through `CrossDimension.get_ancestor_map_by_ids`. The member's own rows are kept too.
  - **Combining:** several branches in one column keep all of them. Branches on several columns, and `filters`, must all match.
    - **Order:** branches apply after `filters` and before `aggregation`.
  - **Errors:** `KeyError` for a column without an attached dimension, `TypeError` for a `FlexibleDimension`, `ValueError` for a listed member that is not in the dimension.
  - **One check for hierarchical dimensions**:
  - **New private helper `_get_hierarchical_dimension(col)`:** returns the column's `CrossDimension`, and raises the `KeyError` and `TypeError` above.
  - **Mappings inlined:** `_get_level_mapping` and `_get_ids_mapping` are removed. `_get_aggregation_mapping` now calls the helper and `ancestor_maps` / `get_ancestor_map_by_ids` directly, with a comment on each branch. This also removes two uncovered defensive branches.
  - **`level` paths merged:** the `{"level": N}` and `{"level": N, "keep": [...]}` forms share one path. Without `keep`, the targets are the level's members, which gives the same mapping as before. The `FetchSpec.get_data_kwargs` docstring no longer claims a separate level branch.
  - **Error message:** a level or ID aggregation on a flexible dimension now raises the helper's `TypeError` ("Column 'x' references a CrossFlexibleDimension, which has no hierarchy.") instead of separate "Level-based" / "ID-based" messages. The exception type is unchanged.
  - **`FetchSpec.branches`**: declared like `filters`. `get_data_kwargs` now returns `{"filters", "branches", "aggregation"}`, with an empty value becoming `None`. The release adapter (`package_creator/_resolve_resource.py`) splats these into `get_data`, so it picks up `branches` without changes. The spec stays declarative and does no platform check.
  - **Docs**:
  - The `get_data` docstring describes `branches` with the example `thermal → gas → gas_ccgt`, and its `Raises` section covers the new errors.
  - `docs/reader/index.md` lists `branches` in the order of operations and gets a "Keeping branches of a dimension" section.
  - `docs/release/index.md` mentions `branches` next to `filters` and `aggregation`, with a commented-out example in the spec YAML.
  - `notebooks/reader_tutorial.ipynb` adds `branches` to the `get_data` overview and a "Keeping branches" section, whose cell was run and has stored output.
  - **Glossary**: new term **Branch**: a member of a hierarchical dimension together with all its descendants.

  ## Testing
  - **New `TestGetDataWithBranches` (10 tests)**, on a variable with the region dimension attached to two columns:
    - each branch keeps every level below the member;
  - several branches in one column keep each row once, even when they overlap;
  - branches on several columns, and branches with `filters` on the same or another column, must all match;
    - branches apply before aggregation;
    - empty `branches` change nothing;
    - the `KeyError`, `ValueError` and `TypeError` cases.
  - **Flexible-dimension tests**: the test data and the `variable_with_flex_dim` fixture moved to module level so the branch tests can share them. The two aggregation tests now match `"currency"` instead of the old "Level-based" / "ID-based" messages, and have a return annotation and a docstring. The docstring of `test_keep_equivalent_to_plain_level` no longer refers to the removed level branch.
  - **`FetchSpec`**: new `test_branches_pass_through_beside_filters`. The exact-dict assertions in `test_fetch_spec.py` and the exact-call assertion in `test_resolve_resource.py` now include `branches=None`.
  - **Runs**:
  - On the final code: all of `test_data_variable.py` and `src/tests/contracts/fetching/` (69 tests) passed, and ruff check and format are clean on the changed files.
  - `test_resolve_resource.py`'s changed test passed; the code it covers hasn't changed since.
  - Full pytest suite and mypy: run by the author on the code before the last commit, reported green. The last commit changes only docstrings, test annotations and notebook outputs.

  ## Notes for reviewer
  - **An unknown branch member raises a `ValueError`**, whereas an unknown `filters` value silently returns an empty frame. This difference is on purpose: a branch ID must be a member of the dimension, and a typo, for example in a release spec, would otherwise look like "no data".
  - **`branches` was chosen over a dict form inside `filters`**, so that `filters` (in `get_data` and in `FetchSpec`) keeps its plain `dict[str, list[Any]]` type and its exact-value meaning.
  - **The merged `level` path relies on the strict tree (ADR 0001):** every member below level N has an ancestor at level N. The existing test that compares `{"level": N, "keep": []}` with `N` covers the equivalence.
  - **The work packages are added and removed within the branch**, so `.ai-context/wps/` has no net change; only the glossary entry stays.

  <!-- described-head: b890910f523488e83ebe80ff98cce520832b0e86 -->

  ---------

  Co-authored-by: Claude <noreply@anthropic.com>



## v0.47.0 (2026-12-17)

### Features


- **remove construction-time filters from CrossDataVariable** ([`0dedf5d`](https://github.com/sweet-cross/crosscontract/commit/0dedf5d1941d862a8e00352416fc16151777ebc2))

  ## Summary Removes the deprecated construction-time `filters` argument from `CrossDataVariable` and `CrossReader.add_variable`, so `get_data(filters=...)` is the only way to filter in the reader. The old argument was applied server-side and kept in the cached data, so it silently narrowed every later `get_data` call. That includes aggregations, whose totals then looked complete but covered only the filtered rows. Closes #77. The usage check that #77 required has been done: crossplots, the last first-party caller, pins crosscontract 0.43.0 in its lock file and has already moved to `get_data(filters=...)` on its fix branch.

  ## Changes
  - `CrossDataVariable`: removed `filters` from `__init__` and `from_client`, and dropped `self._filters` and its `FutureWarning`. Removed the `_fetch_data` override, so the base class's unfiltered fetch is used. `__repr__` now shows only the name: `CrossDataVariable(name=...)`.
  - `CrossReader.add_variable`: removed the `filters` parameter, the warning raised for dimension contracts, and the pass-through to `CrossDataVariable`.
  - `notebooks/reader_tutorial.ipynb`: the stored cell output now shows the new repr, without `filters=None`. This notebook is copied into the docs.
  - Tests: deleted the tests for the old argument and its warnings. Rewrote the `repr` and `from_client` tests.
  - Test consolidation in `test_data_variable.py` and `test_reader.py` (92 → 73 cases):
  - removed the direct tests of private helpers (`_get_filter_mask`, `_aggregate`, `_relabel_column_with_title`) only where they repeat what the `get_data` tests already assert; helper tests with no `get_data` counterpart stay (`TestGetFilterMask`, `TestAggregate::test_does_not_mutate_input`, `TestAggregate::test_custom_value_col`)
    - removed `get_data` aggregation tests that repeated the mapping tests
  - merged the level and level/keep mapping tests into parametrized tests
  - moved the keep tests that were misplaced in `TestAggregationOnFlexibleDimension`
    - removed `TestInit::test_with_client` from `test_reader.py`
  - kept `TestRelabelColumnWithTitle::test_non_fk_column_unchanged`, the only test that reaches the branch for a column without a dimension; `get_data` never passes such a column

  ## Testing
  - `uv run pytest` on `src/tests/services/reader/test_data_variable.py` and `src/tests/services/reader/test_reader.py` at this head: 73 passed.
  - `ruff check` and `ruff format` are clean on the changed Python files. The pre-commit hooks passed on the second commit.
  - The full suite was not run.

  ## Notes for reviewer
  - **Breaking change:** passing `filters` to `CrossDataVariable(...)`, `CrossDataVariable.from_client(...)` or `CrossReader.add_variable(...)` now raises `TypeError`. With `major_on_zero = false` this ships as a minor bump. The one known external caller that breaks is `cross2025_dashboard_draft`, which passes the filters as keyword arguments to `add_variable`.
  - `CrossDataVariable.from_client` now does the same as the base-class method. It was kept for its docstring note that no dimensions are attached.
  - The notebook output was edited by hand, not produced by re-running the notebook.
  - Deprecating `add_variable` itself in favour of `get_variable` is a separate task, tracked in #187.

  <!-- described-head: 0bfedfe17db2c2d7de3e0e63a0260ad677fe4c7e -->



## v0.46.0 (2026-12-17)

### Features


- **deprecate CrossRegistry in favour of CrossReader** ([`bc89815`](https://github.com/sweet-cross/crosscontract/commit/bc89815d18c0b3fa75aafa0eda52cf6f12cd9387))

  ## Summary `CrossRegistry` is the former name of `CrossReader`. Until now it was a plain subclass that still worked without any warning. Building it now raises a `FutureWarning` that names `CrossReader`, so users switch before the old name is removed. The tests, docs pages and the reader tutorial now use the reader name throughout. Closes #132.

  ## Changes
  - **Deprecation:** `CrossRegistry.__init__` (`services/reader/reader.py`) takes the same arguments as `CrossReader`. It emits a `FutureWarning` with `stacklevel=2`, then calls `super().__init__`.
  - It is a `FutureWarning` rather than a `DeprecationWarning` because Python hides `DeprecationWarning` unless it is raised in `__main__`. A user who builds `CrossRegistry` inside their own module would never see it.
  - The warning is raised before the credentials check, so a call that then fails with `ValueError` still shows it.
  - `CrossRegistry` is still exported from the root and is still a `CrossReader`.
  - Its class docstring, which the API reference page shows, now says it is deprecated and warns.
  - **Tests:** `test_registry.py` is renamed to `test_reader.py` and builds `CrossReader` only.
  - `test_registry_warns_and_is_a_reader` is the only place that still builds `CrossRegistry`. It checks for exactly one `FutureWarning` naming `CrossReader`, and that the object is still a `CrossReader`.
  - The file went from 36 to 30 test cases. Cut were duplicate and pass-through tests: the check that `get_contract_overview()` without a filter equals the `contract_overview` property, already-loaded access through `__getitem__` and `__getattr__`, `hasattr`, and one of two missing-credentials tests.
  - Parametrized: dimension wrapping by contract type, overview filtering by one type or several, and FK dimension resolution for a rigid and a flexible dimension. The flexible case replaces `test_flexible_dimension_fk_resolved` and now also checks that the attached dimension is the one loaded into the reader. The two `dir` tests are merged into one.
  - Shared setup: `mock_client` builds its resources with the `make_contract_resource` fixture from `conftest.py`. The contracts for the composite-FK, self-referencing-FK and non-dimension-FK tests are now in `_contract_catalog`, so those tests use the `reader` fixture instead of their own lookup functions. The overview tests moved to a new `TestContractOverview` class.
  - **Docs:** the reader docs no longer say "registry" anywhere.
  - Renamed `docs/registry/index.md` → `docs/reader/index.md`, `docs/reference/registry.md` → `docs/reference/reader.md` and `notebooks/registry_tutorial.ipynb` → `notebooks/reader_tutorial.ipynb`.
  - Updated the links in `mkdocs.yml`, `docs/index.md`, `docs/platform/index.md`, `docs/release/index.md` and `docs/reader/index.md`.
  - The reader overview page now says the old name is deprecated and warns.
  - The reader tutorial was re-run against the platform, so its saved outputs show current data.
  - **Context docs:** ADR 0013 now describes `CrossRegistry` as a deprecated subclass whose constructor warns and then delegates to `CrossReader`, and records why `FutureWarning` was chosen. `AGENTS.md` no longer calls it "a plain subclass" and leaves that detail to the ADR.

  ## Testing
  - `uv run pytest src/tests/services/reader/test_reader.py -W error::FutureWarning`: 30 passed. With FutureWarnings turned into errors, any warning not captured by a test would fail the run, so the deprecation test is the only place `CrossRegistry` is built.
  - `ruff check` and `ruff format` pass on the changed Python files.
  - `notebooks/reader_tutorial.ipynb` was executed in place with `jupyter nbconvert --execute`, with no errors and no stderr output.
  - `uv run mkdocs build --strict` passes, so the renamed pages and all updated links resolve.
  - The full test suite was not run.

  ## Notes for reviewer
  - **Public docs URLs change:** `/registry/` and `/reference/registry/` become `/reader/` and `/reference/reader/`, and the tutorial page is renamed too. Old links will break. Redirects would need `mkdocs-redirects`, a new dependency, so they weren't added.
  - **The notebook diff is large** (+345/−1448). That's the re-run outputs reflecting current platform data. The code cells didn't change.
  - `client_tutorial.ipynb` and `contract_tutorial.ipynb` were not re-run. Both are unchanged, and the client tutorial creates and deletes a contract on the platform.
  - `FakeRegistry` in `src/tests/services/package_creator/test_resolve_resource.py` keeps its old name.
  - **The commit history is untidy:** `2b9b29b` contains only the renames, despite its message, and the content changes are in `ea8c231`. The squash merge takes this PR's title, so this doesn't reach `dev`.
  - One gap remains in the reader tests: no test checks that `get_variable` chains the load error as the `KeyError`'s `__cause__`.

  <!-- described-head: 4641f6d5079354e942e0bf843d511ba06455e9f9 -->



## v0.45.1 (2026-12-16)

### Bug fixes


- **require every schema field as a column, with required controlling only nulls** ([`608c667`](https://github.com/sweet-cross/crosscontract/commit/608c667bb04033257116209af8ec6c42193b0a27))

  ## Summary Before this change, a field with `"required": false` could be left out of the data and validation still passed. In Frictionless, `constraints.required` only says whether a field must have a value; it says nothing about leaving the column out. Every field of a schema is now a column (or a record key) the data must contain, and `required` only decides whether its values may be empty. Closes #179.

  ## Changes
  - **Pandera:** `BaseFieldConverter.get_kwargs` now sets `required=True` for every column and `nullable=not constraints.required`. Before, `constraints.required` went to pandera's `required`, which controls whether the column must be present. The `strict=True` schema rejected extra columns but not missing ones.
  - **Pydantic:** `PydanticAdapter._create_field_definition` gives a non-required field the type `T | None` with no default. The key must be present and its value may be `None`. Before, a non-required field defaulted to `None`, so a record could leave out the key.
  - **Docstrings:** a missing filter column of a Submission contract now fails the bundle's schema check, so it no longer reaches the target filters as a `KeyError`. That `KeyError` is removed from the Raises sections of:
    - `SubmissionHandler`
  - `SubmissionContractResource.validate_submission` and `SubmissionContractResource.submit`
  - the three `CrossSubmitter` methods, which all go through `validate_submission`
  - **`SubmissionHandler` methods:** the `__init__` docstring keeps the precondition that the bundle conforms to the contract's `tableschema`, which now implies that every filter column is present. It no longer spells out the filter columns separately.
    - `_mask_target` and `unclaimed_rows` no longer list a `KeyError`.
  - `get_target_data`, `extract_target_data`, `validate_target` and `validate_targets` list `KeyError` only for an unknown target name.
  - These methods mask the bundle without validating it first. A missing filter column there means the caller broke the constructor's precondition, so it is deliberately left undocumented.
  - **User docs:**
  - `docs/contracts/schema.md`: every field is a column the data must contain, and `required` only decides whether its values may be empty.
  - `docs/contracts/contract_types.md`: *Optional* in the Dimension field table means the values may be empty, not that the column may be left out.

  ## Testing
  - Updated tests that assumed the old mapping:
  - The pandera converter tests now check `convert().required` and `.nullable` instead of the kwargs dict. They sit in a new class, `TestColumnPresenceAndNullability`.
  - The four pydantic `test_optional_field_defaults_to_none` tests are now `test_optional_field_is_required_but_accepts_none`, which check `T | None` and `is_required()`.
  - New behaviour tests:
    - A missing optional column fails and names it (pandera integration).
    - A missing optional key fails (pydantic integration).
  - A bundle missing a non-required filter column fails `validate_bundle` with `SchemaValidationError`.
  - `test_integration_dimension.py`: `_make_df` now adds an empty `color` column, since `DimensionSchema` declares `color`.
  - Run in this session:
  - Before the docs commit: `src/tests/contracts/schema/adapters` and `src/tests/handlers`, 333 passed; `mypy` on `pydantic_adapter.py`, no issues.
  - After the last test edits: `src/tests/contracts/schema/adapters`, 205 passed.
  - The author reports that the full test suite and `mypy` pass.

  ## Notes for reviewer
  - **This is a breaking change in behaviour.** Data or records that leave out a non-required column or key now fail validation. This affects:
  - Dimension data without a `color` column, and probably without `description`.
    - Provider bundles that leave out optional columns.
  - Code that builds records from `TableSchema.to_pydantic_model` / `convert_schema_to_pydantic` without the optional keys.

  Before release, check whether existing data or providers' bundles leave out optional columns. They would start failing on the client and, if the platform follows, on the platform as well.
  - This aligns with Frictionless rather than deviating from it, so ADR 0002 needs no new entry.

  <!-- described-head: 4cc8fac6c1f715dfb776ae7ef07ac5f8e9635014 -->



## v0.45.0 (2026-12-16)

### Features


- **add SubmissionHandler.validate_bundle to validate a bundle without a resolver** ([`175bc0f`](https://github.com/sweet-cross/crosscontract/commit/175bc0f0b232d9c3dcd7c032f39efb70545fff9a))

  ## Summary `SubmissionHandler.validate_submission` runs three steps: the bundle against the Submission Contract's own `tableschema`, its unclaimed rows, and each target against the contract it names. Steps 1 and 2 need only the bundle and the Submission Contract, but a caller could not run them on their own without rebuilding them. The CROSS backend wants exactly that at upload, so a bundle that can never be processed is refused at once, while the targets are validated later during processing. This PR adds `validate_bundle()` for steps 1 and 2. Resolves #174.

  ## Changes
  - **`SubmissionHandler.validate_bundle(lazy: bool = True) -> None`**: validates the bundle against the `tableschema` with no resolver and every stored-value check off (a Submission Contract declares no keys), then raises `UnclaimedRowsError` with the rows no target claims. The coerced frame of the schema step is discarded, as before, so targets are still extracted from the bundle as delivered.
  - **`validate_submission`** now calls `validate_bundle(lazy)`, then `validate_targets(...)`. It raises the same exceptions at the same points. The one behaviour change: step 1 no longer receives the resolver and the `check_existing_*` / `check_dimension_granularity` flags, which had no effect on a Submission Contract.
  - **`UnclaimedRowsError` is unchanged** and carries the raw rows. Grouping them (e.g. into filter-value combinations with a count, as the backend's `422` does) stays with the caller.
  - **Docs:** ADR 0011 states that the bundle steps can run on their own, without a resolver. The glossary gets a new entry **Bundle validation** (`SubmissionHandler.validate_bundle`) for the first two steps, and
  **Submission validation** points to it. The user guide section "Validating against a local submission contract" (`docs/submitter/index.md`) shows `validate_bundle()` for checking a bundle without a client or resolver.

  ## Testing
  - New `TestValidateBundle` in `src/tests/handlers/test_validate_submission.py`: a conforming bundle passes without a resolver; a schema violation raises `SchemaValidationError` and unclaimed rows are not checked; unclaimed rows raise `UnclaimedRowsError` carrying the rows; step 1 receives only `lazy`, for both values.
  - `TestFlagForwarding` asserts that the flags reach step 3 unchanged and that step 1 receives only `lazy` (renamed `test_defaults_reach_step_three` and `test_explicit_flags_reach_step_three`).
  - The two sequence tests of `validate_submission` for a failing bundle and for unclaimed rows now assert only what `validate_submission` decides: the targets are not reached. What step 1 and step 2 do themselves is covered by `TestValidateBundle`.
  - `uv run pytest src/tests/handlers/test_validate_submission.py`: 15 passed. `ruff check` and `ruff format` clean on the changed files. The full test suite was not run.

  ## Notes for reviewer
  - **`KeyError` for a missing filter column is still possible and still documented.** A field that is not `required` may today be missing from the data entirely, contrary to Frictionless, so a bundle without such a filter column passes step 1 and `_mask_target` raises `KeyError`. The fix is at its cause, in the schema adapter, and comes in the next PR (#179). That PR also removes the `KeyError` entries from the docstrings.
  **The two PRs are rolled out together.**
  - **Deliberately not done**, though suggested in comments on #174: making filter columns `required` (that also forbids empty values, but a column one target filters on may legitimately be empty in rows of other targets), and having the library produce the backend's grouped `validation_errors` format (it would change `UnclaimedRowsError`'s public API for a format only the backend needs).
  - **No separate check for unknown routing values:** ADR 0004 holds that the routing column's permitted values cannot be derived from the targets, because explicit `filters` replace the routing filter. Every row no target claims is an unclaimed row.

  <!-- described-head: 3937e16bba850f4cb428a0407a9b6aa7f0d28aa9 -->



## v0.44.1 (2026-12-16)

### Bug fixes


- **follow the platform's Page envelope and upload-time unclaimed-rows check** ([`d7faedf`](https://github.com/sweet-cross/crosscontract/commit/d7faedf4c3c471d70b393e4117d75be4c9f03eeb))

  ## Summary The CROSS platform's latest release changes two things the client depends on. Every list endpoint now returns a `Page` envelope (`items`, `total`, `skip`, `limit`, `has_next`) instead of a bare array (sweet-cross/cross_back#697). A bundle with unclaimed rows is now refused at upload with a `422` named `BundleUnclaimedRowsError`, instead of failing in processing (sweet-cross/cross_back#699). Against the new platform, `client.contracts.get_list()` and `client.submissions.get_project_current_submissions()` fail. `client.contracts.overview()`, which `CrossReader` uses, silently returns a frame of the envelope's keys. The new `422` surfaces as `UnprocessableEntityError` rather than `ValidationError`. This branch brings `crossclient/` in line with both changes.

  Closes #176.

  ## Changes
  - **One reader for list endpoints:** the new public method `CrossClient.get_items(endpoint, **kwargs) -> list[dict[str, Any]]` makes the GET request without `limit`, raises through `raise_from_response`, and returns the `Page`'s `items`. Without `limit`, the platform returns every entry in one `Page`, so `has_next` is ignored.
  - **All five list readers use it:** `ContractService.get_list`, `ContractService.overview` (`GET /contract/metadata`), `SubmissionContractService.overview`, `list_submissions` and `get_project_current_submissions`. The two that already read `["items"]` moved too, so the pattern exists in one form only.
  - **Unclaimed-rows upload error:** `NAME_ERROR_MAPPING` maps `BundleUnclaimedRowsError` to the client's `ValidationError`. Callers that catch `ValidationError` on upload keep working, and `to_list()` / `to_pandas()` return the routing-value entries with their `count`.
  - **Submit docstrings name that error:** the `Raises:` sections of `CrossSubmitter.submit`, `SubmissionContractResource.submit` and `SubmissionContractService._upload_submission` now list the `ValidationError` the platform raises when it refuses a bundle at upload. With `validate=True`, such a bundle is caught locally before the upload.
  - **`ProcessingError` loses `unclaimed_rows` and `unclaimed_total`:** the platform no longer sends them.
  - **AGENTS.md:** the rule "List requests send no `limit`" now points to `CrossClient.get_items`.
  - **Leaner crossclient tests:**
    - Tests already covered elsewhere are cut.
  - Each service method's error test keeps one status, since `test_exception_factory.py` tests the mapping from status to error.
    - Tests of the same scenario are merged.
  - Repeated setup is shared: `page()` moved to `src/tests/crossclient/conftest.py`, and the contract service tests gained `entry_response()` and `parquet_bytes()`.
  - Across `test_crossclient.py`, `test_contracts_service.py` and `test_submission_service.py`, the case count goes from 104 to 83.

  ## Testing
  - New: `TestGetItems` in `test_crossclient.py`. It checks that a `Page`'s items are returned from one request, with `params` forwarded, no `limit`, and `has_next` ignored. It also checks that an error status raises the mapped error.
  - `ContractService.get_list` / `overview` and `get_project_current_submissions` tests now mock the `Page` shape. The `overview` test asserts that the columns are the entries' fields.
  - New: `test_422_maps_by_exception_name`, parametrized over `RequestValidationError` and `BundleUnclaimedRowsError`. It asserts the exact exception class and that `to_list()` returns the entries unchanged.
  - Run in this session:
  - `test_crossclient.py`, `test_contracts_service.py` and `test_submission_service.py`: 83 passed.
    - `test_exception_factory.py` and `test_schemas.py`: 25 passed.
    - `ruff check` and `ruff format` are clean on all changed files.
  - The docstring change has no tests; it changes no code.
  - The full test suite was not run.

  ## Notes for reviewer
  - **Removing the `ProcessingError` fields is breaking in effect,** although the title is deliberately not marked `!`. Code reading `error.unclaimed_rows` or `error.unclaimed_total` now gets an `AttributeError`. The server has stopped sending them, so they could only ever be `None`.
  - **The client now requires the new platform release:** against a platform before cross_back#697, a response has no `items` key. Prod already runs the release (sweet-cross/cross_back#709).
  - **`get_items` is new public API** on the root-exported `CrossClient`.
  - **`SubmissionHandler.validate_bundle()`** and the matching `validation_errors` format for unclaimed rows are out of scope. They are tracked in #174.

  <!-- described-head: bd50b2ec312955e06087cf367a1e6508029aea32 -->



## v0.44.0 (2026-12-16)

### Chores


- **migrate agent instructions and align the context docs with the code** ([`a5ff47f`](https://github.com/sweet-cross/crosscontract/commit/a5ff47fc95c730ca43c97019ba6431ea596dff21))

  ## Summary This branch moves the agent instructions to `AGENTS.md` and `.agents/rules/`, then works through a context audit of the ADRs, the glossary and the rule files. The ADRs and the glossary had drifted from the code: they contradicted it and each other, still described the package layout from before the `services/` move, said the same thing in several places, and had collected amendment notes instead of being rewritten. They now say what the code does, keep each fact in one place, and follow their formats. One small code change comes with it: `create_data_package`'s first parameter is renamed from `registry` to `reader`.

  ## Changes
  - **Agent instructions:** `CLAUDE.md` becomes `AGENTS.md`, on the current init-repo-for-agents template, with a `CLAUDE.md` that imports it. The rules move from `.claude/rules/` to `.agents/rules/`. The retired `.ai-context/_delete/` folder and `.github/copilot-instructions.md` are removed. A new "Where to look" bullet points to the Frictionless JSON Schemas in `.ai-context/additional_info/`.
  - **Contradictions with the code resolved**, the code being right each time:
    - The primary key is always checked within the data.
    - The submitter's key-flag defaults.
  - The submission flow: `submit` works, the handler runs the Submission validation, and unclaimed rows raise.
  - The metadata models are narrowed subclasses of the Frictionless mirror, and the class is `Source`.
  - The bundle readers read the first sheet when there is no `excel_processor`.
    - An "other" entry is required per sibling group, not per level.
    - A Submission contract belongs to a project.
  - The rule files now apply `-> None` and test classes to new or changed tests only, and polyfactory stays opt-in.
  - **One home per fact:** primary-key semantics and Derivation live in ADR 0006. Submission validation, its flag defaults and unclaimed rows live in ADR 0011. The import graph is in `AGENTS.md`, and root exports are in ADR 0013. Everywhere else points to them. Import order and builtin generics leave `python.md`, because ruff's `I` and `UP` rules enforce them.
  - **ADRs rewritten in place against the current package layout** (`contracts/`, `handlers/`, `crossclient/`, `services/`). The "Superseded in part" and "Amended" notes are folded into the text, and ADR 0013's "older ADRs keep the old paths" is removed.
  - **ADR format:**
  - Every ADR has a `Date:` line and has lost its history, status, rollout steps and mechanics.
    - ADRs 0004–0006 shrink from 126–169 lines to 73–79.
    - ADR 0006's Check description amendment becomes the new ADR 0015.
    - In all, the ADRs go from 1,231 to 701 lines.
  - **Glossary format:**
    - New terms: **Bundle**, **Replace key** and **Excel layout**.
    - Removed: the Relationships and Example dialogue sections.
  - Definitions are at most two sentences, with `_Code_` lines and ADR pointers.
  - Rows claimed by more than one target are now listed under Flagged ambiguities.
    - It shrinks from 491 to 339 lines.
  - **Breaking:** `create_data_package(registry=...)` is now `create_data_package(reader=...)`.
    - The tests and the example in `docs/release/index.md` are updated.
  - `main_dev.py` now builds a `CrossReader` and passes `reader=`. Before this change it would have raised `TypeError`.
  - The private helpers in `services/package_creator/_resolve_resource.py` (`fetch_data`, `collect_referenced_resources`, `resolve_resources`) rename their parameter to `reader` too. All their callers pass it positionally.

  ## Testing
  - `uv run pytest` on `test_create_data_package.py` and `test_resolve_resource.py` in `src/tests/services/package_creator/`: 46 passed after the helper rename. `ruff check` and `ruff format` are clean on the three files changed in the last commit.
  - The author reported the full test suite and mypy as green after the `create_data_package` rename. Neither has been re-run since the helper rename. The rest of the branch changes documentation only.

  ## Notes for reviewer
  - **The squash title must keep its `!`.** The parameter rename breaks anyone passing `registry=` by keyword.
  - **The ADR rewrites delete text on purpose.** Plans and open questions that are not decisions were dropped:
    - ADR 0003's intended end state of accepting a `CrossClient`.
    - ADR 0013's deprecation warning for `CrossRegistry` (#132).
    - ADR 0014's question about extracting from the coerced bundle (#152).
  - The glossary's "General: deprecate or keep is undecided", which ADR 0008 already settles.

  If any of these should still be tracked, it belongs in an issue.
  - **Not addressed here:**
  - `docs/contracts/metadata.md` still documents and imports `DataSource`, which is now `Source`.
    - The filenames of ADRs 0007 and 0010 still carry their old titles.
  - `python.md`'s "imports use `from crosscontract import ...`" seems to contradict AGENTS.md's rule that code inside the package never imports from the root.

  <!-- described-head: 68788ba0f6d138e441d3f55f3cfd2f3f9da9c02b -->



## v0.43.0 (2026-12-02)

### Features


- **remove the contract status lifecycle from the client** ([`e1a0b17`](https://github.com/sweet-cross/crosscontract/commit/e1a0b17f7c50c18f9646bb0f90457fc5cb0d3388))

  ## Summary The CROSS platform is dropping the contract status lifecycle (Draft → Active → Suspended → Retired) and hard deletion, see sweet-cross/cross_back#640. This branch removes both from the client. Afterwards the server can stop sending `status` and remove the `/contract/{name}/state` and `/contract/{name}/storage` routes, and deleting a contract becomes the only way its data table is dropped. The client has to be released before the server reaches prod: on `dev` the payload model requires `status`, so a client without this change fails to parse contracts once the server stops sending it. Closes #157.

  ## Changes
  - **Payload and resource** (`contract_resource.py`):
  - Removed `ContractStatus`, the `status` field on `_ContractEntryPayload`, the `ContractResource.status` property and `ContractResource.change_status()`.
  - `refresh()` no longer copies a status, and `__repr__` is now `ContractResource(name=...)`.
  - **Service** (`contract_service.py`):
  - Removed `ContractService.change_status()` and the `activate` argument of `create()`, because contracts now get their data table when they are created.
  - **Hard deletion removed:**
  - `ContractService.delete()` loses its `hard` argument and makes a single `DELETE /contract/{name}` call. It still says nothing when the contract doesn't exist.
  - `ContractService._drop_data_table()` and `ContractResource.drop_data()` are removed, since the storage route they called no longer exists.
  - **Local guard removed**: `ContractResource.delete_data()` no longer raises `ValueError` when the cached status isn't `Active`. The platform does the guarding.
  - **Docstrings follow the new rules:**
  - A contract can be deleted only while its data table holds no rows, and the table is dropped together with the contract. Otherwise the platform answers `409`, which reaches the caller as `ConflictError`. Deleting a contract is admin-only.
  - The `Retired`/`Active` requirements are gone from `delete`, `delete_data`, `_delete_data` and `overview()`.
  - The `Raises:` sections of `create` and `get` now name `CrossClientError` instead of `httpx.HTTPStatusError`.
  - **User docs:**
  - `docs/client/index.md` drops the "Required status" column and the `drop_data()` row from the deletion table, and replaces the `drop_data` paragraph with one on deleting a contract.
  - `notebooks/client_tutorial.ipynb` no longer calls `create(..., activate=True)`, `change_status("retired")` or `drop_data()`. Its deletion example empties the contract with `delete_data({}, confirm_delete_all=True)` and then deletes it.
  - The tutorial prose no longer mentions statuses, and the stored `ContractResource` repr output is updated.
  - **Glossary**:
  - Removed the **Draft / Active / Suspended / Retired** entry, and the references to "the lifecycle" under **CROSS platform**, **Client** and the relationships list.
    - "Roles and lifecycle" is renamed to "Roles".

  ## Testing
  - **Removed** the tests for `change_status` (resource and service), activation on create, invalid status values, status immutability, the local status check in `delete_data`, hard delete, `_drop_data_table` and `drop_data()`. Removed `status` from all mocked responses.
  - **Added `test_from_response_ignores_status`**: a payload that still carries `status` parses, and the resource exposes no `status` attribute.
  - **Added `test_delete_contract_propagates_conflict`**: a `409` from `DELETE /contract/{name}` raises `ConflictError`.
  - **Results:**
    - The changed and added tests passed in this session.
  - The full test suite, ruff and mypy passed on the final state (reported by the author; not run in this session).
    - The pre-commit hooks (ruff, ruff-format) passed on each commit.

  ## Notes for reviewer
  - **Breaking changes**, hence `feat!` and the `BREAKING CHANGE:` footer below:
  - `ContractService.create()` loses `activate`, and `ContractService.delete()` loses `hard`.
  - `ContractResource.status`, `ContractResource.change_status()`, `ContractResource.drop_data()` and `ContractService.change_status()` are removed.
  - **`status` is removed, not made optional.** The issue suggested keeping it optional for a while. That isn't needed: `_ContractEntryPayload` is a plain `BaseModel`, which ignores unknown keys, so responses from servers that still send `status` keep parsing. No follow-up release is needed to drop the field.
  - **Emptying a contract that holds data is left to admin tooling.** An admin deletes each project's rows (`delete_data(..., project_name=..., confirm_delete_all=True)`) and then the contract. Looping over all projects is an admin task, so this client offers no call for it.
  - **Release order:**
    1. Merge cross_back#640.
    2. Release crosscontract with this change.
    3. Bump crosscontract in cross_back.
    4. Deploy the server to prod.
  - **Accepted out-of-sync window.** Between this release and the prod deploy, a new client talks to the old server, which affects only admin operations:
    - `create()` leaves contracts in Draft with no data table.
  - Active contracts can't be deleted, because the old server only deletes Draft or Retired contracts and the client no longer has a way to retire them or drop their table.
  - Clients that aren't upgraded stop parsing contracts once the server stops sending `status`.
  - **Stale notebook output.** The stored `overview()` output in the tutorial still shows a `status` column. That column is the platform's actual response, so it disappears when the notebook is re-run after the server change.
  - **Out of scope:** contract ownership, and opening deletion to Project Managers. The deletion docstrings will need updating again if ownership is added.

  <!-- described-head: 1e9ec8134ffae8068b5a0284b2ecf130691cb8dc -->

  > **BREAKING CHANGE:** `ContractService.create()` no longer accepts `activate` and `ContractService.delete()` no longer accepts `hard`; `ContractResource.status`, `ContractResource.change_status()`, `ContractResource.drop_data()` and `ContractService.change_status()` are removed.



## v0.42.1 (2026-12-01)

### Bug fixes


- **keep MapColumnValues' KEEP_ORIGINAL default out of the JSON schema** ([`a72ae81`](https://github.com/sweet-cross/crosscontract/commit/a72ae810ce5f2b7545b1f594691a01033d105ca7))

  ## Summary Fixes #169. Building the JSON schema of any model that holds `MapColumnValues` (e.g. `SubmissionContract`, or FastAPI building its OpenAPI document) emitted a `PydanticJsonSchemaWarning`, because the field's default was the bare `KEEP_ORIGINAL = object()` sentinel, which pydantic cannot encode.

  ## Changes
  - `MapColumnValues.default_value` uses `default_factory=lambda: KEEP_ORIGINAL` instead of `default=KEEP_ORIGINAL`. Pydantic leaves factory defaults out of the JSON schema, and the field still defaults to the same sentinel object at runtime, so the `is KEEP_ORIGINAL` checks and the wrap serializer are unaffected. The field's `description` still documents that omitting it keeps unmapped values unchanged.

  ## Testing
  - New `test_json_schema_builds_without_warning`, parametrized over `MapColumnValues` and `SubmissionContract`, builds `model_json_schema()` with warnings turned into errors. It fails on `dev` without the fix and passes with it.
  - The existing round-trip and keep-original tests still pass. The author reported the test suite and mypy green locally.

  ## Notes for reviewer
  - Once released, cross_back can drop its message-matched `filterwarnings` entry for this warning.


### Documentation


- **group the entry points under Using the platform and separate CLAUDE.md from the glossary** ([`50b7259`](https://github.com/sweet-cross/crosscontract/commit/50b72598c451a8d407c912c0e39fcedf20e57979))

  ## Docs site

  - New navbar group **Using the platform**: an overview page ("which one do I need?"), then CrossReader, CrossSubmitter, Releasing data, and CrossClient last as the low-level option.
  - New **CrossSubmitter** page and API reference page, covering validating, submitting, waiting, the Submission states, and reports and files. The section on validating against a local submission contract moves here from the CrossClient page.
  - The **CrossReader** page is rewritten as a full user guide: finding contracts, loading variables, `get_data` with filters, aggregation and labels, dimensions, and caching.
  - **Releasing data** is now its own section instead of sitting under CrossReader.

  ## Docstrings

  - `CrossReader` and the reader's variable classes (`CrossDataVariable` and the dimension classes) now follow `.claude/rules/python.md`:
  - Google style, Markdown only, with `Args`/`Returns`/`Raises` sections.
    - `Examples:` on `CrossReader`, `CrossDataVariable` and `get_data`.
    - No design rationale.
  - The only code change is a `-> str` return type on the two `__str__` methods. The strict docs build needs it to read their `Returns` section.

  ## CLAUDE.md and glossary

  - Each kind of fact now has one home: meanings in the glossary, decisions in ADRs, behaviour in docstrings, and where things live plus the rules for changing them in CLAUDE.md.
  - CLAUDE.md:
  - Swaps the module-by-module Architecture prose for a package table, keeping only the rules recorded nowhere else.
    - Links `CONTRIBUTING.md` instead of loading it into every session.
  - Glossary:
  - Fixes stale entries: Client as the only write path, two-step vs three-step submission validation, the release adapter's fetch path, and transformations in a build spec.
    - Drops implementation detail and resolved ambiguities.

  `mkdocs build --strict` passes. The test suite was not run locally.



## v0.42.0 (2026-11-30)

### Features


- **wait for, check and download Submissions from CrossSubmitter** ([`45c4de8`](https://github.com/sweet-cross/crosscontract/commit/45c4de8c39a4cb76bcd1e9d45a0566c5e27215f9))

  ## Summary Lets a data provider check a file without uploading it, submit and wait for the processed result in one call, and fetch a Submission's report and file, all from `CrossSubmitter`, without knowing the platform's states or endpoints. Closes #161 (which replaces #146 and #147). Every new parameter is optional and off by default, so existing calls behave as before. One breaking change: `SubmissionContractService.get_submission_info` is renamed to `get_submission_report`, so the call has one name across the service and the submitter.

  ## Changes
  - **Breaking: `get_submission_info` → `get_submission_report`**
  - `SubmissionContractService.get_submission_info(uuid)` is renamed to `get_submission_report(uuid)`, with no deprecated alias. Callers of `client.submissions.get_submission_info(uuid)` must switch to `client.submissions.get_submission_report(uuid)`.
  - **Waiting for processing**
  - `SubmissionContractService.wait_until_processed(submission, timeout=300.0, poll_interval=2.0, on_poll=None)` polls `get_submission_report` until the Submission is in a final state and returns it. Accepts a `Submission`, a `UUID` or a `str`. It sleeps `min(poll_interval, remaining)`, so it never overshoots the deadline.
  - The final states are defined once as `FINAL_SUBMISSION_STATES` next to `SubmissionState`: `current`, `rejected`, `failed`, and `superseded` (for robustness; the server should not produce it mid-wait).
  - `rejected` and `failed` are returned, not raised; acting on them is the caller's job. Only a timeout raises: the new `SubmissionTimeoutError` (a `TimeoutError`, not a `CrossClientError`, exported from `crosscontract.exceptions`) carries the `uuid` of the Submission waited on and its `last_state`, so a caller can keep waiting with `wait_until_processed(error.uuid)`.
  - Each poll that finds the Submission still in progress logs one `DEBUG` line on the existing `crossclient` logger.
  - `on_poll` is called with every polled Submission, the final one included.
  - **Submit and wait in one call**
  - `SubmissionContractResource.submit` gains `wait`, `timeout` and `on_poll`. With `wait=True` it uploads, then returns what `wait_until_processed` returns.
  - `CrossSubmitter.submit` and `submit_file` gain `wait` and `timeout`. `CrossSubmitter.wait_until_processed` passes through to the service. Their docstrings say that after a timeout the upload has succeeded and how to keep waiting.
  - **Optional progress output**
  - `verbose=True` on `CrossSubmitter.submit`, `submit_file` and `wait_until_processed` prints the wait progress: one line per state, rewritten in place at every poll (`end="\r"`), with the time spent in that state, so a long stay in `received` stays visibly alive without flooding a notebook cell. The final line shows the total wait since the first poll.
  - The printing lives only in the submitter, as an `on_poll` callback built by the private `_progress_printer`; `crossclient/` never prints. On a timeout the open line is ended before the error propagates.
  - **Validation catches what the upload would reject**
  - `SubmissionContractResource.validate_submission` now also writes the bundle as delivered to parquet once the schema checks pass. A column mixing text and numbers, typical in Excel, passes validation but cannot be written as parquet; it now raises `ArrowTypeError` or `ArrowInvalid` before anything is uploaded. `submit(validate=True)` and `CrossSubmitter.validate_submission` pick this up.
  - **Check a file without uploading it**
  - New `CrossSubmitter.validate_submission_file(name, path, <same flags as validate_submission>)`. The extension dispatch moves out of `submit_file` into the private `_read_bundle_file`, which both share.
  - **Report and file**
  - New pass-throughs `CrossSubmitter.get_submission_report(uuid) -> Submission` and `CrossSubmitter.get_submission_file(uuid) -> bytes` (the file as uploaded, not parsed), each to the service method of the same name.
  - **Docs**
  - `CrossSubmitter` gains a class-level example: checking a file, submitting with `wait=True, verbose=True`, resuming after a timeout, and handling a `rejected` Submission. Its class docstring now says that following a Submission takes the Submission or its uuid, not a contract name.
  - Docstrings describe the new parameters, return values and errors; `submit` no longer tells the caller to poll by hand.
  - The CLAUDE.md architecture section describes the new service, resource, exception and submitter API.

  ## Testing
  - New tests for each change, in `test_submission_service.py` (`TestWaitUntilProcessed`, with a fake clock and HTTP mocked through `respx`), `test_submission_resource.py` (`TestSubmitWait`, `TestValidateSubmissionParquetCheck`) and `test_submitter.py` (`TestWaitUntilProcessed`, `TestDefaults`, `TestSubmitWait`, `TestVerboseProgress`, `TestSubmitFileWait`, `TestValidateSubmissionFile`, `TestSubmissionReportAndFile`). `TestDefaults` checks that every entry point that waits uses the service's `timeout` default, and `CrossSubmitter.wait_until_processed` also its `poll_interval` default.
  - `submission_in` now lives once in `tests/crossclient/submission/conftest.py`, and the new submitter tests share module-level `resource` and `get` fixtures.
  - All checks pass on the final state: the full test suite, mypy and the pre-commit hooks (ruff, ruff-format).

  ## Notes for reviewer
  - **Breaking change:** the PR title carries `!` because of the `get_submission_info` → `get_submission_report` rename. The 0.41.0 rename of `get_submission` → `get_submission_info` was also a hard break without an alias.
  - `dry_run` from #146 was dropped in favour of `validate_submission` / `validate_submission_file`: a dry run has no `Submission` to return, which would have forced `Submission | None` on `submit`.
  - `verbose` uses `print`, against the package's "never `print`" rule. It is opt-in, off by default and confined to the user-facing submitter; lower layers expose the `on_poll` hook instead. The rule change is tracked centrally, outside this repository.
  - `_progress_printer` is annotated `Generator[..., None, None]` rather than `Iterator[...]`: the typeshed stub for `@contextmanager` deprecates the `Iterator` form, and the three-argument `Generator` works on Python 3.11.
  - `submit(validate=True)` writes the bundle to parquet twice: once in validation (then discarded) and once for the upload. Accepted for now.
  - For an Excel file, the submission contract is fetched twice (once to read the workbook, once to validate or submit). This was already the case for `submit_file` and is left as is.
  - Deferred: listing a contract's Submissions or its current Submissions on the submitter (`list_submissions`, `get_current_submissions`, `get_project_current_submissions`) until their naming is settled; `delete_submission` (planned `CrossManager`, #162); parsing a downloaded file into a DataFrame (#142).

  <!-- described-head: 818eea7ede0500c7f6a823684d06c7756738b5b6 -->



## v0.41.0 (2026-11-30)

### Features


- **cover the remaining submission endpoints and the processing outcome in SubmissionContractService** ([`0cb0d26`](https://github.com/sweet-cross/crosscontract/commit/0cb0d26d2a27c29585db24292ffb2099c6f5e32a))

  ## Summary Submitters and project managers can now use every submission endpoint the CROSS platform offers from Python, without raw HTTP. They can read a Submission's processing outcome, download its original file, delete it, and see which Submissions a submission contract or a whole project currently holds. All of it lives on the transport layer, `crossclient.services.submission.SubmissionContractService`. Contract-scoped calls are also wrapped on `SubmissionContractResource`.

  **Breaking:** `SubmissionContractService.get_submission` is renamed to `get_submission_info`, with no deprecated alias. The old name didn't say whether it returns the info or the file.

  ## Changes
  - **Processing outcome**
    - `get_submission_info(uuid)` replaces `get_submission(uuid)`.
  - `Submission` gains `processing_outcome: ProcessingOutcome | None`. It is filled only by `get_submission_info`; on Submissions from upload and list it stays `None`.
  - New models in `schemas.py` mirror the server's schemas, structure only: `ProcessingOutcome`, `ProcessingError`, `FailureRow` and `CheckSummary`. `FailureRow` carries the fields of a `SchemaValidationError.to_list()` row plus
      `target` and `count`.
  - **Download and delete a Submission**
    - `get_submission_file(uuid)` returns the original upload as bytes.
  - `delete_submission(uuid, delete_current=False)` removes the record and both stored files. With `delete_current=True` it also deletes a `current` Submission, removing
      its rows from every target.
    - Both are keyed by uuid, so they live on the service only.
  - **Current Submissions as long DataFrames:** one row per `current` Submission and target, with the replace-key values spread into columns under their plain field names.
  - `get_current_submissions(name)` covers one submission contract, on the service and
      the resource (`GET /submission/contract/{name}/overview`).
  - `get_project_current_submissions(project_name)` covers every submission contract of
      a project, with `submission_contract_name` as the first column
      (`GET /api/v1/project/{project_name}/submissions/overview`).
  - Both build their rows with the private static `_extract_submission_rows`.
  - The docstrings state what callers must handle: an empty result has no columns, `created_at` is an ISO 8601 string, which value wins when a replace-key field shares a fixed column's name, and (in the project view) that `NaN` turns integer
      replace-key values into floats.
  - **Docs:** the client API reference (`docs/reference/client.md`) now renders `ProcessingOutcome`, `ProcessingError`, `FailureRow` and `CheckSummary`. The docstrings of `SubmissionContractResource.submit` and `CrossSubmitter.submit` now point to `get_submission_info`. The CLAUDE.md submission-service paragraph lists the
    new methods and models.
  - **CLAUDE.md working rule:** Claude may now run specific tests by node ID without asking. Broader validation (full suite, lint, type-check, ...) still needs permission.

  ## Testing
  - New respx tests in `test_submission_service.py` cover:
  - the `get_submission_info` rename, with a `current` outcome carrying `row_counts`,
      `replace_key_values` and `replaces` (parsed to a `UUID`);
  - `TestGetSubmissionFile`, `TestDeleteSubmission`, `TestGetCurrentSubmissions` and
      `TestGetProjectCurrentSubmissions`.
  - New tests in `test_schemas.py` (`TestProcessingOutcome`) check that:
  - `FailureRow`'s fields match a real `SchemaValidationError.to_list()` row, plus
      `target` and `count`;
    - a rejected outcome parses at every nesting level;
    - a response without an outcome gives `None`.
  - New delegation test for `SubmissionContractResource.get_current_submissions`.
  - Results: the full test suite and mypy passed on `2e4e954`. After the review fixes in `08404ee` (docstrings, test helpers, one extended test), the changed tests passed:
    `test_get_submission_info`, `TestGetCurrentSubmissions` and `TestGetProjectCurrentSubmissions`, 9 tests. The full suite and mypy were not rerun after `08404ee`. The ruff and ruff-format pre-commit hooks passed on both commits.

  ## Notes for reviewer
  - **Project route on the submission service:** `get_project_current_submissions` is the one route outside `/submission`. It sits on `SubmissionContractService` on purpose, because its response is submission data shaped like the contract view. A dedicated
    project service belongs to #162.
  - **Column order in the project view:** it is whatever pandas gives. A replace-key field first seen in a later contract lands after `rows`. The docstring says so, and the test
    pins it.
  - **Column-name clashes:** replace-key columns keep their plain names, with no guard. A field named `uuid`, `submitted_by`, `created_at` or `original_filename` replaces that value; one named `target`, `data_contract` or `rows` is dropped. The docstrings
    say so.
  - **`created_at` stays a string** in both frames, while `Submission.created_at` is a `datetime`. This is documented rather than converted, because the empty frame has no
    column to convert.
  - **Out of scope:** presenting the processing outcome is #154. Project member and access
    endpoints are #162.

  <!-- described-head: 08404ee41cb23686261b183177809a1a4741223e -->

  ---------

  Co-authored-by: Claude <noreply@anthropic.com>



## v0.40.0 (2026-11-29)

### Bug fixes


- **clear login errors and logout on close in CrossClient** ([`61d535c`](https://github.com/sweet-cross/crosscontract/commit/61d535c826b486b17d9ad17e2be47d630df744ad))

  ## Summary Until now, a failed login surfaced only as `httpx.HTTPStatusError`, without the server's `detail`, so users couldn't tell what to fix. The server deliberately returns one `LOGIN_BAD_CREDENTIALS` for an unknown user, a wrong password and an inactive account. So the new error doesn't guess which one happened: it lists what to check, shows the server URL, and includes the raw status and `detail` for bug reports. The backend now allows several logins per user, so `close()` now logs out instead of leaving logins open until they expire. This covers points 1 and 2 of #159. It also stops `uv.lock` from drifting after each semantic-release version bump.

  ## Changes
  - **Credentials checked up front:** `CrossClient.__init__` raises `ValueError` for an empty or `None` username or password, before any request is sent. This also covers clients created by `CrossReader` and `CrossSubmitter`.
  - **Login errors:** `authenticate()` raises `AuthenticationError` instead of `HTTPStatusError` for any response that isn't a success, redirects included. The message lists what to check for the case:
  - `LOGIN_BAD_CREDENTIALS`: credentials, that the account is active, and the server URL.
    - `LOGIN_USER_NOT_VERIFIED`: verify the account.
    - `5xx`: a server problem, not the credentials.
    - Anything else (including `3xx` and `404`): the server URL.

  Every message ends with a "Technical details" line holding the raw status and `detail`. The server line reads "the URL of the server is correct (should be correct if not manually changed): <base_url>" and names no other environment.
  - **Unreachable server:** an `httpx.TransportError` during login is re-raised as `AuthenticationError` with `status_code=None`, chained to the original error.
  - **Re-login:** a failed re-login in `request()` raises the same error.
  - **Logout on close:** `close()` sends `POST /user/auth/logout` best-effort, with a 5 s timeout, and only if a token was obtained. It bypasses `request()`, so a `401` on logout can't trigger a re-login. Calling `close()` on an already closed client does nothing, so `__exit__`, `atexit` and `__del__` send at most one logout.
  - **Docs:** `CrossClient` gets a class docstring with an example: `with` usage, catching `AuthenticationError`, and the `ValueError` for empty credentials. `request()` gets a `Raises:` section.
  - **Release tooling:** a semantic-release `build_command` in `pyproject.toml` installs a pinned `uv` in the release action's container, runs `uv lock --upgrade-package "$PACKAGE_NAME"`, and stages `uv.lock`, so the version commit carries the new version in the lock file too. It doesn't build anything; packages are still built from the tag.
  - **Lock file:** `uv.lock` is synced to the current package version (0.39.0).

  ## Testing
  - New respx-mocked tests in `src/tests/crossclient/test_crossclient.py`, grouped as `TestCredentialCheck`, `TestLoginErrorMessages` and `TestLogoutOnClose`:
    - Empty or `None` credentials raise before any request.
    - The exact bad-credentials message.
  - The not-verified, redirect, `404`, `5xx` and unknown-code cases: the checks listed, and whether the server line appears.
  - An unreachable server: `status_code=None` and the chained httpx error.
    - The logout is sent once and carries the bearer token.
    - A failing logout (error status or transport error) doesn't raise.
    - No logout is sent without a token.
  - The existing test that expected `HTTPStatusError` now expects `AuthenticationError`.
  - The `client` fixture clears the token on teardown, so the test run sends no logout to the unmocked test server when it exits.
  - The author reported the test suite and mypy green on the final client code. Pre-commit (ruff, ruff-format) passed on every commit.
  - The `build_command` can't be tested locally. It will first run on the next release on `dev`.

  ## Notes for reviewer
  - **Breaking:** code that catches `httpx.HTTPStatusError` from a login must catch `crosscontract.exceptions.AuthenticationError` instead.
  - **Release tooling:** `build_command` uses `pip` to install `uv`, because the semantic-release GitHub Action runs in a Docker container without uv. `uv==0.13.5` is pinned inside a TOML string, so Dependabot won't update it. Check that the next version commit on `dev` includes `uv.lock`.
  - **Not in this PR:** #159 point 3, refreshing an expired token that gets a `403`. It needs checking against a real expired token first.
  - **Not checked against the backend:** the redirect and `404` handling for a wrong `base_url`, and the logout endpoint's response codes, come from the issue and are only mocked here.

  <!-- described-head: c95e3616a04823cfeeb83b78c77698b744e5ca9d -->



## v0.39.0 (2026-11-29)

### Features


- **add human-readable descriptions for validation checks** ([`56e9f26`](https://github.com/sweet-cross/crosscontract/commit/56e9f26793e9254f2a262d54eca3ce377189723d))

  ## Summary Closes #149. Every validation failure row now carries a `check_description`: a plain-English sentence for submitters, e.g. "Value must be at least 2000." or "Key (region, year) already exists." Before, the only hint was pandera's raw check string (`greater_than_or_equal_to(2000)`, `<lambda>`, …). The description is computed once in crosscontract when the failure report is parsed, so sweet-cross/cross_back#604 can pass it through unchanged. `check` stays the stable identifier.

  ## Changes
  - **`describe_check` (new, `exceptions/check_descriptions.py`)** turns a check string into a description, or returns it unchanged when unknown. It is not exported from `crosscontract.exceptions`. Rules cover:
    - pandera's built-in checks:
      - range (`ge`/`le`) and `isin`;
  - `str_length`, reading "exactly N characters" when both bounds are equal;
  - `str_matches`, shown without the `(?:…)$` anchoring the convertor adds;
  - `dtype` / `coerce_dtype`, as text, whole number, number, date, true or false, or list; both pandas spellings of the string dtype read "Value must be text.";
  - `not_nullable`, `field_uniqueness`, `column_in_schema`, `column_in_dataframe`;
  - our key checks: duplicate, empty and already-existing primary key, and missing foreign-key reference. They are matched on the exact label plus closing phrase and name the key columns. Dimension hierarchy and granularity messages fall back to the raw string.
  - **`SchemaValidationError._parse_pandera_errors`** adds `check_description` to every row. `to_list(max_errors)` and `TargetValidationError.to_list()` carry it without changes. The `to_list` docstring documents the field.
  - **Named lambda checks in `field_convertors.py`**: the datetime minimum/maximum and list `minLength`/`maxLength` checks get a `name=` with the limit built in (`greater_than_or_equal_to(2023-01-01 00:00)`, `list_length_at_least(2)`, …), instead of reporting `<lambda>`. The comparison logic is unchanged.
  - **Docs and durable context**:
  - `contract_tutorial.ipynb` explains `check_description` and is re-run, so its failure table shows the new column;
  - CLAUDE.md describes the new module and gains a workflow reminder: a new check must report an identifying string and get a `describe_check` rule (a `name(args)` for a `pa.Check`, the `failure_message()` format for a check class);
  - ADR 0006 gets a 2026-11-29 amendment on deriving check descriptions, which also replaces a dead link to a non-existent `prds/` document;
    - the glossary gets the term **Check description**.
  - **Unrelated small additions**:
  - `make pre-commit` runs the pre-commit hooks on all files, documented in `CONTRIBUTING.md` and `docs/contributing.md`;
    - `uv.lock` catches up with the `0.38.0` package version.

  ## Testing
  - `src/tests/exceptions/test_check_descriptions.py` (new) pins the exact sentence for:
    - every `describe_check` rule;
  - the fallback for unknown strings, non-matching label/phrase pairs and the dimension checks' real failure messages;
  - the field on rows, on condensed rows and on `TargetValidationError` rows;
  - real validation runs producing each key violation, so a change to a label or `failure_message` breaks a test.
  - `test_field_convertors.py` adds:
    - tests for the four check names;
  - a guard that pandera reports a custom check with `name=` and no `error=` as exactly that name.
  - `MockSchemaErrors` moved into `src/tests/exceptions/conftest.py` and is shared by both exception test files.
  - Red checks in this session confirmed every new test failed for the intended reason before implementation.
  - The author reports the test suite, mypy and the pre-commit hooks green on the final state. They were not re-run while writing this description.

  ## Notes for reviewer
  - **`check` values change for four checks**: datetime minimum/maximum and list length now report a name instead of `<lambda>`. This is deliberate, since `<lambda>` identified nothing, but anything grouping on `check` will see new values. As a side effect, the minimum and maximum checks on one column now condense separately in `to_list(max_errors)`.
  - **The description is derived from the check string, not attached when the check is built.** pandera's `error=` would replace the identifier, `description=` never reaches `failure_cases`, and pandera adds checks of its own that no derivation here builds. This departs from the approach the issue preferred; ADR 0006's amendment records why.
  - **The key-check rules depend on wording in two other places**: the labels in `PanderaAdapter._derive_checks` and the closing phrases of the checks' `failure_message()`. The real-validation tests guard this.
  - **The tutorial re-run exposed an older mismatch**: the valid-data cell now shows the returned dataframe, while the text above it still says "In case of valid data, we simply get an empty response." It is left as is here.
  - Presenting errors more conveniently than `try`/`except` plus `e.to_pandas()` is tracked separately in #154.

  <!-- described-head: f0e8ab874c6be57c38587c5ebf812fed6834ef27 -->



## v0.38.0 (2026-11-29)

### Bug fixes


- **reject non-string values in string fields instead of coercing them** ([`c38d2c2`](https://github.com/sweet-cross/crosscontract/commit/c38d2c2125aade167949f2dc22fb6870789d9f98))

  ## Summary Fixes #148. An Excel bundle whose `timestamp` cells were Excel dates passed validation, and the targets' `cast_column(..., "integer")` then turned each datetime into microseconds since 1970, which only failed at the database insert. The cause isn't specific to Excel: the coercing schema check turned any value in a `string` field into a string, so a parquet column typed as a timestamp failed the same way. `string` fields now accept only text and whole numbers and reject everything else, and `cast_column` refuses to turn datetimes or timedeltas into numbers.

  ## Changes
  - **String rule** (`StringFieldConverter`): no coercion for `string` columns. A column parser turns whole numbers (Python and NumPy integers, floats without a fraction) into their integer string (`2030` → `"2030"`, `2040.0` → `"2040"`) and gives an all-string column (an empty one included) the pandera string dtype, keeping nulls. Every other value (datetimes, booleans, numbers with a fraction) is left as it is, and pandera's own `str` dtype check rejects it row by row. This applies to every `string` field in the package, so also to `ContractResource.add_data` and target validation.
  - **Coercion per column:** the schema-wide `coerce=True` in `PanderaAdapter.create_base_schema` is gone, because a schema-wide flag overrides the columns. `BaseFieldConverter.get_kwargs` sets `coerce=True` per column, and only `string` columns opt out, so every other field type still coerces as before. The comment on the schema-level `""` → null parser now gives the real reason it sits on the schema.
  - **`cast_column`:** a datetime or timedelta column cast to `integer` or `number` raises `TypeError` (naming the column's dtype) instead of returning epoch counts. All refusals now sit before the `match`: the existing `to_type == "datetime"` check moved there unchanged.
  - **Dependency:** `pandera[pandas]>=0.36.0` (was `>=0.33.1`). The rejection relies on pandera's `str` dtype check reporting each non-string value per row, which 0.36 does on both pandas 2 and 3. `pandas>=2.3.3` is unchanged.
  - **Decision record:** ADR 0014 documents the rule, the rejected alternatives and the consequences. It also notes that the rule covers validation, not extraction: targets are still extracted from the bundle as delivered, so a filter must read `"2000.0"` for a delivered `2000.0` (open question #152). CLAUDE.md points to ADR 0014 and lists `make` among the validation commands.
  - **Tooling:** a `Makefile` with `test`, `mypy`, `test-types` and `coverage`. `make test min` runs the tests against the minimum versions through `scripts/test_lowest_versions.sh`, the same script CI's `test-lowest` job runs. `CONTRIBUTING.md` and `docs/contributing.md` describe the targets and keep the plain `uv` commands as the cross-platform way. `.gitignore` now ignores `.venv*`.

  ## Testing
  - New `TestStringFieldValues` in `test_field_convertors.py`, validating real columns through the converted `pa.Column`:
  - accepted: empty column, strings, nulls, `int64` column, whole floats next to `NaN`, a mixed int/str/float column, a NumPy integer in an `object` column;
  - rejected (exactly the expected rows): a fractional float, a `Timestamp` in an `object` column, a `Timestamp` next to a null, a `datetime64` column, a boolean.
  - New `TestStringFieldsOnTheAssembledSchema` in `test_integration.py`, through `TableSchema.validate_dataframe`:
  - an integer `2030` in a string primary key collides with a stored `"2030"` and not with `"2031"`;
  - a float `2.0` in a string foreign key matches a referenced `"2"` and fails against `"3"`;
  - two dates in a string field come back as exactly one `to_list()` row each, with column and row index.
  - `test_raises_conversion_not_possible` gains rows for a naive datetime column (integer), a UTC datetime column (number) and a timedelta column (integer), all expecting `TypeError`.
  - `test_coerce_enabled` removed, because the schema-wide flag no longer exists.
  - The author reported the test suite, `mypy`, `make test min` and the make targets green locally on this branch; I didn't see those runs myself.
  - Throwaway probes outside the suite showed that on pandas 2.3.3 and 3.0.6 with pandera 0.36.0, pandera's dtype check alone rejects the same rows, once each, and leaves nulls alone. The CI job `test-lowest` covers the pandas 2 side.

  ## Notes for reviewer
  - **Breaking:** datetimes, booleans and fractional floats in any `string` field, which used to pass silently, are now rejected wherever data is validated. With `major_on_zero = false` this is a minor bump.
  - **Issue #148's acceptance criterion 3 is deliberately not met:** wide sheets whose headers are Excel date cells (the CROSS2025 `hourly` sheet) are now rejected, because the melted headers land in the `string` field `timestamp`. Providers deliver those headers as text in the format the hourly profile parses, and the template needs adjusting.
  - **Deliberately unchanged:** targets are still extracted from the bundle as delivered (ADR 0007). Whether to extract from the coerced bundle is open in #152. Uploads still send the bundle as read.
  - **Error readability:** a rejection is labelled with pandera's dtype check (`dtype('string[pyarrow]')` on pandas 3, `dtype('str')` on pandas 2) rather than a readable message. That's tracked in #149.
  - **Make detail:** `min` is a no-op modifier goal that `test` checks for, so `make test-types min` also runs the minimum versions before mypy.
  - **Follow-up:** explicit datetime formats and validating them when a contract is loaded are tracked in #151.

  <!-- described-head: baa9a53b83bc060941012255d74cfab9423ee06c -->


### Chores


- **add test principles to the Claude test rules** ([`5e90378`](https://github.com/sweet-cross/crosscontract/commit/5e90378c6256edf0fb3f1ed959eb0161e869d6cd))

  Add a "What a test verifies" section to .claude/rules/tests.md: test at seams through the public interface, read state directly only when the interface cannot show the effect, test private helpers only when their logic is intricate, take expected values from an independent source, and name tests after the behavior they specify.

- **migrate CLAUDE.md to the shared template structure** ([`a93f0cb`](https://github.com/sweet-cross/crosscontract/commit/a93f0cbee2a6cea70a7d9594371d6d2e8380ade1))

  ## Summary

  Migrates the Claude Code setup to the shared `init-repo-for-claude` template structure. Every rule of the old CLAUDE.md is kept except the Deferred-work section, which was dropped on purpose.

  - **CLAUDE.md** — new repository profile, "Where to look", project overview and Working rules. Architecture keeps all package subsections; import rules are collected under *Import graph* and name clashes under
  *Naming pitfalls*. New *Workflow reminders* (root exports → `test_exports.py`, moved modules → `docs/reference/`, public API → `notebooks/`).
  - **`.claude/rules/python.md`** — code and docstring conventions (moved from CLAUDE.md, plus type hints, import order, logging and `Examples:` rules).
  - **`.claude/rules/tests.md`** — test conventions, including `respx` for HTTP mocking.
  - **`.github/copilot-instructions.md`** — reduced to a pointer to CLAUDE.md and the rules files.
  - **`.ai-context/`** — `CONTEXT.md` renamed to `GLOSSARY.md` (references in ADRs and work packages updated); docs-overhaul work packages moved from `issues/` to `wps/`.

  No code changes.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.37.0 (2026-10-22)

### Refactoring


- **expose only the entry points and the two contracts from the package root** ([`f82ed64`](https://github.com/sweet-cross/crosscontract/commit/f82ed64f1163ef9d69cfb6424a5470207fce6b2d))

  ## Summary The root `crosscontract` package re-exported exceptions, release specs, `TableSchema`, `BaseContract`, a handler and a client response model, so it read like an index of the whole package rather than a deliberate public surface. This branch cuts the root down to the entry points (`CrossClient`, `CrossReader`, `CrossRegistry`, `CrossSubmitter`) and the two contracts handed to them (`CrossContract`, `SubmissionContract`). Everything else is imported from its subpackage, and exceptions only from `crosscontract.exceptions`.

  ## Changes
  - **Root `__init__.py`.** `__all__` is now exactly `CrossClient`, `CrossContract`, `CrossReader`, `CrossRegistry`, `CrossSubmitter`, `SubmissionContract`. There is no alias or deprecation shim for the removed names.
  - **`SchemaValidationError` only from `crosscontract.exceptions`.** `crosscontract.contracts` and `crosscontract.contracts.schema` no longer re-export it. The class itself was already defined in `exceptions/`.
  - **No imports through the root inside the package.** `crossclient/services/contract/contract_service.py` and `contract_resource.py` imported `CrossContract` from the root. Since the root imports `services/`, which imports `crossclient/`, that only worked because of import order. Both now import from `crosscontract.contracts`.
  - **Tests.**
    - The imports follow the new paths.
  - `test_exported_from_all_paths` in `test_schema_exceptions.py` is removed: with a single import path left, it has nothing to check.
  - `TestExports.test_specs_reexported` in `test_release_specification.py` now checks only `crosscontract.contracts`.
  - **Docs.** The local-validation example in `docs/client/index.md` imports `SubmissionHandler` from `crosscontract.handlers`. The API reference pages already use full module paths, so they need no change.
  - **CLAUDE.md.**
  - The Architecture intro now states what the root exposes and that code inside the package never imports from the root.
  - The `contracts/release/` entry no longer claims the release specs are re-exported from the root.
  - The `exceptions/` section says no other package re-exports exceptions.

  ## Where things moved

  | Removed from `crosscontract` | Import from | |---|---| | `TableSchema`, `BaseContract` | `crosscontract.contracts` | | `CrossDataPackageReleaseSpec`, `CrossDataResourceReleaseSpec` | `crosscontract.contracts` | | `SchemaValidationError` | `crosscontract.exceptions` (also no longer from `crosscontract.contracts` or `crosscontract.contracts.schema`) | | `TargetValidationError`, `UnclaimedRowsError` | `crosscontract.exceptions` | | `SubmissionHandler` | `crosscontract.handlers` | | `Submission` | `crosscontract.crossclient` |

  ## Testing None. The test suite, ruff and mypy were not run on this branch.

  ## Notes for reviewer
  - **This is a breaking change** to the most commonly written imports (`from crosscontract import TableSchema`, `SchemaValidationError`). With `major_on_zero = false`, it bumps the minor version.
  - **cross_back** (pinned to 0.28.0) imports three of the removed names from the root: `TableSchema`, `SchemaValidationError` and `SubmissionHandler`. It already faces a larger migration across the breaking releases since 0.29, so a deprecation shim was judged not worth it. The table above is the migration guide.
  - **`SubmissionContract` stays at the root** as the peer of `CrossContract`: it's the contract passed to `client.submissions.create`, as `CrossContract` is to `client.contracts.create`.

  <!-- described-head: d059005a837705ca49e1fd53916565afc1e95d59 -->



## v0.36.0 (2026-10-22)

### Refactoring


- **move fetch specs to contracts/fetching and flatten transformations** ([`beb6c63`](https://github.com/sweet-cross/crosscontract/commit/beb6c63bf1f9e9895c28c348cf4429197bc1de67))

  ## Summary `transformations/` held two different things: the fetch specs (`FetchSpecMixin` and the aggregation specs), which are declarative and run nothing, and the transformations, which run themselves through `apply()`. This branch moves the fetch specs to `contracts/fetching/`, where the other specs live, renames `FetchSpecMixin` to `FetchSpec`, and moves the transformation modules up one level. With that, the package layout follows one rule: `contracts/` holds specs, `handlers/` runs them, and `transformations/` holds DataFrame operations that run themselves. Closes #137.

  The branch also moves `CLAUDE.md` to the repo root, turns the contributing guide into the source for the local commands, and deletes the project's `.claude/` settings and skills.

  ## Changes
  - **Fetch specs → `crosscontract.contracts.fetching`.** `FetchSpec` (formerly `FetchSpecMixin`), `AggregationSpec`, `ColumnAggregation` and `LevelKeepSpec` moved from `transformations/fetch/` with `git mv`. They are exported from `crosscontract.contracts.fetching` only. `FetchSpecMixin` is gone, with no alias. `contracts/release/release_specification.py` and `services/package_creator/_resolve_resource.py` import from the new path. Only the class name and its docstring summary changed.
  - **Transformations flattened.** `base.py`, `column_transformations.py`, `dataframe_transformations.py` and `union.py` moved from `transformations/transformation/` to `transformations/`, with their contents unchanged. `crosscontract.transformations` still exports the same 14 transformation names; the four fetch names are gone (see Notes). `crosscontract.transformations.transformation` is gone. `Target` and `ExtractionInstructions` import `TransformationUnion` from `crosscontract.transformations`.
  - **Tests moved alongside.** The fetch tests are now in `src/tests/contracts/fetching/`, and the transformation tests are flattened into `src/tests/transformations/`. The imports, the four `patch()` targets, and the mentions of `FetchSpecMixin` in a comment and two docstrings are updated.
  - **CLAUDE.md.**
    - Moved from `.claude/` to the repo root.
  - Gets new `contracts/fetching/` and `transformations/` sections. The release, package-creator and import-graph text now names `FetchSpec`.
  - Its command list and its branching section are replaced by an `@CONTRIBUTING.md` import.
  - **Contributing guide.** `CONTRIBUTING.md` and `docs/contributing.md` now carry the local-development command list themselves instead of pointing to CLAUDE.md.
  - **Project `.claude/` removed.** `settings.json` and the project-level skills are deleted. Most of the settings keys were not valid Claude Code keys, so they had no effect.
  - **`.ai-context/`.**
    - ADR 0012 gets a "Superseded in part" note for #137.
  - The docs-overhaul PRD and its WP2 task get a dated note presenting the package by role, which supersedes the three-layer notes of 2026-10-12. WP4 and WP6 point to the new wording. WP2's "Local development" acceptance criterion is ticked, since this branch does it.
  - WP5 now uses `FetchSpec`, renders the fetch models in the contracts reference, and fixes a stale `release/data_package/` path. WP6 now creates `docs/reference/transformations.md`.
  - The paths in `keep-original-json-schema-warning.md` and the link in the deprecated `TODO.md` follow the moves.

  ## Testing None. The test suite, ruff, mypy and `mkdocs build` were not run on this branch.

  ## Notes for reviewer
  - **Breaking import paths.** These no longer work:
  - `crosscontract.transformations.FetchSpecMixin` (now `crosscontract.contracts.fetching.FetchSpec`)
  - `AggregationSpec`, `ColumnAggregation` and `LevelKeepSpec` from `crosscontract.transformations` (now in `crosscontract.contracts.fetching`)
    - `crosscontract.transformations.transformation`

  With `major_on_zero = false`, this bumps the minor version. Release YAML files are unaffected, because they never name the class. cross_back imports neither path.
  - **`FetchSpec.get_data_kwargs` stays on the spec.** It translates the spec into the arguments of `CrossDataVariable.get_data`. It was left where it is because the issue puts a fetch handler out of scope.
  - **The `.claude/` cleanup is not part of #137.** The deleted skills are no longer in the repository; they're only available to people who have them installed.
  - **ADR 0012 is still partly out of date.** Its original text describes the release adapter in `release/data_package/`, which has been outdated since #133. That was left alone.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)



## v0.35.0 (2026-10-22)

### Refactoring


- **read every bundle format from handlers/readers, with Frictionless NA handling and Excel without excel_processor** ([`f094e57`](https://github.com/sweet-cross/crosscontract/commit/f094e5736a4e92fc9c468e7f2a09017226c3c407))

  ## Summary Closes #134. The Excel reader moves next to the CSV and parquet readers in `handlers/readers/`, and its spec moves to `contracts/readers/`. A submission contract without an `excel_processor` now accepts an Excel workbook, read from its first sheet. CSV and Excel both follow the Frictionless default `missingValues: [""]`: only an empty cell is a missing value, so the country code `"NA"` survives in every format. `SubmissionHandler` moves up into `crosscontract.handlers`, since `handlers/submission/` no longer held anything else.

  ## Changes
  - **NA handling (Frictionless default).** New `handlers/readers/constants.py` holds `NA_VALUES = [""]`, used with `keep_default_na=False` by the CSV and the Excel
    reader.
  - CSV: the 17 former tokens (`NULL`, `null`, `None`, `N/A`, `n/a`, `NaN`, `nan`, `<NA>`, `#NA`, `undefined`, …) are now read as strings, and an empty cell is
      missing when read instead of being kept as `""`.
  - Excel: no longer uses pandas' default NA list, so `"NA"` and the former tokens stay strings. Blank cells stay missing, so blank rows and empty blank-header
      columns are still dropped.
  - The pandera `""` → null parser is unchanged, so parquet and DataFrame input
      behave as before.
  - **Excel specs → `contracts/readers/`.** `ExcelProcessor`, `ExcelSheet` and
    `WideLayout` move from `transformations/excel/specs.py` unchanged;
    `SubmissionContract` imports them from there.
  - **Excel reader → `handlers/readers/excel_reader.py`.** `read_excel_workbook_bytes` (from `transformations/excel/processing.py`) and `read_excel_bundle(_bytes)` (from
    `handlers/submission/excel_processing.py`) are exported from
    `crosscontract.handlers.readers` and `crosscontract.handlers`.
    `transformations/excel/` is removed.
  - **Excel without `excel_processor`.** `read_excel_workbook_bytes` takes `processor: ExcelProcessor | None`; `None` reads the first sheet as one long sheet through the same cleaning. `read_excel_bundle(_bytes)` no longer raises
    `ValueError` for a contract without a processor, so `CrossSubmitter.submit_file` reads Excel for every submission contract. Docstrings of `SubmissionContract.excel_processor`, the readers and `submit_file` updated.
  - **`SubmissionHandler` → `crosscontract.handlers`.**
    `handlers/submission/submission_handler.py` becomes `handlers/submission_handler.py`; `crosscontract.handlers.submission` is removed.
    `SubmissionContractResource` imports from `crosscontract.handlers`.
  - **Docs.** CLAUDE.md architecture (new `contracts/readers/` subsection, readers and NA default, two packages named `submission`, no cross_back references), `docs/client/index.md` (Excel works for every submission contract), the WP6 note in `.ai-context/issues/docs-overhaul/06-submission.md`, and a "Superseded in part"
    note on ADR 0010.

  ## Testing
  - CSV reader: `test_empty_cell_becomes_missing` (missing and numeric dtype) and `test_na_like_tokens_stay_strings` replace the old empty-string and token tests.
  - Excel reader: NA tokens read as strings with blank cells missing; blank rows and an empty blank-header column dropped without error (the case that breaks if the shared list lacked `""`); without a processor, the first sheet is read long, a second sheet
    is ignored, and the cleaning applies.
  - Bundle reader: a contract without `excel_processor` reads the first sheet long.
  - `submit_file`: an `.xlsx` on disk for a contract without `excel_processor` is read
    end to end (`"NA"` stays a string).
  - Tests moved to mirror the source layout: `src/tests/contracts/readers/`, `src/tests/handlers/readers/`, and the handler tests up to `src/tests/handlers/`.
  - The test suite was not run as part of writing this description.

  ## Notes for reviewer
  - The NA change is the user-visible part of this `refactor!`; it is spelled out in
    the `BREAKING CHANGE:` footer so it reaches the changelog.
  - Known edge effects of reading `""` as missing at read time, accepted: target routing on a numeric column with gaps compares `"3.0"` instead of `"3"`, and `CastColumn` on a former token raises `ValueError` rather than producing a
    validation report.
  - The default path builds an `ExcelSheet` for the first sheet instead of passing `sheet_name=0`, so it runs through the same read, cleaning and concat as the processor path. A workbook with no sheets would raise `IndexError` there.
  - Deriving the NA list from a contract's `missingValues` stays out of scope; the
    strict contract `TableSchema` has no `missingValues` field.
  - cross_back adopts this in sweet-cross/cross_back#532 (Updates 3 and 4: crosscontract
    readers, `FileReadError`, the new `SubmissionHandler` path).

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>

  > **BREAKING CHANGE:** CSV and Excel files now treat only an empty cell as a missing value. Text such as `NULL`, `n/a`, `None` or `NaN` is read as a string: in a `number`, `integer` or `datetime` field it is now a validation error instead of a null, and in a `string` field it is stored as text. `crosscontract.transformations.excel` and `crosscontract.handlers.submission` are removed: import the Excel specs from `crosscontract.contracts.readers`, and `SubmissionHandler` and the Excel readers from `crosscontract.handlers` (or `crosscontract.handlers.readers`).



## v0.34.0 (2026-10-22)

### Features


- **submit a bundle from a csv, parquet or Excel file** ([`940ed47`](https://github.com/sweet-cross/crosscontract/commit/940ed4778727873c35388617712a58cfe63d0540))

  ## Summary Adds `CrossSubmitter.submit_file(name, path)`, which reads a `.csv`, `.parquet` or Excel file into the bundle and hands it to `submit`. Reading has to match cross_back exactly, so cross_back's CSV and parquet readers move into crosscontract (`handlers/readers/`) for both sides to share. This matters most for CSV: cross_back keeps values such as the country code `"NA"` as strings, while plain `pd.read_csv` would turn them into NaN. The readers also take over the error translation: every reader raises one new exception, `FileReadError`, for a file it cannot read, so cross_back only has to map that one type to its HTTP `ValidationError` (sweet-cross/cross_back#532).

  Closes #119.

  ## Changes
  - **`FileReadError`** (`exceptions/reader_exceptions.py`, exported from `crosscontract.exceptions`): a plain `Exception` whose message is the user-facing text.
  - **CSV and parquet readers** (`handlers/readers/`, re-exported from `crosscontract.handlers`): `read_csv_file_bytes` / `read_csv_file` and `read_parquet_file_bytes` / `read_parquet_file`, each a bytes core plus a path wrapper.
  - CSV uses cross_back's `read_csv` settings unchanged: strict UTF-8, `keep_default_na=False` with the private 17-token NA list, and `on_bad_lines="error"`.
  - Only errors that mean a bad file become `FileReadError`, with cross_back's current messages:
      - CSV: `UnicodeDecodeError`, `ParserError`, `EmptyDataError`
  - parquet: `ArrowException` (which covers `ArrowInvalid` and e.g. `ArrowNotImplementedError` for an unsupported codec) and `OSError`. A corrupted footer or page raises a plain `OSError`, and the bytes core reads from memory, so an `OSError` there can only come from the content.
  - An empty CSV cell is kept as an empty string, as in cross_back, so a single empty cell turns a numeric column into strings. The docstring says so.
  - Every other exception, and `FileNotFoundError` from the path wrappers, propagates unchanged.
  - **Excel readers raise `FileReadError`** (breaking): `read_excel_workbook_bytes` raises it, with the messages unchanged, instead of `ValueError` for its three layout errors (no listed sheet found, a blank-header column holding data, a column named like `value_field`). It also translates `CalamineError` from opening the workbook and from parsing its sheets. The `ValueError` for a contract without `excel_processor` in `read_excel_bundle(_bytes)` stays, and the `Raises:` sections are updated.
  - **`CrossSubmitter.submit_file(name, path, filename=None, validate=True)`**: picks the reader by extension, case-insensitively.
    - `.csv` and `.parquet` use the readers above.
  - `.xls/.xlsx/.xlsm/.ods` go through `read_excel_bundle` with the submission contract fetched by `name`.
  - Any other extension raises `ValueError` before anything is fetched or read. So does an Excel file for a contract without `excel_processor`, which the `Raises:` section lists.
  - It delegates to `submit` and doesn't validate or upload anything itself.
  - **Dev dependency:** `pyarrow-stubs`, because `parquet_reader.py` imports pyarrow and mypy needs its types.
  - **Docs:**
  - CLAUDE.md now describes `handlers/readers/`, `reader_exceptions.py`, the Excel readers' errors and `submit_file`.
  - The user docs are left to the docs overhaul: a note is added to `.ai-context/issues/docs-overhaul/06-submission.md`.

  ## Testing
  - `src/tests/handlers/readers/test_readers.py` (new) covers:
  - CSV: a valid file, `"NA"` kept as a string, an empty cell kept as an empty string, each NA token (from a hard-coded copy of the list) becoming missing, invalid UTF-8, a bad line, empty input, the path wrapper, a missing file
  - parquet: round-trip, invalid and empty input, a corrupted footer, the path wrapper, a missing file
  - `src/tests/transformations/excel/test_processing.py`: the layout-error tests now expect `FileReadError`. New tests cover bytes that aren't a workbook and a workbook whose sheet XML is broken.
  - `src/tests/services/submitter/test_submitter.py`, new `TestSubmitFile`:
  - each extension, including mixed case, reaches its reader, and the frame goes to `submit` with `filename` and `validate` passed through
    - Excel is read with the fetched contract
    - an unsupported extension raises before anything is fetched
    - a read failure uploads nothing
  - a real CSV on disk reaches `submit` with `"NA"` kept as a string and numbers parsed
  - Export tests for `FileReadError` and the readers.
  - Tests and lint weren't run in the authoring session. Running mypy is what showed the need for `pyarrow-stubs`.

  ## Notes for reviewer
  - **Breaking change:** callers that caught `ValueError` or `python_calamine.CalamineError` from the Excel readers now get `FileReadError`. cross_back is pinned to 0.28.0 and moves in #532, whose comments already describe how.
  - **Excel messages in cross_back:** after #532 they lose cross_back's "Could not read the Excel bundle: " prefix. A workbook that can't be read now says "Could not read the Excel workbook: …". The encoding, CSV and parquet messages are unchanged.
  - **One `try` in `read_excel_workbook_bytes`:** a single `try … except CalamineError` wraps opening the workbook, the sheet check and `pd.read_excel`. The "None of the listed sheets" `FileReadError` is raised inside it and passes through, because it isn't a `CalamineError`.
  - **Two GETs for Excel in `submit_file`:** one to read the workbook, one inside `submit`. This was accepted on purpose because the payload is small.
  - **`pyarrow-stubs` version:** it resolved to 20.0.0 while the project requires `pyarrow>=22`. That's enough for what this PR uses.
  - **Deferred to #134, a follow-up `refactor!` that ships in the same release, before cross_back migrates:**
  - The Excel specs move to `contracts/readers/`, and the Excel reading, `read_excel_bundle(_bytes)` included, moves to `handlers/readers/`.
  - A contract without `excel_processor` falls back to pandas' default, the first sheet read as a long sheet. That also removes the `ValueError` that `submit_file` currently lets through for such a contract.
    - Excel NA handling is made to match CSV.
  - **Out of scope:** deriving the NA list from `missingValues`, and sharing the extension dispatch with cross_back.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)



## v0.33.0 (2026-10-19)

### Refactoring


- **move registry, submitter and data package creation into crosscontract.services** ([`505c714`](https://github.com/sweet-cross/crosscontract/commit/505c714f87c19db6514c08a1e91296cac78db2f2))

  ## Summary The high-level layer, meaning the entry points a user calls to work with the CROSS platform, was spread over three top-level packages: `registry/`, `submission/` and `release/`. This branch moves them into one package, `crosscontract/services/`, with one subpackage per job: `reader/`, `submitter/` and `package_creator/`. It also introduces `CrossReader` as the new name of `CrossRegistry`, which stays available as a subclass. Closes #128.

  ## Changes
  - **New `crosscontract/services/` package**
  - `registry/` → `services/reader/`. `registry.py` becomes `reader.py`; the `variables/` subfolder moves with it.
    - `submission/submitter.py` → `services/submitter/`.
    - `release/data_package/` → `services/package_creator/`.
  - `services/__init__.py` exports `CrossReader`, `CrossRegistry`, `CrossSubmitter` and `create_data_package`. Each subpackage exports only its own names.
  - **`CrossReader`**
  - The implementation class is renamed `CrossRegistry` → `CrossReader`. `class CrossRegistry(CrossReader)` remains as a plain subclass, with no warning yet; that comes in #132.
  - User-facing docstrings and warning/error messages now say "reader" instead of "registry", e.g. the `filters` deprecation hint now reads `reader['…'].get_data(...)`.
  - `create_data_package` and the `_resolve_resource` helpers are typed `CrossReader`. The parameter keeps its name `registry`, so keyword callers don't break.
  - **Imports no longer go through the package root.** `reader.py`, `base_variable.py` and `data_variable.py` imported `CrossClient` via `from crosscontract import CrossClient`; they now import it from `crosscontract.crossclient`.
  - **Exports**
  - Removed with no shims: `crosscontract.registry`, `crosscontract.submission` (including its re-exports of `SubmissionContract`, `SubmissionHandler`, the Excel readers and the exceptions) and `crosscontract.release` (including its re-exports of the release specs).
  - The root keeps every name it exported before, now importing each from its home package, and adds `CrossReader`.
  - `create_data_package` is deliberately not exported from the root. Import it from `crosscontract.services`.
  - `main_dev.py` now imports `create_data_package` from `crosscontract.services`.
  - **Docs**
  - The API reference and guides use `crosscontract.services.*` and `CrossReader`. The mkdocs navigation says `CrossReader`.
  - `reference/release.md` addresses `create_data_package` by its full module path. The function shares its module's name, so the shorter path made mkdocstrings render the module instead of the function.
  - The registry tutorial notebook (`notebooks/registry_tutorial.ipynb`) uses `CrossReader` / `my_reader`. Only cell sources changed; outputs are not re-run.
  - New section in `docs/client/index.md` on validating a bundle against a local `SubmissionContract`. This guidance was only in the removed `crosscontract.submission` docstring.
  - **Context**
  - CLAUDE.md describes `services/`. The import graph now ends `… ← crossclient ← services`, and the naming notes now cover three `submission` packages and two `services` packages; the `release` note is gone.
  - CONTEXT.md renames the domain term **Registry** → **Reader** and drops the note that the Reader may gain write paths.
    - New ADR 0013 records the decision and the rejected names.
  - The docs-overhaul PRD gets a note on the moved paths, and its mkdocstrings guidance no longer points at `crosscontract.release`.

  ## Testing
  - Tests moved to `src/tests/services/{reader,submitter,package_creator}/`. Only import paths and mock targets changed. The three new test folders got `__init__.py` files, matching the other test folders.
  - Tests that checked the removed re-exports were deleted or now compare the root export with the home package's.
  - New tests: `test_registry_is_a_reader`, which checks `CrossRegistry` is a `CrossReader`, and `src/tests/services/test_exports.py`. The latter checks that `CrossReader` is exported from the root and that `create_data_package` is in `services` but not in the root.
  - Full test suite, ruff, mypy and the docs build pass locally.

  ## Notes for reviewer
  - **Breaking change for deep imports.** Anyone importing from `crosscontract.registry`, `crosscontract.submission` or `crosscontract.release` must switch to `crosscontract.services` or the root. Nothing changes for root imports.
  - **Name clash with `crosscontract.crossclient.services`.** That package is the transport layer, which users reach as `client.contracts` / `client.submissions`, not by import path. The clash is documented in CLAUDE.md.
  - **Tests still use `CrossRegistry`.** Switching them to `CrossReader`, adding the `FutureWarning`, and possibly renaming the `registry` parameter of `create_data_package` happen in #132.
  - **Older ADRs** (0003, 0007, 0010–0012) keep the old paths as historical records. ADR 0013 notes the move.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.32.0 (2026-10-18)

### Refactoring


- **move release specs into contracts/release** ([`1d707f0`](https://github.com/sweet-cross/crosscontract/commit/1d707f0a3db2aa33b7e197738c2aa0b555dab9d3))

  ## Summary This moves the release specs (`CrossDataPackageReleaseSpec`, `CrossDataResourceReleaseSpec`, `DataInstructions`) from `release/data_package/` into the declarative layer at `contracts/release/`. cross_back can then parse, validate and store release specs without importing the client-side release execution, which depends on `CrossRegistry` and therefore on `crossclient`. It follows the pattern #120 set for the submission specs. The release execution stays in `release/data_package/` and keeps running against the registry. Closes #127.

  ## Changes
  - **Spec moved unchanged.** `release/data_package/release_specification.py` is renamed to `contracts/release/release_specification.py` with no content change (a 100% rename; the relative imports resolve to the same targets). The old module is deleted, with no shim.
  - **Exports:**
    - `crosscontract.contracts.release` exports all three classes.
  - `crosscontract.contracts` and the top-level `crosscontract` now export both specs.
      `DataInstructions` is not exported there.
  - `crosscontract.release` and `crosscontract.release.data_package` still re-export both
      specs and `create_data_package`.
  - **Execution imports.** `create_data_package.py`, `_resolve_resource.py` and `_resolve_package.py` now import the specs from `...contracts.release`. They don't
    change otherwise.
  - **Tests:**
  - `test_release_specification.py` moves to `src/tests/contracts/release/`.
  - `conftest.py` and `test_create_data_package.py` in `src/tests/release/data_package/`
      import from the new location.
  - A new `TestExports` class in `test_release_specification.py` checks that both specs are the same class at every package that exports them, and that `DataInstructions` is exported from `crosscontract.contracts.release` but not from `crosscontract.contracts`.
  - **Docs:**
  - The `DataInstructions` entry in `docs/reference/release.md` points at
      `crosscontract.contracts.release`.
  - New ADR 0012 records that `contracts/` is now the declarative layer, and why the
      execution does not move yet.
  - The **Release spec** entry in CONTEXT.md notes that the spec is declarative and can be
      parsed without the platform.
  - The CLAUDE.md architecture section gets a new `contracts/release/` entry, a renamed `contracts/` heading, and an updated `release/data_package/` section and import-graph sentence. A new "Two packages named `release`" note under Key design patterns tells `crosscontract.contracts.release` (the specs) apart from `crosscontract.release` (the
      adapter).
  - The module docstrings of `_standards/frictionless/metadata.py` and `descriptors.py`
      now point at `crosscontract.contracts.release` instead of
      `crosscontract.release.data_package`.
  - The open docs-overhaul WP5 task lists `contracts/release/release_specification.py` as
      its source of truth.

  ## Testing The existing spec tests moved along with the module, and the release tests import the specs from the new location. The full test suite, the linters and mypy passed locally after the code move. They have not been rerun since. The later commits change documentation and add the `TestExports` class, which has not been run yet; only the pre-commit hooks (ruff import checks and formatting) passed on them. `mkdocs build` has not been run either, so the new `DataInstructions` path in `docs/reference/release.md` is unchecked.

  ## Notes for reviewer
  - **Breaking change.** The import path `crosscontract.release.data_package.release_specification` is gone, which is why the title is `refactor!:`. Because the version is below 1.0, this bumps the minor version. Every package-level import path still works. `DataInstructions` was importable only from the removed module, so import it from `crosscontract.contracts.release` now.
  - **No new dependency direction.** Nothing under `contracts/` imports `crossclient`, `registry` or `release`. The moved module imports only `_helpers`, `_standards`, `constants` and `transformations`, which `contracts/` was already allowed to import.
  - **Deferred.** Moving release execution to `handlers/release/` needs two refactors first: running it against a `ContractResolver` instead of `CrossRegistry`, and moving the data shaping (filters, dimension aggregation, labels) out of `registry/variables/`. ADR 0012
    records this. It is a separate issue.
  - **CONTEXT.md.** The new sentence describes the spec in domain terms rather than naming `contracts/release/`, because the glossary contains no module paths anywhere.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.31.0 (2026-10-17)

### Refactoring


- **bundle every exception class in crosscontract.exceptions** ([`b7a44fa`](https://github.com/sweet-cross/crosscontract/commit/b7a44fa01ee81abedab0acfaf929f1d28df25ffb))

  ## Summary Every exception class now lives in the top-level `crosscontract.exceptions` package. Before this change, `SchemaValidationError` was in `contracts/schema/exceptions/` and the `CrossClientError` family in `crossclient/exceptions/`, so `exceptions/` had to import from `contracts/` and sat in the middle of the import graph. Now `exceptions/` imports nothing from the rest of the package and is a base layer next to `constants`, so any layer can raise or catch any exception. `raise_from_response` stays in `crossclient/`, since it is transport. The classes are moved unchanged. Closes #126.

  ## Changes
  - **`SchemaValidationError`** moved unchanged, together with its pandera report parser and `CHECK_COLUMNS_PATTERN`, from `contracts/schema/exceptions/validation_error.py` to `exceptions/schema_exceptions.py`. `contracts/schema/exceptions/` is deleted. `contracts/schema/__init__.py` and `validate_dataframe.py` import the class from `crosscontract.exceptions`.
  - **The `CrossClientError` family** moved unchanged from `crossclient/exceptions/exceptions.py` to `exceptions/client_exceptions.py`. The family is `CrossClientError`, `ValidationError`, `RequestValidationError`, `UnprocessableEntityError`, `AuthenticationError`, `PermissionDeniedError`, `ResourceNotFoundError`, `ServerError` and `ConflictError`.
  - **`raise_from_response`** moved from `crossclient/exceptions/exception_factory.py` to `crossclient/exception_factory.py`. With the classes gone, the `crossclient/exceptions/` subpackage held only the factory plus re-exports, so it is deleted.
  - **`crosscontract.exceptions`** now exports all twelve classes. `submission_exceptions.py` imports `SchemaValidationError` relatively, so the package imports nothing from the rest of `crosscontract`.
  - **Internal imports** in `crossclient/services/` take the classes from `crosscontract.exceptions` and `raise_from_response` from `crossclient.exception_factory`. `contract_resource.py` and `handlers/submission/submission_handler.py` also take `SchemaValidationError` from `crosscontract.exceptions` now, so each file imports its exceptions from one place.
  - **Tests** follow the move:
  - `test_validation_error.py` → `tests/exceptions/test_schema_exceptions.py`.
    - `test_exceptions.py` → `tests/exceptions/test_client_exceptions.py`.
    - `test_exception_factory.py` → `tests/crossclient/`.
  - Deep imports in the remaining tests now use `crosscontract.exceptions`, and so does the `SchemaValidationError` import in `test_submission_exceptions.py` and `test_contract_resource.py`.
  - **Docs:**
  - The API reference points at `crosscontract.exceptions.schema_exceptions`.
  - The client tutorial (`notebooks/client_tutorial.ipynb`) imports `ConflictError`, `PermissionDeniedError` and `ValidationError` from `crosscontract.exceptions`. Only the two import lines changed; the outputs were not re-run.
  - In CLAUDE.md, the `exceptions/` section lists all three modules, the `crossclient/` section describes `exception_factory.py`, and the import graph is `constants, exceptions ← transformations ← contracts ← handlers ← crossclient ← submission`.
    - ADR 0011 gets an amendment recording the new layering.
  - The docs-overhaul plan (`.ai-context/prds/docs-overhaul.md`, issues `03-contracts.md` and `04-client-and-registry.md`) points at the new module paths.

  ## Testing
  - Existing tests are moved and pointed at the new paths. No behaviour changed, so no new behaviour tests.
  - Added `test_exported_from_all_paths` in `test_schema_exceptions.py`. It checks that `crosscontract`, `crosscontract.contracts`, `crosscontract.contracts.schema` and `crosscontract.exceptions` all expose the same `SchemaValidationError` object.
  - Added `test_imports_nothing_from_the_rest_of_the_package` in `tests/exceptions/test_exceptions_package.py`. It parses every module in `exceptions/` and fails on any import of `crosscontract` and on any relative import that reaches outside the package.
  - The full suite passed after each of the two moves. It has not been re-run since the factory move, so the docs commit (`31ced9f`), the import consolidation and the new layering test are untested. `mkdocs build` has not been run.

  ## Notes for reviewer
  - **Breaking: removed import paths.** Code that imported from `crosscontract.crossclient.exceptions`, `crosscontract.crossclient.exceptions.exceptions`, `crosscontract.crossclient.exceptions.exception_factory` or `crosscontract.contracts.schema.exceptions` must switch to `crosscontract.exceptions`, or to `crosscontract.crossclient.exception_factory` for `raise_from_response`. These paths keep working: `crosscontract`, `crosscontract.contracts`, `crosscontract.contracts.schema` (for `SchemaValidationError`) and `crosscontract.submission` (for the submission exceptions). Below 1.0 this bumps the minor version.
  - **Dropping `crosscontract.crossclient.exceptions` departs from #126's acceptance criteria**, which listed that path as kept. No downstream repo uses it. Its only use in this repo, the client tutorial, is switched over here. cross_back only uses the deep `contracts.schema.exceptions` path, which sweet-cross/cross_back#532 switches to `crosscontract.exceptions`. That issue is blocked by this release.
  - **`exceptions/` is a base layer, but it does depend on pandas and pandera.** `SchemaValidationError` carries the pandera report parser. That parser's `CHECK_COLUMNS_PATTERN` reads the message format that the checks in `contracts/schema/validation/checks/` write (`Columns '<cols>' in check '<label>' …`), so the format is now shared across two layers. CLAUDE.md and ADR 0011 say to change both together.
  - **Possible name confusion:** `crosscontract.exceptions.ValidationError` (the client's 422 error) now sits next to `SchemaValidationError` and `TargetValidationError`, and shares its name with pydantic's `ValidationError`. It is not renamed here.
  - **Docs reference:** only the existing `SchemaValidationError` entry was repointed. The client and submission exceptions still have no reference entry.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.30.0 (2026-10-17)

### Features


- **add CrossSubmitter.submit and move submission execution to handlers/** ([`2058ca9`](https://github.com/sweet-cross/crosscontract/commit/2058ca906e93a6a383bdf6283d63401cdce72fa7))

  ## Summary Implements #122: a data provider can now submit a delivered bundle to the CROSS platform, validated locally first so errors surface before upload rather than as a rejected submission. On the way, submission execution moves out of `crosscontract.submission` into a new offline `handlers/` package, the low-level `SubmissionContractResource` takes over validating and uploading (as `ContractResource` does for contracts), and `CrossSubmitter` becomes a thin, name-based pass-through. Validation defaults now match cross_back's ingest pipeline.

  ## Changes
  - **New layering** (ADR 0011): `constants ← transformations ← contracts ← exceptions ←
    handlers ← crossclient ← submission`.
  - `handlers/submission/` (new): `SubmissionHandler` and the Excel bundle readers `read_excel_bundle(_bytes)`, moved from `submission/`. Depends only on `contracts`, `transformations` and `exceptions`; reaches the platform only through the
      `ContractResolver` protocol.
  - `exceptions/` (new top-level): `TargetValidationError` and `UnclaimedRowsError`, moved from `submission/exceptions.py`. Interim: the remaining exceptions follow in #126.
  - `crossclient/` keeps transport only. `crosscontract.submission` holds `CrossSubmitter`
      plus re-exports.
  - **Full validation on the handler**: `SubmissionHandler.validate_submission(resolver, ...)`
    runs the bundle against its own `tableschema`, then unclaimed rows (`UnclaimedRowsError`), then every target, stopping at the first failure. Extraction runs
    on the bundle as delivered, not the coerced frame.
  - `check_existing_primary_key` now defaults to `False` (other checks stay on), as in cross_back: the stored keys still include the rows a resubmission replaces under its
      `replace_key`. Duplicates within a target are still caught.
  - The `validate_references` pre-check is dropped; an unresolvable target contract surfaces in the target step as an uncollected `ValueError`. The platform enforces the
      `replace_key` declaration when the submission contract is created.
  - **Resource** (`SubmissionContractResource`):
  - `validate_submission(df, ...)` runs the handler on the stored contract with a
      `CrossContractResolver`.
  - `submit(df, filename=None, validate=True) -> Submission` validates with the defaults, then serializes the bundle as delivered to parquet and uploads it. `filename` is a stem (`.parquet` appended); the default is the contract name plus a UTC timestamp.
  - **Service**: private `SubmissionContractService._upload_submission(name, file, filename)` posts a file (`bytes | BinaryIO`) unchanged to `POST /submission/contract/{name}/data`; the platform reads the format from the filename extension. Reusable by `submit_file`
    (#119).
  - **Submitter** (`CrossSubmitter`): `submit(name, df, filename=None, validate=True)` replaces the `NotImplementedError` stub; `validate_submission(name, df, ...)` now takes a submission contract's **name** (breaking) and passes through. The submitter no longer
    holds its own resolver.
  - **Public surface**: `Submission` is now exported from `crosscontract` and `crosscontract.submission`. Package-level imports from `crosscontract` and `crosscontract.submission` still work through re-exports; the old module paths are
    gone (see Notes for reviewer).
  - **Docs and decisions**: new ADR 0011; ADRs 0007 and 0010 marked superseded in part; CONTEXT.md entries (Submitter, Submission handler, Submission validation, Unclaimed rows) and the CLAUDE.md architecture section rewritten; the deprecated TODO.md entry for the submission docs page removed. The docs page is still tracked by WP6 of the docs-overhaul PRD, which now carries a note on what this PR changes, and its task
    `06-submission.md` has updated sources of truth.

  ## Testing
  - Moved the handler, reader, granularity and target-validation tests to `src/tests/handlers/submission/` and the exception tests to `src/tests/exceptions/`,
    unchanged apart from imports.
  - New `test_validate_submission.py`: step order and short-circuiting, per-target collection, uncollected wiring errors, flag forwarding and defaults, extraction on the
    raw bundle — all against a mocked `ContractResolver`, no HTTP.
  - Resource tests: `validate_submission` delegation (stored contract, client resolver, flags); `submit` ordering, no upload on any validation failure, `validate=False`, parquet round-trip of the delivered frame (dtypes intact, never the coerced one),
    filename stem and timestamped default.
  - Service tests (respx): one file part with filename and bytes unchanged (bytes and `BytesIO`), `Submission` returned, 404/403/409 mapped to client errors.
  - Submitter tests: fetch by name and pass-through for both methods.
  - Public-surface tests for `crosscontract.exceptions`, `crosscontract.handlers` and the
    re-exports from `crosscontract.submission`.
  - New shared helper `bound_arguments` in `src/tests/conftest.py` binds a mock's recorded call to the real signature, so assertions don't depend on positional vs keyword use.

  ## Notes for reviewer
  - **Breaking**: `CrossSubmitter.validate_submission` takes a name instead of a
    `SubmissionContract`. A local contract is now validated with
    `SubmissionHandler(contract, df).validate_submission(resolver)`. With
    `major_on_zero = false`, the `!` in the title yields a minor bump.
  - **Breaking**: the modules `crosscontract.submission.submission_handler`, `crosscontract.submission.excel_processing` and `crosscontract.submission.exceptions` are removed. Import from `crosscontract.submission` (or `crosscontract`) instead, or from the new homes `crosscontract.handlers.submission` and `crosscontract.exceptions`.
  - **Behaviour change**: `check_existing_primary_key` defaults to `False` on all `validate_submission` methods. Collisions with rows stored by *other* submissions are
    no longer caught locally.
  - `submit` has no per-check flags by design; custom checks go through
    `validate_submission`, then `submit(..., validate=False)`.
  - `SubmissionHandler` now owns policy (it raises on unclaimed rows in `validate_submission`); `unclaimed_rows()` and `validate_targets()` still only report.
  - Four packages are now named `submission` (`contracts`, `handlers`,
    `crossclient.services`, top-level); see CLAUDE.md.
  - cross_back imports `SubmissionHandler`, the readers and the exceptions through `crosscontract` / `crosscontract.submission`, which still re-export them.
  - Out of scope: `submit_file` (#119), waiting for processing to finish, moving the remaining exceptions (#126), merging `CrossSubmitter` into `CrossRegistry`.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>

  Co-authored-by: Copilot Autofix powered by AI <175728472+Copilot@users.noreply.github.com>



## v0.29.0 (2026-10-16)

### Features


- **add SubmissionContractService and SubmissionContractResource to CrossClient** ([`16eaa17`](https://github.com/sweet-cross/crosscontract/commit/16eaa17a980774db9309d55e05fe3a03f27f6531))

  ## Summary Adds a client for the backend's `/api/v1/submission` endpoints, so submission contracts can be managed and submissions followed from Python without raw HTTP calls. `client.submissions` is a `SubmissionContractService`, built like `ContractService`. It returns `SubmissionContractResource` handles and `Submission` models. As a preparatory refactor, the contract client moves into `crossclient/services/contract/`, mirroring the new `crossclient/services/submission/`.

  Closes #121.

  ## Changes
  - **`crossclient/services/submission/`** (new):
    - `SubmissionContractService` and its endpoints:

  | Method | Endpoint |
      |---|---|
      | `create(contract)` | `POST /submission/contract`, then `get` |
      | `get(name)` | `GET /submission/contract/{name}` | | `overview(project_name)` | `GET /submission/contract?project_name=` → DataFrame |
      | `delete(name)` | `DELETE /submission/contract/{name}` | | `set_allow_submissions(name, allow)` | `PUT /submission/contract/{name}/allow-submissions` |
      | `get_submission(uuid)` | `GET /submission/{uuid}` → `Submission` | | `list_submissions(name)` | `GET /submission/contract/{name}/data` → `list[Submission]` |

  All paths are under `/api/v1` and were checked against the deployed OpenAPI spec. The list endpoints send no `limit`, so one request returns every item. Every response goes through `raise_from_response`.
  - `SubmissionContractResource`: a read-only handle holding `name`, `project_name`, `allow_submissions` and the parsed `SubmissionContract`. `title`, `description` and `tags` are read from the contract. Its methods are `set_allow_submissions`, `delete`, `refresh` and `submissions()`. It has no validate, submit or upload method.
  - `schemas.py`: `SubmissionContractEntryPayload`, which parses the read response, and `Submission` with a `SubmissionState` literal, mirroring the server's `SubmissionResponse`.
  - **Wiring:** `CrossClient.submissions`. `SubmissionContractService`, `SubmissionContractResource` and `Submission` are exported from `crossclient.services` and `crossclient`.
  - **Refactor:** `contract_service.py`, `contract_resource.py` and `resolver.py` move to `crossclient/services/contract/`. The public import paths (`crossclient.services.X`, `crossclient.X`) are unchanged. Only the full module paths change, e.g. `crossclient.services.contract_service`. Their tests move from `tests/crossclient/contracts/` to `tests/crossclient/contract/`.
  - **Docs:**
    - `docs/reference/client.md` renders the three new classes.
  - CLAUDE.md describes `services/contract/` and `services/submission/`, and the name-clash note now covers three packages named `submission` (specification, low-level client, high-level execution).
  - **Housekeeping:** removes the completed `.ai-context/prds/validation-architecture.md` and repoints ADR 0005's link to it at ADR 0006.

  ## Testing
  - New `src/tests/crossclient/submission/`:
  - **`test_schemas.py`**: parsing the payload and the `Submission` model, with every state and an unknown one.
    - **`test_submission_resource.py`**, against a mocked service:
      - `from_response` and read-only properties;
  - each method forwarding to the service, including `refresh` replacing the state and raising on a name mismatch;
  - `set_allow_submissions` leaving the flag unchanged when the service raises.
    - **`test_submission_service.py`**, with respx:
  - `create` sends a POST then a GET, the resource reflects the GET, and a failed POST skips the GET;
      - `overview` sends `project_name` and no `limit`;
      - the exact PUT body, and listing with an empty page;
      - 404/403 mapping on `get` and `get_submission`;
      - `client.submissions` is wired.
    - **`conftest.py`** holds the shared server-response builders.
  - The moved contract tests were repointed to the new module paths, including the two `patch(...)` targets.
  - Full `uv run pytest`, `ruff check` and `mypy` pass.

  ## Notes for reviewer
  - **`create` makes two requests.** The POST response (`SubmissionContractMetaDataResponse`) carries no `contract`, so the resource is built from a follow-up `get`. If the POST succeeds and the GET fails, `create` raises although the contract exists.
  - **No `get_list`.** The list endpoint returns metadata only, so `overview(project_name)` returns a DataFrame instead of resources. An `overview` of a project without submission contracts is an empty DataFrame with no columns.
  - **`delete` raises on 404**, unlike `ContractService.delete`, which silences it.
  - **PUT uses `client.request("PUT", ...)`.** `CrossClient` has no `put` helper.
  - **Out of scope:**
  - The upload (`POST /submission/contract/{name}/data`) and whether it is public or private move to the follow-up (#122).
  - Downloading a submission's file needs a backend endpoint first: sweet-cross/cross_back#531, then #124 here.
  - **New `src/tests/crossclient/__init__.py`.** Without it, pytest couldn't import the new shared `conftest.py` helpers. The test modules under `tests/crossclient/` are now named `tests.crossclient.…`.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Copilot Autofix powered by AI <175728472+Copilot@users.noreply.github.com>


### Refactoring


- **separate submission specs from their execution** ([`176bb29`](https://github.com/sweet-cross/crosscontract/commit/176bb29a125b54936cc3adefabcaa33cb184bb47))

  ## Summary Prepares the client-side submission work (#121, #122) by making the import graph run one way: `constants` ← `transformations` ← `contracts` ← `crossclient` ← `submission`. A `SubmissionService` in `crossclient/` has to parse a `SubmissionContract`. As long as the contract lives in `submission/`, which imports `crossclient` for `CrossSubmitter`, the two packages would import each other. This branch moves the declarative submission specs below the client and leaves only their execution in `submission/`. Closes #120. No behaviour changes. Every crosscontract import path that cross_back uses keeps working; the paths this branch removes are listed under "Public paths".

  ## Changes
  - **Constant:** `CONTRACT_NAME_PATTERN` moves from `contracts/contracts/base_contract.py` to a new, dependency-free `crosscontract/constants.py`. `base_contract.py`, `release_specification.py`, `fetch_spec.py` and `target.py` import it from there. This
    removes the only import from `transformations/` into `contracts/`.
  - **Excel specs and reader → `transformations/excel/`:**
  - `specs.py` (`ExcelProcessor`, `ExcelSheet`, `WideLayout`) is moved unchanged.
  - New core `read_excel_workbook_bytes(processor, field_names, data)` holds the former reader body and `_clean_sheet`. It takes a processor and field names instead of the contract.
    - `submission/excel_processing/` is flattened into the module `submission/excel_processing.py`. It keeps `read_excel_bundle_bytes(contract, data)` and `read_excel_bundle(contract, filename)` with unchanged signatures. They raise on a
      missing `excel_processor` (same message) and delegate to the core.
  - **Submission contract and extraction specs → `contracts/submission/`:**
    - `submission_contract.py` and `extraction/` are moved with history.
  - The contract imports `CrossContract`/`ContractResolver` relatively (`from ..contracts`)
      and `ExcelProcessor` from `crosscontract.transformations.excel`.
    - New `contracts/submission/__init__.py` exports `SubmissionContract`, `ExtractionInstructions` and `Target`. `contracts/__init__.py` also exports
      `SubmissionContract`.
  - `submission/__init__.py`, `submitter.py`, `submission_handler.py` and `excel_processing.py` import from `crosscontract.contracts.submission`.
  - **Public paths:**
  - `SubmissionContract` is importable from `crosscontract`, `crosscontract.submission`
      and now `crosscontract.contracts` (all the same class).
    - Removed: `crosscontract.submission.extraction`, `crosscontract.submission.submission_contract`, the spec models under `crosscontract.submission.excel_processing`, and `CONTRACT_NAME_PATTERN` from `crosscontract.contracts.contracts.base_contract`. Only this repo's own code used them; I checked which crosscontract names cross_back imports, and none of these is among them.
  - **Docs:**
    - New ADR 0010 records the spec/execution split.
  - ADR 0004 gets dated "Superseded" notes on its intro and its "`submission/` is
      top-level" bullet.
  - CLAUDE.md has new `contracts/submission/` and `transformations/excel/` entries. The `submission/` section now covers execution only, the import order is stated as a rule, `CONTRACT_NAME_PATTERN` points to `constants.py`, and a new bullet covers the two
      `submission` packages.
  - The `crosscontract.submission` package docstring now describes execution only.

  ## Testing
  - Tests are moved to mirror the new layout:
  - `transformations/excel/test_specs.py` and `test_processing.py`: the melt and clean
      behaviour now runs directly against the core reader.
  - `submission/test_excel_processing.py`: the wrapper tests (exports, a long and a wide sheet through the wrapper, missing `excel_processor`, the file path reader).
    - `contracts/submission/test_submission_contract.py` and `contracts/submission/extraction/test_extraction_instructions.py`, together with `example_submission.yaml`, which only the contract test loads. Both new folders get an
      `__init__.py`, like `tests/contracts/schema/`.
  - The fixtures and helpers both test folders share (`contract`, `contract_a`, `contract_c`,
    `target_contract`, `resolver_returning`, `resolver_for`) move from `tests/submission/conftest.py` to the root `src/tests/conftest.py`. pytest only provides fixtures from conftests in the test's own folder or above, and this way neither test folder imports from the other. `bundle` and the `bad_contract_*` fixtures stay in
    `tests/submission/conftest.py`, the only place that uses them.
  - Full `uv run pytest`, `ruff check` and `mypy` pass.
  - Import direction was checked by grepping each package's imports. Re-exports were checked by importing `SubmissionContract` from all three paths and comparing identity.

  ## Notes for reviewer
  - **ADR 0007 is deliberately not superseded,** although #120's text says so. `CrossSubmitter` stays in `submission/` and still imports `crossclient`, so 0007's placement still holds. It becomes partly outdated with #121/#122 (`client.submissions`).
  - **There are now two packages named `submission`:** `crosscontract.contracts.submission` (specs) and `crosscontract.submission` (execution). This is accepted and documented in
    ADR 0010 and CLAUDE.md.
  - **The root `conftest.py` now holds a `contract` fixture** (a `SubmissionContract`). Test
    modules that define their own `contract` fixture still override it.
  - **`uv.lock`** only syncs the project's own version entry (0.26.1 → 0.28.0), a side
    effect of `uv sync`. It is not a dependency change.
  - **Out of scope:**
    - Restructuring `release/` along the same lines.
  - The CSV reader (#119), whose location in `transformations/` this branch prepares.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)





## v0.28.0 (2026-10-11)

### Refactoring


- **remove the SQLAlchemy adapter and the sqlalchemy dependency** ([`5986183`](https://github.com/sweet-cross/crosscontract/commit/5986183189a4c93a87ac8af88ce8322ee9e4d74a))

  ## Summary `TableSchema.to_sa_table()` and the `SQLAlchemyPostgresAdapter` behind it had no callers left. Only crosscontract's own tests used them. The CROSS backends now build their `dct_*` tables with their own column builder. Even so, every install of crosscontract pulled in `sqlalchemy`, and with it `greenlet`. This branch deletes the adapter and its public entry points, and drops `sqlalchemy` from the runtime dependencies. This is a breaking change for anyone who still calls the removed API.

  ## Changes
  - **Removed public API**
    - `TableSchema.to_sa_table()`.
  - `convert_schema_to_sqlalchemy`, previously re-exported from `crosscontract.contracts.schema`.
  - `SQLAlchemyPostgresAdapter`, previously exported from `contracts.schema.adapters`.
  - **Deleted modules**
    - `contracts/schema/adapters/sqlalchemy_adapter.py`.
    - Its test module `test_sqlaqlchemy_adapter.py`.
    - The `TestToSaTable` class in `test_schema.py`.
  - **Dependencies**
    - `sqlalchemy>=2.0.45` is removed from `[project].dependencies`.
  - `uv.lock` is regenerated. The only packages that leave the lock are `sqlalchemy` and `greenlet`, since nothing else depended on either.
  - **`AbstractAdapter.convert_schema`**
  - Its default body (`return cls(schema).convert(...)`) is now a bare `pass`, matching `convert()`.
  - The SQLAlchemy adapter was the only subclass that reached the old body, through `super().convert_schema(...)`. `PydanticAdapter` and `PanderaAdapter` each override `convert_schema` and never call `super()`. Without this change the line would be dead and show up as uncovered.
  - The class itself stays. It is still the base of both remaining adapters, and `PanderaAdapter` inherits its `__init__`.
  - Its docstring gains the `Args:` and `Returns:` sections the docstring convention requires.
  - **Docstrings and docs**
  - SQLAlchemy mentions are removed from the `contracts/schema` module docstring and the `AbstractAdapter` docstring.
  - The `contracts/schema` module docstring now names `convert_schema_to_pydantic` as the only re-exported convenience.
    - `docs/index.md` no longer lists SQLAlchemy as a dependency.
  - **Project context**
  - `.claude/CLAUDE.md` no longer lists `to_sa_table()` or the `SQLAlchemyPostgresAdapter`.
  - The docs-overhaul PRD and its issue `02-landing-and-contributing.md` drop SQLAlchemy from the dependency list the landing page must name.

  ## Testing
  - The author reported the test suite, `ruff check` and `mypy` green after the `AbstractAdapter.convert_schema` change to `pass`.
  - The `convert_schema` docstring edit came after that run and was not re-checked.
  - A grep for `sqlalchemy` and `to_sa_table` across `src/`, `docs/`, `pyproject.toml`, `uv.lock`, `README.md`, `.claude/CLAUDE.md` and `.ai-context/` finds nothing.
  - The CI test jobs install only `-e . --group test` and ignore the lock (#114). A leftover `sqlalchemy` import anywhere in `src/` would therefore fail them.

  ## Notes for reviewer
  - **Release.** Removing public API is breaking, hence the `!` in the title. Because `major_on_zero = false`, the release tool bumps the version from 0.26.1 to 0.27.0, not to 1.0.0.
  - **Downstream check.** I searched the local clones of every repo under `~/git` that depends on crosscontract, including `.py` files and notebooks:
  - No repo calls `to_sa_table`, `convert_schema_to_sqlalchemy` or `SQLAlchemyPostgresAdapter`.
  - `cross_back` and `cross_back_new` build their `dct_*` tables with their own `core/services/contract/data_table_columns.py`, and both declare `sqlalchemy` in their own `pyproject.toml`. Neither is affected.
  - **Migration.** Anyone outside these repos who called `to_sa_table()` has to build the table themselves. The backend's `data_table_columns.py` shows how. The removed method added a surrogate `_id` integer primary key, and used `dct_<name>` as the default table name.
  - **Left unchanged.** `CHANGELOG.md` and `.github/PRs/clean_dependencies.md` still mention SQLAlchemy. Both are history, so they stay as written.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>

  > **BREAKING CHANGE:** `TableSchema.to_sa_table()`, `convert_schema_to_sqlalchemy` and `SQLAlchemyPostgresAdapter` are removed, and `sqlalchemy` is no longer installed with crosscontract.



## v0.27.0 (2026-10-11)

### Features


- **add an Excel reader that melts a workbook into the long submission bundle** ([`e629c49`](https://github.com/sweet-cross/crosscontract/commit/e629c498605f42726c5d2a6d269023f88985781c))

  ## Summary #111 lets a `SubmissionContract` declare an Excel bundle's sheets and which of them are laid out wide (`excel_processor`). This branch adds the reader that carries that declaration out. It turns a workbook into the one long `pd.DataFrame` the contract's `tableschema` describes, so the client and `cross_back` go through the same conversion. The reader is a pure conversion: it reshapes, it does not validate values. Closes #112.

  ## Changes
  - **Restructure:** `submission/excel_processor.py` becomes the package `submission/excel_processing/`.
  - `specs.py` holds `ExcelProcessor` / `ExcelSheet` / `WideLayout`, moved unchanged.
    - `processing.py` holds the reader.
    - `SubmissionContract` and the tests import from the new package.
  - **`read_excel_bundle_bytes(contract, data: bytes)`:** the core, for `cross_back`, which receives uploads as bytes.
    - Reads with pandas' `calamine` engine and parses the workbook once.
  - Listed sheets are matched by exact name. A listed sheet missing from the workbook is skipped, because providers may submit only part of the sheets. Unlisted sheets are ignored.
    - The first row of every sheet holds the column headers.
    - Each sheet is cleaned first by `_clean_sheet`:
      - rows that are entirely blank are dropped;
  - columns with a blank header (`Unnamed: N`) are dropped if they hold no data, and raise if they do.
    - A long sheet is then taken unchanged.
    - A wide sheet is melted:
  - `id_vars` = the sheet's columns that are `tableschema` fields, excluding `header_field`;
  - every other column becomes a `header_field` value, and its cells become `value_field` values.
  - Blank cells are kept as rows with a missing value, and headers are not converted.
    - Sheets are concatenated in the order the contract lists them.
    - Raises `ValueError` when:
      - the contract has no `excel_processor`;
      - none of the listed sheets is in the workbook;
      - a column with a blank header holds data;
  - a wide sheet has a header equal to `value_field` (checked before melting, so the error names the sheet).
  - Raises `python_calamine.CalamineError` when the bytes cannot be read as an Excel workbook.
  - **`read_excel_bundle(contract, filename)`:** a thin path wrapper for the client that reads the file and delegates to the bytes reader.
  - Both readers are exported from `crosscontract.submission`.
  - **Dependencies:**
    - `python-calamine` is added as a **core** dependency.
  - `openpyxl` is added to the `test` group only, to build test workbooks.
  - **Docs and context:**
    - CLAUDE.md describes `excel_processing/`.
  - The task files for this issue are in `.ai-context/issues/excel-reader/`, and the finished #111 task files are removed.

  ## Testing
  - New `test_processing.py`. Workbooks are built in memory, and the tests cover:
    - a long sheet passing through unchanged;
  - a full-frame check of a wide melt, so each cell lands in the row of its id values and header, blanks included;
    - int headers left as `int`;
  - unlisted sheets ignored, missing sheets skipped, exact (case-sensitive) name matching;
    - concatenation order and a fresh index;
    - each error;
  - a header equal to `header_field` being melted, not used as an id column;
    - a misspelled id column becoming a header value;
    - the path wrapper with `Path` and `str`, and a missing file.
  - `_clean_sheet` is tested directly, plus an end-to-end wide workbook with a spacer column and an empty row.
  - `test_specs.py`, the moved spec tests, now has docstrings.
  - The test suite, mypy and ruff pass.

  ## Notes for reviewer
  - **This departs from the original issue in places.** The issue was updated to match:
    - calamine is a core dependency, not an `openpyxl` extra;
  - there is a path wrapper, and the bytes core is `read_excel_bundle_bytes`;
    - missing listed sheets are skipped instead of rejected;
    - a wide header equal to `header_field` is valid data, not an error.
  - **The import path changed.** `crosscontract.submission.excel_processor` (released in 0.26.0) is gone. The spec models are now under `crosscontract.submission.excel_processing`. If `cross_back` already imports from the old path, it needs updating when it bumps.
  - **Silent skips are possible.** Exact name matching combined with skipping missing sheets means a tab named `Costs` when the contract lists `costs` is skipped without an error. This is deliberate and covered by a test.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.26.1 (2026-10-11)

### Bug fixes


- **declare pyyaml and drop ruff, pre-commit and jsonschema from runtime dependencies** ([`f6f1c33`](https://github.com/sweet-cross/crosscontract/commit/f6f1c33d4f881eeeede93c7ba9c50e033c922d11))

  ## Summary `ruff` and `pre-commit` were listed as runtime dependencies, so every user install pulled in the dev tooling. This branch moves them to the `dev` group. That change exposed a hidden bug: `crosscontract._helpers._io` imports `yaml`, but `pyyaml` was never declared. Users only had it because `pre-commit` depends on it. `pyyaml` is now a runtime dependency. `jsonschema` is removed as well: nothing in `src/` has imported it since #68, yet every install pulled it in along with `attrs`, `referencing`, `rpds-py` and `jsonschema-specifications`. Anyone who relied on `crosscontract` to install `ruff`, `pre-commit` or `jsonschema` must now install them directly. CI also changes so that the test jobs install the package the way a user would, which means a missing runtime dependency fails the tests instead of being covered up.

  ## Changes
  - **Runtime dependencies**
    - Removed `ruff`, `pre-commit` and `jsonschema`.
    - Added `pyyaml>=6.0.3`.
  - **Dependency groups**
    - New `test` group: `pytest`, `respx`, `polyfactory`, `coverage`.
  - `dev` includes `test` via `{include-group = "test"}` and now also holds `ruff` and `pre-commit`, so `uv sync --group dev` installs the same set as before.
  - **CI test matrix** (`test_and_coverage.yml`)
  - Each Python version gets a fresh venv and runs `uv pip install -e .
  --group test`. This resolves from `pyproject.toml` instead of `uv.lock`, and installs no dev tooling that could supply a missing runtime dependency.
  - Both `uv run` calls use `--no-sync`, so they don't sync the venv back to the lock.
  - **Lowest-versions script** (`scripts/test_lowest_versions.sh`): installs `--group test` instead of `--group dev`, for the same reason.
  - **`uv.lock`**: regenerated. `jsonschema` stays in the lock because the `dev` group's Jupyter packages depend on it.

  ## Testing
  - Locally, a fresh Python 3.11 venv with `uv pip install -e . --group test` installed 39 packages and ran the full suite: 1179 passed. The install resolved newer versions than the lock has (e.g. pandera 0.34.1, sqlalchemy 2.1.4, pyarrow 26), so it really did ignore the lock. This run predates the `jsonschema` removal.
  - Not run: the updated CI workflow and `scripts/test_lowest_versions.sh`.

  ## Notes for reviewer
  - The `pre-commit` job still uses `uv sync`. It's now the only CI job that runs against `uv.lock`.
  - `pythonpath = "src"` means tests import the source tree, not an installed wheel. CI now checks the declared dependencies, not what the built wheel contains.
  - Follow-ups not done here:
    - `numpy` is imported directly but only comes in through pandas.
  - The header comment in `test_and_coverage.yml` still says "Python 3.12 and 3.13", but the matrix runs 3.11 to 3.15.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.26.0 (2026-10-11)

### Features


- **add an excel_processor section to SubmissionContract** ([`a009abb`](https://github.com/sweet-cross/crosscontract/commit/a009abba7572c5fb690059c71677df5add838096))

  ## Summary CROSS will accept Excel submission bundles in which a single workbook mixes long sheets with wide sheets (e.g. one column per year). The layout cannot be inferred from a Submission Contract's `tableschema`, so the contract now declares it: an optional `excel_processor` section lists the workbook's sheets by fixed name and marks each wide sheet with the field spread across its headers and the field held in its cells. This PR adds the declaration and its validation only. The reader that melts a workbook is #112.

  Closes #111.

  ## Changes
  - **New models** in `submission/excel_processor.py`:
    - `WideLayout(header_field, value_field)`: the two fields must differ.
    - `ExcelSheet(name, description=None, wide=None)`:
  - `name` is non-empty and not stripped, because it must match the workbook's sheet name exactly;
      - a sheet without `wide` is long.
    - `ExcelProcessor(sheets)`:
      - at least one sheet;
  - sheet names are unique case-insensitively, matching Excel, which cannot hold `Costs` and `costs` together.
    - All three models reject unknown keys.
  - **`SubmissionContract`:**
    - new optional `excel_processor: ExcelProcessor | None = None`;
  - new validator `_check_wide_fields`, which rejects a wide sheet whose `header_field` or `value_field` is not a `tableschema` field, naming the sheet and the unknown fields.
  - **Backwards compatibility:** contracts without the section validate as before. `to_server()` is unchanged and now emits `excel_processor: null` for them, which is accepted because no contracts are stored server-side yet.
  - **`CLAUDE.md`:** the `submission/` architecture section lists `excel_processor.py`.
  - **Planning:** task files for the three work packages in `.ai-context/issues/excel-processor/`.

  ## Testing
  - New `test_excel_processor.py` covers:
    - a valid example;
    - long sheets with and without a description, and a wide sheet;
  - rejected: equal header and value fields, an empty name, an empty `sheets` list, duplicate names (including names differing only in case), and unknown keys at each level.
  - `test_submission_contract.py` covers:
    - the section being optional;
  - a wide sheet whose fields exist in the tableschema, alongside a long sheet;
  - unknown header field, value field, or both, rejected with the sheet named;
    - `from_server(to_server())` round trips with and without the section.
  - `example_submission.yaml` now carries one long and one wide sheet, so the existing YAML round-trip test covers the section too. A new test checks that the example's sheets load.
  - `ruff`, `mypy` and `pytest` pass.

  ## Notes for reviewer
  - The section's shape is the format `cross_back` and contract authors will write, so the naming and nesting are the part that is expensive to change later:
  - `excel_processor` / `sheets` / `wide` / `header_field` / `value_field`;
  - `wide` is its own model so the header and value fields are always declared together.
  - Sheets are keyed by fixed name on purpose. Template sheet names become part of the contract.
  - No reader, no `openpyxl` dependency and no docs here. The reader is #112, and the docs will be a separate issue covering the submission work as a whole.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.25.0 (2026-10-01)

### Features


- **add a required replace_key to SubmissionContract** ([`8c507c0`](https://github.com/sweet-cross/crosscontract/commit/8c507c070a97e031863f8ab01b20ec596bb6572d))

  ## Summary

  A Submission Contract can be shared by several teams, typically one per model, and the backend cannot tell which team a user belongs to — the team has to be identified by the data. `replace_key` declares the columns whose values identify a submitter's slice, so a resubmission replaces exactly that slice in every target, including targets the new bundle leaves empty. Inferring the previous submission from primary-key overlap fails when keys change (a renamed scenario, say) and leaves stale rows behind. The replace itself is performed by `cross_back`, which uses the key values to find the uuid of the last submission; this package only declares the field and validates it.

  Closes [#108](https://github.com/sweet-cross/crosscontract/issues/108).

  ## Changes

  - **`SubmissionContract.replace_key: list[str] | Literal["all"]`**, required. A column list scopes the replace; `"all"` replaces everything previously submitted under the contract. The columns name the *target* contracts as they land after extraction, not the submission's own `tableschema`, since transformations may rename bundle columns.
  - **`_validate_replace_key`** rejects an empty list and names any duplicated columns in
    the error.
  - **`validate_references`** now also checks, for a column list, that every target's contract declares each column. Only presence is checked — see the note on the nullability hole below. Declaration failures join the existing unresolved-contract errors in the one aggregate exception; an unresolved contract is reported as unknown
    only, without the column check running against `None`.
  - **`CrossSubmitter.validate_submission`** docstring updated: the pre-flight contract check now covers the replace key as well as resolution, and its `ValueError` says so.
  - Test fixtures carrying a `SubmissionContract` updated for the now-required field, and `.ai-context/prds/cross2025_submission.yaml` given `replace_key: [model,
    scenario_group]` so the reference campaign file still validates.

  ## Testing

  `TestReplaceKey` (9 tests, 13 cases) covers the field: both forms accepted, omission / explicit `None` / empty list / duplicates / a bare column string rejected, and round trips through `model_dump` and `to_server`/`from_server` for both forms. `TestValidateReferencesReplaceKey` (8 tests) covers the target checks: the passing case, `"all"` skipping the check, a missing column, a declared-but-optional column *accepted*, every offending target reported, every offending column named, an unresolved contract skipping the column check, and both error kinds in one exception. `example_submission.yaml` carries the list form so the YAML/JSON round-trip tests exercise the branch `"all"` does not.

  ## Notes for reviewer

  - **The design deviates from the issue text.** The issue proposes `replace_key: list[str] | None = None`, with `None` meaning "replace everything this contract wrote". That was rejected: the destructive setting must not be reachable by omission. `[]` was rejected as the spelling for it on the same grounds — a falsy value that reads like "no key" to a human. Hence a required field with an explicit `"all"`. Append-only ("never replace") is deliberately not expressible; it is not a case the platform handles. The issue's acceptance criteria are therefore met in substance, not
    literally.
  - **Breaking**: the field is required, so any code or YAML constructing a `SubmissionContract` must now supply it. No submission contracts exist server-side
    yet, so there is nothing to migrate. PR title must stay `feat!:` so
    python-semantic-release cuts the right bump.
  - **Presence only, and the hole that leaves.** An earlier revision also required each key column to be declared `required` in the target contract. Dropped: it is a hard rule to impose on contract authors for a property only `cross_back` can say it needs, and it rejected the idiomatic shape where a key column is declared through the target's `primaryKey` without an explicit `constraints.required`. The cost is that an optional key column can arrive null — or be absent from the bundle altogether, since step 1 enforces presence only for required columns — so a submission can pass every check here while carrying nothing that identifies its slice. Closing that belongs at data-validation time (does the extracted frame actually carry the key values?), not in `validate_references`, which sees declarations only. Left open pending one answer from the `cross_back` side: whether the submission lookup compares key tuples null-safely. If it does not, a null key tuple makes a submission un-replaceable and its rows orphan.
  - **No per-target opt-out.** A target whose contract legitimately has no team column — a shared dimension, say — makes the contract unauthorable under a scoped key. That is intended for now; a `Dimension` target will always fail a scoped key, since its
    template declares only `id`/`level`/`parent_id`/`label`/`description`.
  - **Nothing stops a submitter putting another team's key value in their bundle** and so wiping that team's rows. That is authorization and belongs in `cross_back`, not here.
  - One nit left deliberately: `_validate_replace_key` is named `_validate_*` where the
    other four validators in the file are `_check_*`.
  - No docs changes: there is no submission docs page, and `docs/reference/` has no submission entry. `replace_key` should be covered when that page is written.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)


### Continuous integration


- **build docs from the release tag** ([`76371de`](https://github.com/sweet-cross/crosscontract/commit/76371deba09aef98415fa623175cfd5322dd7f07))

  ## What

  - `deploy_docs.yml`: pass the existing `ref` input to `actions/checkout`. It was declared but never used.
  - `release_main_branch.yml`: pass the tag from `resolve_version` to `deploy_docs` as `ref`, and add `resolve_version` to its `needs` so the output is available.

  ## Why

  Docs were always built from the commit that triggered the workflow, not from the tag that was published to PyPI. On a routine push to `main` the two have the same tree, so nothing visibly broke. They differ when:

  - `Release Main Branch` is dispatched manually with an older `version`: PyPI publishes that tag, but the docs came from the current branch.
  - `Build and Deploy Docs` is dispatched from `dev`: unreleased docs go live.

  An empty `ref` (manual `Build and Deploy Docs` dispatch) still falls back to the selected branch, so that path behaves as before.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.24.1 (2026-09-25)

### Bug fixes


- **report missing key values as None and require pandera>=0.33.1** ([`dee01cc`](https://github.com/sweet-cross/crosscontract/commit/dee01cc13501b8fa09195ac825b5dc13a7a38932))

  ## Summary Closes sweet-cross/crosscontract#103. When a key or reference check fails, the error report's `failure_case` is a tuple of the row's key values. A missing value inside that tuple came out as `nan` or `<NA>` instead of `None`, so `to_list()` was not JSON-safe: `json.dumps(..., allow_nan=False)` fails on it. The existing cleanup only replaces `NaN` when it fills the whole cell, not when it sits inside a tuple. The branch also moves the lock to pandas 3 and raises the pandera floor to 0.33.1. pandas 3 is where the issue first appeared, for `str` key columns. A new CI job tests the lowest allowed versions of the direct dependencies.

  ## Changes
  - **Missing key values as `None`:** `SchemaValidationError._lookup_values_pandas` now replaces any missing scalar (`NaN`, `pd.NA`, `NaT`) with `None` while it builds the key tuples. `errors`, `to_list()`, `to_pandas()` and `TargetValidationError.to_list()`
    all read these rows, so the fix reaches every one of them.
  - **Dependencies:** the pandera floor rises from `>=0.28.1` to `>=0.33.1`. The pandas floor stays at `>=2.3.3`. The lock moves to pandas 3.0.6 and pandera 0.33.1, and
    `pytz` drops out of the lock. The dev-only `pandas-stubs` rises to
    `>=3.0.5.260914` to match pandas 3.
  - **Why not a lower pandera floor:** pandera 0.30.0 stores the schema in `df.attrs`. When one of our DataFrame-level checks fails, pandas compares those `attrs` while concatenating the failure cases. That compares the checks, which fails for our check classes, so the check is reported as crashed and `to_list()` then raises. 0.33.1
    keeps the schema out of `attrs`. The lowest-versions run caught this.
  - **Lowest-versions testing:** `scripts/test_lowest_versions.sh` builds a separate `.venv-lowest` on Python 3.11 with the lowest versions `pyproject.toml` allows for the direct dependencies, and runs pytest (extra arguments go to pytest). It leaves `.venv` and `uv.lock` untouched. A new `test-lowest` job in `test_and_coverage.yml` runs the same script. Only direct dependencies are held at their minimums;
    transitive ones resolve to the newest compatible release on each run.
  - **pandera 0.33 behaviour change:** in non-lazy mode, a column that isn't in the schema (under `strict=True`) now raises `SchemaErrors` instead of `SchemaError`. `TestStrictMode.test_extra_column_fails` now accepts either one. Production code was
    already fine, because `validate_dataframe` catches both.
  - **`.claude/CLAUDE.md`:** `.ai-context/TODO.md` is marked deprecated. Deferred work
    the user wants kept goes to `.ai-context/ideas/` as a draft PRD.

  ## Testing
  - New `TestMissingKeyValues` in `test_validation_error.py`:
  - A missing primary-key value in a `string`, an `integer` and a `datetime` column.
      Each asserts `failure_case == (None,)` and that
      `json.dumps(to_list(), allow_nan=False)` succeeds.
  - A composite key over a `string` and an `integer` column, with the missing value in either position. Only the missing value becomes `None`; the other is kept.
    - A key over a `list` column still reports `([1],)`.
  - Before the fix, running the missing-key cases through the real validation path gave
    `(nan,)` for the `string` key and `(<NA>,)` for the `integer` key.
  - The full suite passes on the lock (pandas 3.0.6, pandera 0.33.1) and with `scripts/test_lowest_versions.sh` (pandas 2.3.3, pandera 0.33.1, Python 3.11).

  ## Notes for reviewer
  - **`is_scalar` guard:** the fix checks `pd.api.types.is_scalar(v)` before `pd.isna(v)`. A key can be a list column, and `pd.isna` on a list returns an array, so without the guard building the report would fail with a `ValueError`.
  - **The bug predates pandas 3:** nullable-integer and float key columns already produced `<NA>`/`nan` on pandas 2. pandas 3 extended it to `str` columns.
  - **Not fixed here:** key tuples can still hold numpy scalars such as `np.int64`, because integer fields are coerced to nullable `Int64`, whose values iterate as numpy scalars. stdlib `json` can't serialise these. Plain cells don't have this problem, because `to_dict()` converts their values to Python types. The `to_list()`
    docstring still makes no promise of strict JSON safety.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)


### Documentation


- **fix repository link and show the package version in the docs footer** ([`9629c8c`](https://github.com/sweet-cross/crosscontract/commit/9629c8c01cc6f1c495d56aa79654cba061301a75))

  ## Summary The docs header's repository link pointed at the docs site itself (`https://sweet-cross.github.io/crosscontract`), so clicking it just reloaded the docs. The site also showed no version anywhere. This branch fixes the link and shows the version the docs were built from in the footer. It also fixes a docstring that produced the only warning in the docs build.

  This is WP1 of a staged docs overhaul. The branch also adds the PRD and the task files for the remaining work packages.

  ## Changes
  - **Repository link:** `repo_url` in `mkdocs.yml` now points to
    `https://github.com/sweet-cross/crosscontract`.
  - **Edit link target:** `edit_uri` now targets `dev` instead of `main`. The theme's edit button stays **off**, so readers see no change. The setting only matters if the button
    is turned on later, and then edits land on `dev`, which PRs target.
  - **Version in the footer:** the new MkDocs hook `scripts/set_docs_version.py` reads `project.version` from `pyproject.toml` with `tomllib` at build time. It sets `copyright`, which Material renders in the footer as e.g. `crosscontract v0.24.0`. If a `copyright` is ever configured in `mkdocs.yml`, the version is appended to it instead of replacing it. A missing `pyproject.toml` or `project.version` fails the build.
  - **Docstring fix:** in the `TableSchema.to_pandera_schema` docstring, the type of `foreign_key_values` was wrapped over two lines. griffe could not parse the entry, which caused a build warning and dropped the argument from the rendered API reference. The type now fits on one line as `dict[tuple[str, ...], list[tuple]] | None`, which keeps it within the 88-character limit. Only the docstring changed; no code did.
  - **Planning files:**
  - `.ai-context/prds/docs-overhaul.md`: the PRD for the docs overhaul, covering WP1–WP6.
  - `.ai-context/issues/docs-overhaul/02–06`: one task file per remaining work package.
      WP1's task file was removed, because this branch implements it.

  ## Testing
  - `uv run mkdocs build` finishes with no warnings. Before this change it showed the one
    griffe warning described above.
  - Checked the built HTML:
    - The header links to `https://github.com/sweet-cross/crosscontract`.
    - The footer reads `crosscontract v0.24.0`.
  - Not checked:
    - The build failing when the version is missing.
    - The served site itself, including the repository widget.
  - No ruff, mypy, or pytest run.

  ## Notes for reviewer
  - **Two version numbers can appear.** Now that `repo_url` points at GitHub, Material's repository widget in the header shows the latest *GitHub release*, fetched in the reader's browser. Releases are cut on `dev`, so the widget can be ahead of the deployed docs, which are built from `main`. The footer is the authoritative version: it is read from the checked-out ref at build time. The PRD accepts the widget as it is rather than
    hiding its version with a theme override.
  - **`uv.lock` is stale on `dev`.** It still records `crosscontract` as 0.23.0. Running `uv sync` or `uv run` rewrites it to 0.24.0. Those rewrites were deliberately kept out
    of this PR.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>



## v0.24.0 (2026-09-25)

### Features


- **condense validation error reports with max_errors** ([`f0b02d1`](https://github.com/sweet-cross/crosscontract/commit/f0b02d1a7dfa9f4de3bb339b5e02793f55aa4c8c))

  ## Summary `SchemaValidationError.to_list()` returns one row per failing cell, so one bad value repeated across a large upload produces a huge report. cross_back has been shortening these reports with its own `_condense_schema_errors`, which depends on this repo's row keys and sort order. This PR moves that logic into crosscontract as an opt-in `max_errors` keyword on `SchemaValidationError` and `TargetValidationError`. The default output is unchanged. The PR also includes a small fix that silences a pandas `FutureWarning` in the empty-string parser.

  ## Changes
  - **`SchemaValidationError.to_list(max_errors=None)` / `to_pandas(max_errors=None)`**
    - `None` returns the full report exactly as before.
  - With an integer, rows sharing `(schema_context, column, check, failure_case)` merge into the first one. That row keeps its `index` (the first failing row) and
      gains a `count`.
  - At most `max_errors` distinct failing values are kept per `(check, column)`, whatever the `schema_context`. This includes the table-level key and hierarchy checks, which report one row per failing data row. Once the limit is reached, new values are dropped, while repeats of a kept value still add to its `count`.
  - A `failure_case` that can't be hashed (a `list` from a `ListField` check, or a key tuple holding one) is matched by its `repr`. The row keeps the original value.
    - Rows are copied, not modified, so the cached `errors` stay complete.
    - `max_errors < 1` raises `ValueError`.
  - `to_pandas` now wraps `to_list`, and its `# pragma: no cover` is removed.
  - **`TargetValidationError.to_list(max_errors=None)` / `to_pandas(max_errors=None)`** pass `max_errors` to each target's `SchemaValidationError.to_list`, so the limit applies per target. With three failing targets, a column can show up to three times
    `max_errors` values.
  - **Empty-string parser** (`PanderaAdapter.create_base_schema`): `df.replace("", np.nan)`
    becomes `df.mask(df == "")`.
  - On pandas 2.3.3, `replace` turned an all-null `object` column into `float64` and raised a deprecation `FutureWarning`; `mask` leaves the column's type alone.
  - The result doesn't change, because `coerce=True` converts the column to the
      field's type right afterwards.
    - This is also what pandas 3 does by default.
    - The now-unused `numpy` import is removed.

  ## Testing
  - `src/tests/contracts/schema/exceptions/test_validation_error.py`, new class `TestMaxErrors`:
    - default output unchanged;
    - merging, first `index`, `count` and order;
    - rows merge only within the same check;
  - the limit applies per check and column, and repeats of a kept value still count
      after the limit;
    - table-level errors are limited;
    - the guard rejects `max_errors` of 0 and -1;
    - `to_pandas` matches `to_list`;
    - the cached `errors` aren't modified.
  - Real validations through `TableSchema.validate_dataframe` cover:
    - `None`, `NaN` and `""` merging into one `None` row;
    - a repeated `ListField` violation (unhashable `list`);
    - a primary key duplicated three times, merged and limited.
  - A mocked failure value that is a tuple holding a list.
  - `src/tests/submission/test_exceptions.py`:
    - `TargetValidationError` default output unchanged;
    - limit applied per target;
    - `to_pandas` matches `to_list`.
  - `pytest`, `mypy` and `ruff` pass locally (pandas 2.3.3).
  - The full suite was also run against pandas 3.0.6 through a temporary `uv run --with "pandas>=3"` overlay: 1127 passed, with no warnings. That run came
    before the `mask` fix and the `TargetValidationError` changes.
    `uv.lock` still pins pandas 2.3.3.

  ## Notes for reviewer
  - **Output changes with `max_errors` set.** Rows gain `count`, and `index` is the first failing row rather than every failing row. That's why merging is opt-in: with no
    argument, callers such as notebook users still get every row index.
  - **`uv.lock`** changes only the project's own version (`0.22.0` → `0.23.0`). A local `uv run` synced it to the current release; it's unrelated to this feature.
  - **Not in this PR:**
    - The two `ListField` length checks are unnamed and both report `check == '<lambda>'`, so min- and max-length failures share one limit group.
  - Wider pandas 3 support: `pyproject.toml` has no upper bound on pandas, but
      mypy against pandas 3 stubs wasn't checked.
  - **Follow-up in cross_back:** once this is released from `main`, replace `_condense_schema_errors` with `e.to_list(max_errors=10)` in `validate_bundle`, and
    decide whether `contract_data.py` should do the same.

  🤖 Generated with [Claude Code](https://claude.com/claude-code)

  ---------

  Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>





## v0.23.0 (2026-09-13)

### Features


- **Always check primary keys within the data and validate submission target references** ([`71f42d5`](https://github.com/sweet-cross/crosscontract/commit/71f42d53deb6584c1cd8c200df14163ad3e75634))

  # feat: Always check primary keys within the data and validate submission target references

  ## Summary

  Server-side submission validation needs two things `crosscontract` could not provide. First, each target's rows must have unique, non-null primary keys without being compared against stored data — but `validate_data(check_existing_primary_key=False)` dropped the primary-key check entirely. Second, nothing verified that the contracts a Submission Contract's targets name actually exist: the inherited `validate_references` only walks foreign keys, which a bundle schema never declares, so it passed for any Submission Contract. This branch fixes both and has `CrossSubmitter` run the reference check first.

  ## Changes

  - **Primary key always checked within the data.** `BaseContract.validate_data` now passes `primary_key_values=[]` instead of `None` when stored keys are not requested, so `IsValidPrimaryKey` always runs for a contract with a primary key. The flag governs only the comparison with stored keys. Foreign-key and granularity checks are unchanged (still opt-in). The schema-level entry points (`TableSchema.validate_dataframe`, `to_pandera_schema()`) are untouched and still skip the key when called bare.
  - **`SubmissionContract.validate_references` override.** Resolves each target's `contract` by name, collects every unresolved one and raises a single `ValueError` in the same shape as `BaseContract.validate_references`. Checks existence only — not contract type or fields — and never reads data. `enforce_star_schema` is accepted for
    signature compatibility and has no effect.
  - **`CrossSubmitter.validate_submission` checks references first**, so a target naming a missing contract fails as a wiring error before the bundle is validated, listing all
    such targets rather than stopping at the first.
  - **Docs.** Docstrings in `base_contract.py` and `submitter.py` no longer say a `False` primary-key flag suppresses the check entirely. ADR 0006 carries an amendment for the primary-key change; `CONTEXT.md` updates the key-check relationship line, notes that Reference validation of a Submission contract covers its targets, and that a Contract
    resolver never supplies a Submission contract.

  ## Testing

  - `test_validate_data.py`: duplicate and null keys rejected with no resolver and with a resolver but the flag off (asserting the failure is the primary-key check); a contract
    without a primary key still accepts duplicates.
  - `test_validate_targets.py`: two bundle rows landing on one key in a target are rejected
    with the flag off.
  - `test_submission_contract.py`: all targets resolve (looked up by contract name, `get_data` never called); one and several unresolved targets reported; resolver errors
    propagate; `enforce_star_schema` has no effect.
  - `test_submitter.py`: an unresolvable target now stops before step 1.
  - Full test suite and mypy run green.

  ## Notes for reviewer

  - **Behaviour change for existing callers.** A bare `validate_data(df)` — and with it the client's `ContractResource.add_data(df)` — now rejects duplicated or empty/null primary keys that previously passed. Duplicates are never legitimate, so this is intended; it is released as `feat:` because `major_on_zero = false` would bump the same minor version
    either way.
  - A duplicate `Dimension` `id` is now reported twice by default (the field's `unique`
    constraint plus the primary key), as it already was with the flag on.
  - Primary-key uniqueness is per target's extracted rows, not across the bundle: the same key may appear in two targets; two bundle rows that collide in one target after
    transformation are rejected.
  - The planning PRD and task files under `.ai-context/` are removed before merge.



## v0.22.1 (2026-09-11)

### Bug fixes


- **read an empty string as a null when validating a DataFrame** ([`c9c9f99`](https://github.com/sweet-cross/crosscontract/commit/c9c9f998d3527274273403b4eb01e3ce7939a032))

  # fix: read an empty string as a null when validating a DataFrame

  ## Summary

  A tabular source carries no null of its own, so a missing value arrives as `""`. The pandera conversion judged that blank as a value, which made an optional field's own constraints reject it — most visibly a `Dimension`, whose root rows have an empty `parent_id` and so failed the template's `ID_PATTERN`. A blank in a numeric column had it worse: it never reached a check, failing dtype coercion first.

  This makes the empty string mean null, once, at the table level: the converted schema carries a parser that replaces `""` before coercion and before any column check runs.

  ## Changes

  - **`PanderaAdapter.create_base_schema` parses blanks to nulls.** A schema-level `pa.Parser` replaces `""` with `np.nan` on the whole frame — `pd.NA` does not survive coercion into a numpy `float64` column, so a `number` field would still have raised.
    Placing it on the `DataFrameSchema` rather than on each column is what makes it run
  *before* dtype coercion, so it covers numeric and datetime columns as well as strings.
  - **Every constraint follows from that one place.** `pattern`, `enum`, `minLength` and any constraint added later get the behaviour without their own exemption, and the
    field converters are untouched by this PR.
  - **A blank in a required field now reports as missing.** It fails `not_nullable`
    instead of as a constraint violation, which names the actual problem.
  - **Removed `-W ignore::DeprecationWarning` from pytest `addopts`**, so deprecations
    surface rather than being swallowed.
  - **Logged `missingValues` as follow-up work** in `.ai-context/TODO.md`.

  ## Testing

  - `TestBlankCells` in `test_integration.py` — a blank optional field passes as a null despite `minLength: 2`; it passes a `pattern`; a non-blank pattern violation still fails (the guard that the parser did not neuter the pattern); a blank required field fails, and a blank required string fails as missing rather than as a constraint violation; a blank numeric cell parses instead of raising a coercion error, over both
    `integer` and `number`.
  - `test_roots_with_a_blank_parent_pass` in `test_integration_dimension.py` — the
    motivating case, through `PanderaAdapter.convert_schema`.

  ## Notes for reviewer

  - **The first commit took a different approach and was reverted.** `90e9f88` appended an empty alternative to the compiled regex (`(?:{pattern}|)$`) for non-required string fields. That fixed `pattern` alone and would have needed a separate exemption in `enum`, and in `minLength` a hand-written lambda replacing `pa.Check.str_length` — losing the named check that `_reported()` and ADR 0006 rely on for per-rule failure reporting. `field_convertors.py` is back to its pre-branch state; the net diff does
    not touch it.
  - **The reading is not new.** `IsSubsetOf` already documents "an empty string is read as null" and `IsValidCrossDimension` already implements it as `notna() & (!= "")`. The converter was the outlier. Frictionless names the same idea `missingValues`, a
  **table-level** property defaulting to `[""]` — which is the argument for the parser
    sitting on the schema rather than in the field converters.
  - **`unique` does not follow.** pandera counts multiple `<NA>` as duplicates, so an optional unique column with two blanks still fails. Pre-existing — two genuine nulls
    fail the same way today — but it means "blank == null" is not total.
  - **The validated frame now comes back carrying nulls where blanks were.** Nothing changes on the wire: `ContractResource.add_data` validates and then uploads the
    original frame, not the validated one.
  - **`missingValues` is deferred, not forgotten.** The `""` token is hardcoded; the TODO entry covers carrying `missingValues` on the strict `TableSchema` so a contract can declare its own vocabulary, and the open question of whether it rides through
    `to_server`.
  - **Two changes are incidental to the fix**: the `uv.lock` version refresh (`0.21.0` → `0.22.0`, drift left by PSR bumping `pyproject.toml` only), and a `class Config` → `model_config = ConfigDict(...)` migration in `test_schema.py` — a pydantic deprecation that the `addopts` change surfaced. Say the word if either should come
    out.



## v0.22.0 (2026-09-10)

### Features


- **Reject fact data that reports a dimension member alongside its own descendants** ([`12d07fc`](https://github.com/sweet-cross/crosscontract/commit/12d07fcfa7559ec270a59998f28562e157dfc46d))

  # Reject fact data that reports a dimension member alongside its own descendants

  Base branch: `dev`.

  ## Summary

  A hierarchical `Dimension` is a strict tree whose members roll up without overlap ([ADR 0001](../../.ai-context/adrs/0001-dimensions-are-strict-trees.md)), and `IsValidCrossDimension` enforces that for the dimension table. Nothing enforced the corresponding invariant on the fact side: a ValueVariable could carry a row for `ch` *and* rows for `ch_ag` / `ch_other` under the same scenario and year, and summing the region column then double-counts. The dimension is valid; the data is not.

  This adds a validation check that rejects such an upload, replacing cleanup with prevention — `admin_tasks/delete_hierachy_duplicates.py` in the sibling `cross_back` repository exists to delete those rows after the fact. The rule: within one group of otherwise-identical rows, the members present must form an antichain. It is recorded as [ADR 0009](../../.ai-context/adrs/0009-fact-data-is-reported-at-one-granularity-per-group.md).

  ## Changes

  **The check** — `contracts/schema/validation/checks/hierarchy_checks.py`

  - `HasNoDescendantInGroup(BaseCheck)`: a column, its group columns, and a plain `dict` parent map. Sets rather than joins — each row marks the aggregates it is part of as covered within its own group, and a row fails when its own member is already marked.
    `O(rows x depth)`, with no `explode`/`merge`.
  - Reports the **aggregate** row, since that is the row a submitter removes. A member missing from the parent map passes, as does a null member; an empty-string parent ends a chain; a cyclic parent map terminates via a `seen` set rather than hanging.
  - `to_pandera()` is not overridden — one rule, one message. The message leads with `Columns '...'` so `SchemaValidationError` parses the columns back out and reports the
    offending row's values.

  **Derivation** — `adapters/pandera_pandas/adapter.py`, `schema.py`

  - `_derive_checks` gains `dimension_hierarchies: dict[str, dict[str, str | None]] | None`, keyed by the single referring column (**not** by `tuple(fk.fields)` like `foreign_key_values` — a qualifying foreign key always has exactly one field). Threaded
    unchanged through `convert`, `convert_schema`, `to_pandera_schema` and
    `validate_dataframe`.
  - Group columns are `primaryKey.fields` minus the judged column. A column the schema does not declare raises `ValueError` rather than failing later inside pandera.

  **Resolution** — `contracts/base_contract.py`

  - `validate_data` gains `check_dimension_granularity`. When set, and only for a `ValueVariableSchema`, `_resolve_dimension_hierarchies` resolves each single-column external foreign key and keeps those whose `tableschema` is a `DimensionSchema` — **not** `BaseDimensionSchema`, which also matches `FlexibleDimensionSchema`. An unresolvable
    contract raises, naming the column and the contract.
  - The parent map is read as `[reference.fields[0], "parent_id"]`, with nulls normalised so
    a root's parent reaches the check as `None`.

  **Entry points** — `crossclient/services/contract_resource.py`, `submission/`

  - `ContractResource.validate_dataframe` exposes the flag; `add_data` does not set it.
  - `SubmissionHandler.validate_target` / `validate_targets` and `CrossSubmitter.validate_submission` expose and forward it. The submitter defaults it
    **`True`**, beside the two key flags already `True` there.

  **Docs** — ADR 0009 (new), ADR 0001 (cross-link), the PRD, and eight task files under `.ai-context/issues/`.

  ## Testing

  `pytest`, `ruff` and `mypy` were run by the repository owner throughout; all green at each step. New tests:

  - `test_granularity_checks.py` — the predicate: the done-means pair, two models reporting at different granularities, siblings, transitivity through a missing level, `ch` + `ch_other`, unknown member, null member, null group column (a float `NaN`, the case that breaks tuple keys), empty-string parent, cyclic map, empty frame, single row, duplicate
    rows, multi-column group, and `to_pandera()`.
  - `test_adapter.py` — derivation: `None` derives nothing; the column, group and label; two columns into one dimension get a check each; an unknown column raises; both `convert`
    entry points thread the argument.
  - `test_validate_data.py` — resolution: the dimension is resolved and read, a `FlexibleDimension` never is, a `General` contract derives nothing, no resolver raises, the flag unset consults nothing, unresolvable raises, composite reference skipped.
  - `test_integration_granularity.py` — the assembled schema: the done-means pair, the parsed report naming the column and pointing at the `ch` row, and a frame breaking the primary key, a foreign key and granularity in one lazy run reporting all three.
  - `test_target_granularity.py` — the submission path inherits the check with no submission-specific code, keyed by target name. These caught a dropped forward in
    `SubmissionHandler.validate_target`, which is fixed here.

  ## Notes for reviewer

  - **The check is in-frame only.** A violation split across two uploads — aggregate stored, detail arriving now — is not caught. Deferred deliberately: it needs a second failure message (the "remove the aggregate row" remedy names a row not in the frame) and it depends on whether `_add_data` appends or upserts. Both questions are recorded in PRD §4.
  - **Two defaults, on purpose.** Off on the upload path so nothing an existing caller does starts rejecting; on for `validate_submission`. That asymmetry is the grace period, and it is why no warn mode was built — see ADR 0009's consequences before aligning them.
  - **`DimensionSchema` vs `BaseDimensionSchema`** is the trap worth checking in review. `dim_model` and `dim_scenario` are flat and referenced by nearly every ValueVariable, so the looser test would derive a check on almost every contract in the model. `ContractResource.is_dimension` still uses the looser test for its own purpose.
  - **Derivation is restricted to `ValueVariableSchema`** because the group is only sound where ADR 0008 forces every non-numeric field into the primary key. A `General` contract gets no check. The PRD originally justified the group differently, via duplicate primary keys; that argument is wrong when the dimension column is not the sole differentiator,
    and ADR 0009 records both the correction and what it replaces.
  - `PanderaAdapter._derive_checks` trusts the caller's column list — a direct caller of
    `to_pandera_schema` gets none of the qualifying logic above.
  - `.github/PRs/value_variables.md` is deleted here; it belonged to the previous PR.



## v0.21.0 (2026-09-09)

### Features


- **define a ValueVariable as a primary key plus numeric measures** ([`3698655`](https://github.com/sweet-cross/crosscontract/commit/36986552612be84beb7a311b2635e60e458f6c67))

  # feat: define a ValueVariable as a primary key plus numeric measures

  ## Summary

  `ValueVariableSchema` added nothing to `TableSchema` beyond its `table_type` discriminator — its body was a `todo`. A ValueVariable contract was therefore constructible with no primary key at all and with arbitrary non-numeric columns beside its values, which left the row identity to be guessed downstream (the admin script in the sibling `cross_back` repository reconstructs it as `[c for c in df.columns if c != "value"]`, relying on a column name no schema mandates).

  This branch makes the schema say what a fact table is: a primary key that identifies the row, plus one or more numeric measures, with no third kind of field. The identity becomes a declaration rather than an inference.

  **This is breaking for stored contracts.** ValueVariable schemas round-trip to the platform in full, so a stored contract violating a rule stops loading via `from_server`. The contract corpus was migrated ahead of this change; see Testing.

  ## Changes

  **The rule** — `src/crosscontract/contracts/schema/subschemas/value_variable.py`

  One `model_validator(mode="after")` enforcing three rules in order:

  1. a non-empty `primaryKey` is declared; 2. at least one field lies outside that key; 3. every field outside the key is of type `integer` or `number`.

  The type test is an allow-list of `{"integer", "number"}`, not a deny-list, so a future `FieldUnion` member is rejected outside the key until someone decides otherwise. Multiple offending fields are collected into one message rather than raising on the first. No other schema type changes behaviour — `TableSchema`, the two dimension schemas, and the `Submission` contract type (which resolves to the `General` table type) are untouched.

  **Decision record** — `.ai-context/adrs/0008-a-value-variable-is-keys-plus-measures.md`

  New ADR recording the three rules, why the identity is declared rather than inferred, and why the numeric rule costs nothing given that schema drift is not allowed: a non-numeric column cannot appear by accretion, only through a migration that backfills every row, so it is identity by construction. Records two rejections and several consequences — see Notes.

  **Glossary** — `.ai-context/CONTEXT.md`

  **ValueVariable** redefined as key plus measures; **Measure** and
  **Qualifier** added (a qualifier being a non-numeric key column referencing no dimension), plus a relationships entry stating that a key column is not necessarily a dimension reference, so "in the key" does not imply "safe to aggregate over".

  **User-facing docs** — `docs/contracts/`

  New *ValueVariable contracts* section in `contract_types.md` with the three rules, a table for deciding where a non-numeric column belongs, and a subsection on key columns not being dimensions. Also corrected two pre-existing errors on that page: the fact-table description asserted that non-measure columns reference dimensions (which this branch explicitly does not require), and the type list named three contract types out of five. `metadata.md` was missing `Submission` from the `contract_type` row.

  **Removed** — `.ai-context/prds/2026-09-08-value-variable-is-keys-plus-measures.md`, superseded by the ADR.

  ## Testing

  New `src/tests/contracts/schema/subschemas/test_value_variable.py`, one test per rule: the primary key requirement (parametrized over an omitted key and `primaryKey: []`, which must not diverge since the field has a `default_factory`), the at-least-one-measure rule (asserting both directions), and the numeric rule (parametrized over `string`, `datetime` and `list`, asserting the message names the offending field). The shared fixture keeps string and integer columns *inside* the key, so it doubles as the inside-the-key case.

  Three existing tests constructed non-conforming ValueVariables and were fixed: `test_contract_type_resolves_to_correct_schema` and `test_instantiated_subclass_schema_mismatch_raises_value_error` in `test_contract_types.py`, and `test_is_dimension_false` in `test_contract_resource.py`. The first took its schema from the module-level `data_base_contract`, which the `Submission` case also uses — and submission contracts reject a `primaryKey` — so the conforming schema was added as a parametrize column rather than by changing the shared fixture.

  Corpus audit: all 51 ValueVariable contracts in the local snapshot at `/Users/jan/git/data_model_tmp/data` conform to all three rules, with zero violations. Re-confirm against the live platform before merging, and check `cross_back` for server-side fixtures or seeded contracts that would now fail contract
  *creation*, since the server validates with these same models.

  ## Notes for reviewer

  - **Ordering across repositories.** The corpus and the platform must be correct before this ships, not after. That is the main scheduling risk and it is not enforceable from
    this repository.
  - **The uniqueness claim is stronger than what runs.** The definition says the key identifies a *unique* row, but the key checks are opt-in and off by default ([ADR 0006](../../.ai-context/adrs/0006-validation-is-a-set-of-check-objects.md)) — `to_pandera_schema()` called bare permits duplicate primary keys. So downstream code is now entitled to trust a declaration that nothing verifies on the ordinary path. This was raised and deliberately left out of scope as a validation question; the ADR records it
    as a consequence.
  - **The type rule has a blind spot.** An `integer` column wrongly left out of the key is, by rule 3, a valid measure, and no validator fires. Only the uniqueness check above would catch it. The rule catches non-numeric mistakes loudly and numeric ones not at all.
  - **No leniency door on `from_server`.** `Dimension` has a trusted-source path that strips and regenerates its rigid schema; ValueVariable has none, so a pre-migration document restored from a backup is unloadable. Deliberate by omission — worth a second opinion.
  - **`General` is now a permanent escape hatch.** A dataset with a non-numeric measured outcome can no longer be a ValueVariable, so this settles General's open deprecation
    question in favour of keeping it. Recorded in the ADR.
  - **Rejected: requiring key columns to reference a dimension.** A fourth rule was considered and rejected — a ValueVariable declares no foreign keys by requirement, and a qualifier is a legitimate permanent shape. The cost is that nothing distinguishes an
    aggregatable key column from one that is not.
  - **Title is `feat!:`** because stored contracts break. With `major_on_zero = false` this
    bumps 0.20.1 to 0.21.0 rather than 1.0.0.





## v0.20.1 (2026-09-07)

### Bug fixes


- **reject primary and foreign keys on submission contracts** ([`6507e22`](https://github.com/sweet-cross/crosscontract/commit/6507e229bfb382975e3d7cea9ea5931eb1516fb7))

  # fix: reject primary and foreign keys on submission contracts

  ## Summary

  `CrossSubmitter.validate_submission` forwarded `check_existing_primary_key` to step 1, where the bundle is validated against the submission contract's own schema. With a primary key declared on that schema, `BaseContract.validate_data` fired `_get_existing_values(resolver, self.name, ...)` — a `get_data` read against the submission contract itself. A submission contract is instructions, not a table: nothing is stored under its name, so the read fails with a `CrossClientError` instead of producing a validation verdict. A self-referencing foreign key hit the same path via `fk.reference.resource or self.name`.

  Rather than special-casing the call site, this rejects the declarations at construction: a `SubmissionContract`'s `tableschema` may declare neither `primaryKey` nor `foreignKeys`. Both lookups in `validate_data` are already guarded on the (now always empty) declaration, so `CrossSubmitter` needs no change — it keeps forwarding both flags verbatim and they are simply inert for step 1.

  **Breaking:** existing submission contracts declaring either key no longer construct.

  ## Changes

  - **`SubmissionContract` gains two `mode="after"` validators** — `_check_no_primary_key` and `_check_no_foreign_keys` — alongside the existing `_check_routing_column` and
    `_check_filters`.
  - **Docstrings corrected where the change made them false.** `validate_submission`'s two flag parameters claimed to cover "the submission contract in step 1, each target's contract in step 3"; they now apply to step 3 only. Its summary claimed "every step is checked against the platform" — step 1 no longer reaches it at all (and step 2 never did). `SubmissionContract`'s `tableschema`
    attribute states the restriction and where keys belong instead.
  - **Both submission YAMLs stripped of their keys** — the test fixture `src/tests/submission/example_submission.yaml` (a 6-column composite primary key) and the reference campaign file `.ai-context/prds/cross2025_submission.yaml` (a 10-column
    primary key plus three foreign keys into dimensions).
  - **Docs.** ADR 0004 amended, CONTEXT.md updated in three places (the
  **Submission contract** entry, **Submission validation**, and the summary bullet), and the
    `submission/` section of `CLAUDE.md`.

  ## Testing

  Two cases added to `TestSubmissionContract`, following the file's existing shape — `deepcopy(valid_data)`, inject the offending key, assert on a fragment of the validator's message. The foreign-key case uses an *external* reference (`dim_variable`) rather than a self-reference, since an external FK is the case that was previously legal and sensible, and so is the behaviour this PR actually removes. Both use a field that exists in the schema, so `ForeignKey`'s own validators cannot reject the input first and make the test pass for the wrong reason.

  **The suite is green on this branch.** The fixture edit is what unblocks it: `example_submission.yaml` is loaded by `TestRoundTrip` in `test_submission_contract.py`, which would otherwise fail at contract construction. The remaining submission tests build their contracts from inline dicts that declare no keys, so nothing else needed changing — including `test_submitter.py`'s assertions that both flags reach both steps with their values intact, since the submitter still forwards them untouched.

  ## Notes for reviewer

  - **The commit title must stay `fix!:` / `feat!:`.** It becomes the squash message PSR analyses on `dev`, and a plain `fix:` would ship a construction-time failure as a patch
    bump to anyone holding a submission YAML with keys.
  - **What is given up, deliberately.** A bundle primary key expressed something real — each delivered row is a distinct observation. That is now the target contracts' business: because the routing column is itself part of any identifying key, duplicated rows always land in the same target and are caught by that contract's own primary key — but only if it declares one, and only if the caller left `check_existing_primary_key` on. A caller passing `False` now has no duplicate detection anywhere in the pipeline. Stated in the docstring and in ADR 0004 rather than left to be discovered.
  - **Field-level constraints are untouched, `unique` included.** They are frame-local and never reach the platform, so they cannot reproduce the failure. External foreign keys
  *are* rejected even though they resolve to contracts that exist and the read would have worked — the same reference is declared by the target contract that owns the column,
    and a second copy on the bundle only invites drift.
  - **ADR 0004's inheritance bullet lost its stated rationale.** `SubmissionContract` inherits `CrossContract` "for `validate_references`'s star-schema default, which is correct here since a bundle's foreign keys all point at dimensions" — with no foreign keys, `validate_references` has nothing to validate. The decision still stands on the bullet's second half (the contract stays usable wherever a `CrossContract` is accepted); the amendment withdraws the first half explicitly rather than deleting it. Worth checking that reads the way you want, since it is the one place the change
    reaches beyond `submission/`.
  - **Two validators where one would do.** Pydantic stops at the first raising `mode="after"` validator, so splitting buys no extra reporting over one validator with two branches — it buys symmetry with `_check_routing_column` / `_check_filters`. Left
    as two deliberately; say so if you read them as one rule.
  - **Error message wording.** Both messages say the keys "belong to the contracts the targets name", matching the `tableschema` attribute docstring. Deliberately not "enforced at the target level": a bundle's key is not *relocated* — the target contracts declare their own, which may not cover the same columns — and the stronger phrasing reads as a promise that a 6-column bundle key is still checked somewhere.
  - **Not done here:** the same `fk.reference.resource or self.name` sharp edge still exists on non-submission contracts, where a self-referencing foreign key is legal. No
    longer reachable through this path. No TODO entry added, by request.





## v0.20.0 (2026-09-04)

### Features


- **Submission client** ([`cab143b`](https://github.com/sweet-cross/crosscontract/commit/cab143b844f5ad91bf9acde2e4ace03e9f790e41))

  Add CrossSubmitter, the provider-side entry point for submission validation Summary Changes Testing Notes for reviewer

  ​ Add ​CrossSubmitter​, the provider-side entry point for submission validation Summary Every step of a submission validation already worked and was publicly reachable, but nothing composed them — and the two steps most easily forgotten (the bundle's own schema, and rows no target claims) are exactly the two whose omission fails silently. This branch adds ​CrossSubmitter​, the write-side mirror of ​CrossRegistry​: hand it a ​​SubmissionContract​ and a delivered bundle and it runs the whole sequence against contracts fetched live from the platform. It also adds ​UnclaimedRowsError​, the exception step 2 needs, since an unclaimed row is silent data loss once the platform re-runs extraction server-side.

  ​​submit​ itself is an honest stub — the CROSS platform exposes no submission endpoint yet.

  Changes New ​CrossSubmitter​ (​submission/submitter.py​)

  Constructed exactly like ​CrossRegistry​ — from credentials or an existing ​​CrossClient​, no ​base_url​ — and builds its own ​CrossContractResolver​ over that client. No ​close()​ and no context manager: a client handed in is not the submitter's to close. ​​validate_submission(contract, df, ...)​ runs three steps in order, stopping at the first failure: the bundle against the submission contract's own schema, the bundle for unclaimed rows, then each target's extracted data against the contract it names. It returns step 3's result unchanged, keyed by target name. The ​check_existing_*​ flags default to ​True​ here, against the ​False​ used everywhere else in the package. Those defaults exist because a resolver is optional elsewhere; on the submitter one always exists. It matters — a ​False​ ​​check_existing_primary_key​ suppresses uniqueness entirely, not merely its stored-value half. Extraction runs on the bundle as delivered: step 1's coerced frame is discarded, because target filters match a column's string form and a coerced value can change which target claims a row. A ​SubmissionHandler​ is built per call and not retained. Imports ​CrossClient​ from ​crosscontract.crossclient​ rather than from the top-level package the way ​registry.py​ does, so the module does not depend on the order in which ​​crosscontract/__init__.py​ loads its subpackages. New ​UnclaimedRowsError​ (​submission/exceptions.py​)

  Carries the unclaimed rows as a ​pd.DataFrame​, not a count or a formatted string, plus ​to_list()​ / ​to_pandas()​. Mirrors ​TargetValidationError​, its sibling in the same module. Public surface

  ​​CrossSubmitter​ and ​UnclaimedRowsError​ are exported from ​crosscontract.submission​ and from the top-level package, both in ​__all__​. Docs and conventions

  ADR 0007 records why the submitter is named as it is, why it lives in ​submission/​ rather than in ​crossclient/​ or its own package, and the cost that decision accepts: ​​submission/​ is now the one domain package that imports the client layer. CONTEXT.md gains the Submitter term and sharpens Submission validation — the policy joining the steps is the caller's, and the submitter is the caller that makes it. CLAUDE.md's docstring convention now separates what a thing does from why it was built that way: rationale, rejected alternatives and sibling-class comparisons stay out of docstrings, while a consequence a caller must act on stays in. Written after a review turned up docstrings explaining decisions to people who only wanted to call the code. Testing New ​src/tests/submission/test_submitter.py​ (241 lines):

  Construction — credentials build a client, an injected client is used as-is and wins over credentials, incomplete credentials raise ​ValueError​, the resolver is wired to that client's ​contracts​ and is not a constructor parameter. Sequencing, which is the feature: each failure asserts the later steps were never reached, via spies, not merely that the right exception surfaced. Covers the happy path, a failing bundle (no handler is even built), unclaimed rows (targets never attempted), collected per-target failures, and an unresolvable target contract escaping uncollected as a wiring error. Flag forwarding — defaults and explicit values reach both step 1 and step 3. A regression test for feeding step 1's output into the handler: ​validate_data​ is patched to return a frame whose routing column is mangled and whose ​year​ has widened to ​float64​. If that frame reached the handler, no target would claim anything. ​​test_exceptions.py​ gains a ​TestUnclaimedRowsError​ class. Shared fixtures moved from ​​test_validate_targets.py​ into a new ​src/tests/submission/conftest.py​, now that two modules use them; the call sites in that module are unchanged.

  Notes for reviewer The step-2 ​KeyError​ is reachable, and is documented rather than closed. An earlier draft of this branch claimed ​SubmissionContract._check_filters​ made it unreachable and dropped the clause from the docstring. That was wrong: the validator checks that a filter column exists in the tableschema, not that it arrives in the bundle, and step 1 does not close the gap — ​BaseConstraint.required​ defaults to ​​False​, the field converter maps it onto ​pa.Column(required=...)​, and pandera treats a non-required column as allowed to be missing. So a bundle delivered without an optional filter column passes step 1 and raises a bare ​KeyError​ out of ​_mask_target​ in step 2 (and again in step 3). The clause is back in the ​Raises:​ block. Worth a decision: whether ​_check_filters​ should additionally require that every filter column carries ​required: true​, which would make the invariant real instead of documented. Left out here as adjacent work. One edge case from the plan is genuinely unreachable and deliberately untested. ​​ExtractionInstructions.targets​ carries ​min_length=1​, so a contract with no targets cannot be constructed. ​​validate_submission​ can raise ​CrossClientError​. The ​check_existing_*​ defaults make a platform read unavoidable on every call, and ​CrossContractResolver.get_data​ propagates client errors rather than swallowing them the way ​resolve​ swallows a missing contract. Now named in the ​Raises:​ block, so the four data-shaped exceptions no longer read as exhaustive. ​​submit()​ still has no ​-> None​ annotation, in line with the ~10 other unannotated methods in the package (​close​, ​clear_data_cache​, …). Its ​​NotImplementedError​ message now names the platform gap instead of restating the method name. No docs page. ​docs/​ covers ​CrossRegistry​ but nothing on the provider side. Deferred to ​.ai-context/TODO.md​ rather than expanding this branch. Repeated ​get_data​ calls across steps (once in step 1, once per target) are a known, accepted cost — no caching in this change. ​



## v0.19.0 (2026-09-02)

### Features


- **validate submission targets against the contracts they name** ([`ab01768`](https://github.com/sweet-cross/crosscontract/commit/ab01768197d225d5237b8a0723b4f14eacd0ccd3))

  # feat: validate submission targets against the contracts they name

  ## Summary

  `SubmissionHandler` could extract and transform a target's rows but not check them against the contract that target names, so the last step of ingesting a bundle sat with every caller. This branch adds that step at both grains: `validate_target` for one target, `validate_targets` for every target or a named selection. Across targets every failure is collected rather than stopping at the first, so a provider fixing a bundle sees all of it at once instead of one error per round trip.

  This withdraws the handler's former "no method runs every target" stance. That stance held while nothing consumed a loop; batch submission through the server is that consumer, and leaving the loop to callers would put the same three lines in every backend, tool and notebook. The decision the absent method was deferring is therefore made rather than dodged: failures are collected, with no `fail_fast` escape.

  ## Changes

  **Target validation on the handler**

  - `validate_target(target_name, contract=None, resolver=None, check_existing_primary_key=False, check_existing_foreign_key=False, lazy=True)` composes `get_target_data` with the contract's `validate_data` and returns the validated, coerced frame. A target claiming no rows validates like any other and
    returns an empty frame.
  - The contract arrives from the caller, directly or through a `ContractResolver`; the handler never constructs one, so it stays loadable and runnable with no platform connection. An explicitly passed contract wins over one the resolver would return, which lets a provider validate against a contract not yet on the platform.
  - Three wiring failures raise `ValueError` immediately: no contract and no resolver, a contract whose `name` does not match the target's, and a contract the resolver cannot supply. The last names both the target and the contract, so a failure inside a loop says which target sent you there. An unknown target name stays the `KeyError` that `get_target` already raises, keeping "no such target" distinguishable from "no such
    contract".
  - No guard was added for a `check_existing_*` flag set without a resolver — `validate_data` already raises there naming the contract and both remedies, and a
    second guard would produce two messages for one mistake.

  **Collecting across targets**

  - `validate_targets(resolver, targets=None, ...)` delegates per target and returns the validated frames keyed by **target name**, not by contract name: contract-uniqueness is a relaxable guard while a target's name is its identity, so a contract-keyed result
    would silently collapse two entries if that guard were ever relaxed.
  - Every target is attempted before anything is raised. Data failures are collected and raised together as `TargetValidationError`; wiring failures escape immediately and uncollected, because they mean the run is set up wrongly rather than that the rows are bad. The result is all-or-nothing — a partly successful run returns nothing.
  - `targets=None` means every target in declaration order, `targets=[]` means none. A subset asks the resolver only for the contracts it needs, so re-checking three fixed
    targets stays cheap on the wire.

  **`TargetValidationError`**

  - New `submission/exceptions.py`. Holds `dict[str, SchemaValidationError]` keyed by target name; `to_list()` flattens every sub-error's rows with a `target` key added, `to_pandas()` wraps that in a frame, and the message names the failing targets.
  - Deliberately not a `SchemaValidationError` subclass: that class wraps and parses a single pandera exception, while this one holds a mapping of already-parsed failures
    and parses nothing.
  - `to_list()` and `to_pandas()` mean the same thing on both classes; `errors` does not — a dict of exceptions here, a list of parsed failure rows there. The `Attributes:` block says so rather than renaming, keeping the flattening pair as the polymorphic surface a
    caller handling both exceptions can rely on.
  - Exported from both `crosscontract` and `crosscontract.submission`.

  **Resolver, renamed and exported**

  - `ClientContractResolver` → `CrossContractResolver`, now exported from `crosscontract.crossclient`. It was internal to `ContractResource`; callers need it to
    supply target contracts to `validate_targets`.
  - Docstrings state what the rename makes visible: it reaches the platform over HTTP and sees whatever the authenticated caller may read, and only a missing contract becomes `None` — a permission error or server failure propagates as the client exception.

  **Prose corrected where the code now contradicts it**

  - The `SubmissionHandler` class docstring no longer claims no method runs every target;
    the paragraph is rewritten to state the current shape.
  - CLAUDE.md's `submission/` section gains `submission_handler.py` and `exceptions.py`, both previously absent, and drops the "(later) the code that executes them" phrasing
    there and in `submission/__init__.py`.
  - CONTEXT.md's **Submission handler** entry is rewritten and a
  **Submission validation** entry added; ADR 0004 carries a dated amendment recording the withdrawn consequence and
    the decisions that replace it.
  - ADR 0005 carries a dated amendment for the resolver rename, so its two mentions of the old name still resolve for a reader. The PRD that names it is left alone as the
    historical record it is.
  - `.ai-context/TODO.md` loses its **Execution.** item — "hand the result to the named contract for validation" is exactly what this branch writes — and gains the deferred
    target-contract-existence check in its place.
  - `docs/reference/client.md` gains `CrossContractResolver`: that page enumerates its
    namespace's members, and the rename promoted the class into it.
  - Housekeeping: the previous branch's `.github/PRs/introduce_checks.md` is deleted, and
    `uv.lock` picks up the 0.16.2 → 0.17.0 bump already released on dev.

  ## Testing

  `src/tests/submission/test_validate_targets.py` (new, 575 lines) covers the three surfaces in four classes:

  - `TestValidateTarget` — the composition and its coerced result, contract precedence over the resolver (asserted with a resolver whose contract *would* fail, so a regression surfaces as a failure rather than a pass), resolver-only resolution, argument pass-through, and the empty-target case. Coercion is asserted by a changed
    dtype, not by the absence of an exception.
  - `TestValidateTargetGuards` — one test per wiring failure, including that an unknown target stays a `KeyError` and that a `check_existing_*` flag without a resolver
    surfaces `validate_data`'s own message rather than a second one.
  - `TestValidateTargets` — every target attempted before raising, passing frames discarded, the message and flattened rows carrying target names, a wiring failure escaping even after an earlier target already failed on its data, a forgotten `drop_columns` (extra column, caught by `strict=True`) arriving as a
  *collected*
    failure, and `lazy=False` still yielding one error per failing target.
  - `TestSelectiveTargets` — `None` vs `[]`, an unknown name raising, a repeated name
    collapsing, and a subset leaving the other contracts unresolved.

  `src/tests/submission/test_exceptions.py` (new) builds its sub-errors by validating genuinely bad frames rather than constructing bare `SchemaValidationError`s, whose `to_list()` is empty and would make the flattening assertions vacuous.

  `src/tests/contracts/schema/validation/test_pandas_validation.py` gains `TestEmptyDataFrame`, pinning the assumption target validation rests on: a strict, coercing schema accepts a zero-row frame, and `primary_key_values=[]` still turns the uniqueness check on.

  Resolvers are `Mock(spec=ContractResolver)` doubles throughout; nothing reaches the platform.



## v0.18.0 (2026-08-30)

### Features


- **Replace ad-hoc pandera checks with check objects derived in one place** ([`3ac31ad`](https://github.com/sweet-cross/crosscontract/commit/3ac31ad4d2c345cbe4a0faf014f4fad273fc8d66))

  # Replace ad-hoc pandera checks with check objects derived in one place

  ## Summary Validation checks were three differently-shaped, differently-gated blocks inside `PanderaPandasAdapter`, each building a `pa.Check` around a closure that delegated back to a module-level helper, with the dimension rules living in a separate module under a different signature. There was no answer to *what a check is*, so a new one had nowhere to go and nobody could read "what gets checked on this schema" in one place. This branch introduces checks as objects, moves their derivation to a single function, and rebuilds the pandera adapter around it. It carries deliberate behaviour changes and removes public parameters — see *Notes for reviewer*.

  Base is `dev`, not `main`: `main` is five merged PRs behind, so a `main` diff shows unrelated submission and transformation work.

  ## Changes

  **New `contracts/schema/validation/checks/` package.** A check is a pydantic model holding what it needs, callable on a DataFrame (`__call__(df) -> pd.Series`), rendering itself via `to_pandera() -> list[pa.Check]`, and describing its own failure. `name` is a `Literal` discriminator so checks can later be read from a specification.

  - `base_checks.py` — one operation each: `IsUnique`, `IsIn`, `IsNotIn`, `IsNotNull`, and `IsSubsetOf`, which carries SQL `MATCH SIMPLE` foreign-key semantics (empty strings read as null, a null anywhere in the key passes the row, `within` joins the frame's own rows
    to the valid set for a self-reference).
  - `reference_checks.py` — `IsValidPrimaryKey`, a composite that unpacks into one pandera
    check per sub-rule so a report says which rule broke.
  - `dimension_checks.py` — the four hierarchy rules over a `DimensionCheck` base carrying configurable column names, plus the `IsValidCrossDimension` composite. Ported from
    `_pandera_dimension_checks.py`.
  - `utils.py` — `validate_existing_length_match`, used by a `model_validator` on every check
    carrying existing values.

  **Pandera adapter rebuilt as `adapters/pandera_pandas/`.** `field_convertors.py` holds one converter class per field type behind a `get_field_converter` factory; `adapter.py` holds `PanderaAdapter` with `create_base_schema()` (columns only) and `_derive_checks(primary_key_values, foreign_key_values)` — the single place a schema becomes checks, taking existing values as optional arguments. `_pandera_dimension_checks.py` and the old `pandera_adapter.py` are deleted, along with `convert_schema_to_pandera`.

  **`TableSchema` and the runner are thinned.** `validate_dataframe` forwards values to `to_pandera_schema` and calls the runner; it builds no checks and imports no check classes. `validation/validate_dataframe.py` takes a `pa.DataFrameSchema` rather than a `TableSchema`, executes it, and translates pandera exceptions — its `if TYPE_CHECKING: from ..schema import TableSchema` is gone, as is `backend`.

  **`SchemaValidationError` recognises the new checks.** Its reference-error handling collapses a violation to one row and substitutes the offending key values; it identified those failures by the old `PrimaryKeyError: ['id']` naming. `CHECK_COLUMNS_PATTERN` now matches the check classes' message shape alongside the legacy tokens.

  **Documentation.** ADR 0006 records the design; ADR 0005 carries a dated amendment for the retired `ValueError` and the changed `None`/`[]` semantics, with its reasoning left intact. `CONTEXT.md` retires **Standard check** / **Additional check** in favour of **Base check**,
  **Composite check** and **Derivation**. The check-based-validation PRD is updated to what landed; a new `validation-reporting.md` PRD states the error-reporting problem and its options. The three work-package issue files are removed now that they are complete.

  ## Testing New suites under `src/tests/contracts/schema/validation/checks/` (abstract base, base checks, dimension checks, reference checks, utils) and `src/tests/contracts/schema/adapters/pandera_pandas/` (field converters, adapter and derivation). `validation/test_pandas_validation.py` is re-pointed at `TableSchema.validate_dataframe` and its expectations updated for the behaviour changes below. The old `adapters/pandera/` suite is deleted; its field-conversion, integration and dimension cases are ported.

  ## Notes for reviewer

  **Public removals.** `skip_primary_key_validation` / `skip_foreign_key_validation` and `backend` on `TableSchema.validate_dataframe`, and `convert_schema_to_pandera`. `PanderaPandasAdapter` is also renamed to `PanderaAdapter`. `cross_back` passes both `skip_*` arguments at `backend/app/api/crud/contract_data.py:111` and will raise `TypeError` until updated — worth landing in the same cycle.

  **The key checks became opt-in, reversing the PRD's original goal.** `None` for a group of values now means "do not check this"; an empty collection means "check it, with nothing to compare against". So `to_pandera_schema()` called bare returns a schema permitting duplicate keys, and `contract.validate_data(df)` with no resolver validates types and dimension structure only. This is deliberate and recorded in ADR 0006, but it is the opposite of what the PRD set out to do, so it deserves a second opinion.

  **Two behaviour changes worth checking against your expectations.** An external foreign key with no supplied values is now left unchecked rather than raising `ValueError` — the test asserting the old behaviour is inverted, not deleted. And a dimension frame whose non-root rows all lack a parent no longer raises `ValueError: cannot set using a list-like indexer…`. The crash is what was retired, not the double report: a parentless row sitting alongside rows that do name a parent still fails the catch-all rule as well as `NonRootElementHasParent`, which is the rule that owns the defect.

  **End-to-end coverage restored.** The deleted `adapters/pandera/` suite held the only tests where a converted schema met a DataFrame. Those are ported into `adapters/pandera_pandas/test_integration.py` (coercion, numeric bounds, string length, datetime bounds, nullability, strict mode) and `test_integration_dimension.py` (an assembled `DimensionSchema`, one rule per frame, plus lazy collection of several). Two cases are new rather than ported: that a bare conversion permits a duplicate primary key while an empty list rejects it, since the opt-in semantics had no end-to-end test.

  **One coupling to be aware of.** `SchemaValidationError` recovers a check's columns by parsing its `failure_message()`, because pandera exposes exactly one identifying string per check. Rewording a `failure_message()` silently degrades reports with no test failing. `validation-reporting.md` states the problem and sketches the ways out.

  ---------

  Co-authored-by: Copilot Autofix powered by AI <175728472+Copilot@users.noreply.github.com>



## v0.17.0 (2026-08-29)

### Features


- **Resolver for validation** ([`4cec6e1`](https://github.com/sweet-cross/crosscontract/commit/4cec6e15effd423dda51d1b1895063c3a710ff61))

  # Give contracts a resolver and let them validate their own data

  ## Summary

  Every consumer that validates a DataFrame against a contract re-derives the same few lines of schema semantics to build the reference values first — which contract to read, which columns, how to key the result. That logic existed twice already (here and in `cross_back`) and submission execution would have been the third, and confusing `fk.fields` with `fk.reference.fields` is silently wrong rather than a crash.

  This branch moves that derivation into the library behind `BaseContract.validate_data`, extends `ContractResolver` so one object answers both questions a contract cannot answer about itself — what other contracts *are*, and what values already
  *exist* under them — and migrates the client onto it. It also fixes a reachable bug where an empty referenced table produced a confusing `ValueError` instead of a validation failure.

  ## Changes

  **Fix: an empty referenced table is a validation result, not an inability**
  - `_get_foreign_key_check` tested truthiness, merging "nothing supplied" (`None`) with "the referenced table exists and is empty" (`[]`). It now tests the parameter, so `[]` produces a `SchemaValidationError` naming the failing rows while `None` still raises `ValueError` as documented. Reachable today: `get_foreign_key_values` wrote `[]`
    unconditionally.

  **`ContractResolver` gains a data lookup**
  - One protocol carries `resolve` and `get_data`, both `@abstractmethod`, so a real implementor that misses one fails at construction rather than as an `AttributeError`
    during data submission. Test doubles still satisfy it structurally.
  - The protocol says nothing about access control. How an implementation resolves permissions is its own business — the client issues an HTTP read and the platform answers it or refuses — so neither the docstring nor the signature mentions it.
  - Exported from `crosscontract.contracts`; it was previously reachable only by full
    module path.

  **`BaseContract.validate_data`**
  - Owns the whole derivation: primary key against `self.name`, foreign-key targets via `fk.reference.resource or self.name`, columns via `fk.reference.fields`, keyed by
    `tuple(fk.fields)`, and order-safe tuple-ification.
  - `check_existing_primary_key` / `check_existing_foreign_key` read in the positive and default to `False`; they govern whether stored values are fetched, nothing else.
  - `resolver` is optional, so a `BaseContract` used off-platform validates without one. Requesting a check without a resolver raises, naming the contract and both remedies.

  **The client migrated onto it**
  - New `ClientContractResolver` wrapping a `ContractService`, mirroring `DbContractResolver` on the server. `_get_data` stays private — users read through a
    `ContractResource`, not by name off the service.
  - `ContractResource.get_primary_key_values` and `get_foreign_key_values` are gone; their logic now lives in `validate_data`. `validate_dataframe` still fetches nothing by
    default.

  **Documentation**
  - `CONTEXT.md` gains a *Validation* section: **Well-formedness**,
  **Reference validation**, **Data validation**, **Contract resolver**, **Existing values**, plus
    **Check** / **Standard check** / **Additional check**.
  - ADR 0005 records the design; two PRDs and a task breakdown for the follow-on work.

  ## Testing

  - New `test_validate_data.py` (13 cases) covering the derivation, including one where `fk.fields` and `fk.reference.fields` differ — the direction error this work exists to prevent — and a composite foreign key whose resolver returns columns in a different
    order, which is silently wrong without the reindex.
  - New `test_resolver.py` (7 cases). The one that matters: only `ResourceNotFoundError` becomes `None`; permission and server errors propagate, so a refused request is never
    reported as a missing contract.
  - WP1's two arms plus the surprising half — a null foreign-key value still passes against an empty referenced table — in both the adapter and `validate_dataframe` suites.
  - `test_contract_resource.py`: three tests that mocked the now-moved orchestration were deleted rather than re-pointed; four added, including one proving the default call
    performs no data fetch.
  - Also removed four never-collected test methods in `test_foreign_key.py` that called a `ForeignKeys.get_pandera_checks` which does not exist, plus a duplicated test.
  - `pytest`, `ruff` and `mypy` all pass.

  ## Notes for reviewer

  **A deliberate gap.** `check_existing_*=False` reads as "do not consult other contracts", but today it maps onto `skip_*=True`, which suppresses the check
  *entirely* — so a `Dimension` validated through `validate_data` does not get its self-referencing foreign key checked, and no contract gets uniqueness checking within the frame. That matches the client's previous behaviour, so nothing regressed. The name is the specification and the validator is brought up to it in

  [check-based-validation.md](../../.ai-context/prds/check-based-validation.md); renaming once now is cheaper than letting `cross_back` and the submission handler bind to `skip_*` and churning them later. It is stated in `validate_data`'s docstring so it is not read as a bug.

  **`CONTEXT.md` runs ahead of the code in one place.** The new
  *Validation* section states that a **Data validation** runs every **Standard check** its **Schema** requires and that a caller can only add strictness, never remove it. That is not true today — it is the far side of the deliberate gap above. It is written in the present tense because the validator rework in [check-based-validation.md](../../.ai-context/prds/check-based-validation.md) lands next and makes it true; until then ADR 0005's Consequences section records the gap. Read the two together rather than as a contradiction.

  **`ClientContractResolver` inherits the protocol deliberately** — inheriting makes a missed method fail at construction. That reverses an earlier note saying `cross_back` should drop its explicit base; the PRD now records inheriting as the convention for real implementors, with test doubles staying duck-typed.

  **Breaking, and intended on 0.x:** `ContractResource.validate_dataframe`'s parameters are renamed from `skip_*` to `check_existing_*`, and its polarity flips. `ContractResource.get_primary_key_values` / `get_foreign_key_values` are removed. `ContractResolver` becoming public means further changes to it affect implementors outside this repository.

  **Worth extra scrutiny:** the `df[columns]` reindex in `_get_existing_values`. It looks redundant, and it is what stops a composite foreign key comparing `(a, b)` against `(b, a)` when a supplier returns columns in its own order.

  **Not done here:** `cross_back` still needs the version bump and its own migration; the validator-level rework has its own PRD and tasks.



## v0.16.2 (2026-08-24)

### Bug fixes


- **Submission Handler** ([`bd33b57`](https://github.com/sweet-cross/crosscontract/commit/bd33b578fac72887176ec216909aca4e3ae52508))

  # Add `SubmissionHandler` to execute a submission contract against a bundle

  ## Summary

  Submission contracts described how a delivered bundle splits into per-variable datasets, but nothing executed that description — ADR 0004 closed with "execution is not in this package yet". This branch adds `SubmissionHandler`, which holds a `SubmissionContract` and a bundle and answers per target: select the rows the target claims, apply its transformation profile and then its own transformations.

  It also moves `unclaimed_rows` off `SubmissionContract`. The spec models' contact with pandas is otherwise adapter-mediated and backend-parameterized (`validate_dataframe` carries `backend: Literal["pandas"]`); `unclaimed_rows` was raw `pd.Series` accumulation sitting in a spec model, and unclaimed rows are a property of a bundle
  *paired with* instructions rather than of the contract alone.

  ## Changes

  **`ExtractionInstructions.get_target(name)`** — the spec-side lookup, on the model that owns `targets`. Raises `KeyError` for an unknown name. Target names are already validated unique, so no tie-breaking is needed.

  **`SubmissionHandler(contract, bundle)`** in a new `submission/submission_handler.py`, exported from `submission/__init__.py` and the top-level package. The bundle is copied on construction, so later changes to the frame handed in do not alter the handler's answers.

  - `extract_target_data(name)` — rows the target claims, untransformed.
  - `transform_target_data(df, name)` — profile steps first, then the target's own.
  - `get_target_data(name)` — the composition.
  - `unclaimed_rows()` — rows no target claims, moved here from `SubmissionContract`.

  Every path returns a new frame: `transform_target_data` copies before applying its steps, so a target with neither a profile nor transformations hands back a copy rather than the frame it was given, matching the convention every transformation in `transformations/` states explicitly. The `KeyError` an unknown target name — or a filter column absent from the bundle — surfaces is documented on each method that propagates it.

  Two design points that are decisions rather than details:

  - **The handler is per-target and never loops over all of them.** Whether a run aborts on the first failing target or collects every failure and reports them together is the caller's, not the library's — and with no aggregate return type there is nothing to
    retrofit when that choice is made.
  - **A private per-target boolean mask is the single implementation of the filter semantics.** `extract_target_data` indexes with one mask; `unclaimed_rows` inverts the OR of all of them. Writing the two independently would put the string-form cast and the conjunction in two places, and drift between them would be silent — extraction claiming
    a different row set than coverage reports as claimed.

  The hoisted per-column string cast from the shipped `unclaimed_rows` was
  **not** carried over. The cast covers only filter columns — one column in the cross2025 spec, since the routing column is required to be string-typed and the cast is near-free there — so the state a cached string frame costs outweighs what it saves. Recomputing inside the mask is stateless and leaves hoisting as a local change if profiling ever asks for it.

  **Documentation.** CONTEXT.md gains a *Submission handler* term; the three `_Avoid_` lines that banned "extractor" now point at it rather than leaving a banned word with no replacement. ADR 0004's "execution is not in this package yet" becomes three consequences — what landed, pandas as settled, and the resolver constraint (below). `TODO.md` drops the raise-or-warn item as answered and reprices contested rows.

  ## Testing

  `src/tests/submission/test_submission_handler.py`, built on a fixture with two transformation profiles and four targets covering every shape: profile only, own transformations only, both, and neither.

  - **Transformation** — one test per shape. The both-case is the order test: `t_year`'s own step casts `period`, a column that exists only after the `annual` profile renamed `year` to it, so a reversed order raises on a missing column rather than returning a
    subtly different frame.
  - **Extraction** — a target claiming rows, claiming none, claiming via a non-routing
    typed column, and an unknown name.
  - **Composition** — that `get_target_data` equals transform-of-extract, plus a direct assertion on the result so a refactor changing both halves compensatingly still fails.
  - **Coverage** — the five `unclaimed_rows` cases moved from `test_submission_contract.py` unchanged in substance, which is the regression proof that relocating the computation did not alter it, plus a new case pinning that a row
    claimed by two targets counts as claimed.
  - Non-mutation on both the transform and coverage paths, plus that the no-op transform path returns a new frame rather than the one it was handed, and that changing the
    bundle after construction does not reach the handler.

  ## Notes for reviewer

  **Base is `dev`, not `main`.**

  **The handler resolves nothing, deliberately.** ADR 0004's second named decision is that target contracts are named and never looked up, so a spec loads and runs with no platform connection. If a `validate_target_data` is added later, the contract must arrive from the caller — passed in, or via the `ContractResolver` protocol `BaseContract` already defines for `validate_references`. A lookup inside `submission/` would quietly undo the property the format is built around. This is now written into the ADR rather than left to memory.

  **`transform_target_data(df, name)` takes the frame and the name independently**, so a caller can pass one target's rows with another target's name and get a plausible-looking wrong answer. Left unguarded deliberately — the per-target design is what makes it useful for rows fetched some other way, and a guard would need a notion of "these rows belong to that target" the class does not have — but the docstring now states it rather than leaving it to be discovered.

  **Still deferred, in `TODO.md`:** contested-row detection (now a sum over the masks rather than a loop reshape, so what remains is the decision, not the plumbing), and load-time filter-value parseability.

  ---------

  Co-authored-by: Copilot Autofix powered by AI <175728472+Copilot@users.noreply.github.com>



## v0.16.1 (2026-08-24)

### Bug fixes


- **unclaimed rows in submission** ([`6cbb7c9`](https://github.com/sweet-cross/crosscontract/commit/6cbb7c9190bb1e1dbf6cd5f4472b64904472fa14))

  # Replace the derived routing `enum` with an unclaimed-row check

  ## Summary

  A submission contract's routing field was specified to carry an `enum`
  *derived* from the targets, and `_check_routing_column` rejected an authored one on that basis — but nothing ever built the derived set, so the rule was enforced without being delivered. The derivation turns out to be impossible: `Target.filters` is an arbitrary column → value conjunction, so a target may never mention the routing column at all, and a set derived from only the targets that *do* mention it would wrongly reject rows destined for the rest.

  The `enum` also never expressed the property it appeared to. It asserts that a routing vocabulary is *known*, not that a row is *consumed* — a row carrying a valid routing value still vanishes when a second filter over another column fails to match. That property is row coverage, it is decidable only against data, and this branch delivers it as `SubmissionContract.unclaimed_rows`.

  ## Changes

  **Dropped the routing-column `enum` ban** — `_check_routing_column` no longer rejects an authored `enum`; the exists / required / string rules are untouched, since they still underwrite deriving a target's `filters` from its `name`. An authored `enum` is now an ordinary field constraint, useful to an author who does know the closed set.

  **Added `SubmissionContract.unclaimed_rows(df)`** — returns the rows of a submission bundle that no target's `filters` match. It is a pure query: no raise, no warning, input frame untouched. Whether an unclaimed row is an error or a warning is deliberately left to the caller, which is what keeps that decision reversible.

  Two details worth naming:

  - **Filters match on the column's string form** (`df[col].astype(str) == value`). No Frictionless → backend type mapping is introduced anywhere. This follows the `cast_column` precedent: spec vocabulary stays Frictionless, the pandas mapping lives in the code that touches pandas. It is sound because string comparison can only
  *under*-match, and under-matching is exactly what this method detects — the two
    mechanisms close the loop on each other.
  - **The per-target string cast is hoisted.** Columns named by any target's filters are cast once, not once per (target, filter) pair — with 24 targets filtering on
    `variable`, the naive form casts the same column 24 times.

  **Documentation.** `Target.filters`' description now states the conjunction semantics and the string-form matching, with the datetime case spelled out. CONTEXT.md's *Routing column* term is rewritten and an *Unclaimed rows* term added. ADR 0004's
  *Why* clause and its first Consequences bullet are amended — the bullet states the withdrawal explicitly rather than quietly reading as though it always said this.

  ## Testing

  `TestUnclaimedRows` in `src/tests/submission/test_submission_contract.py` — five tests over a three-target contract: the core unclaimed case (asserting index labels survive, so a caller can report *which* rows), a fully claimed bundle returning an empty frame, a target constraining only a non-routing `Int64` column, filters behaving as a conjunction, and input-frame purity. The shared fixture builds `year` as nullable `Int64` rather than plain `int64`, since that is the dtype the method meets after pandera coercion.

  The test that asserted the `enum` ban is inverted rather than deleted: it now asserts the constraint survives onto the loaded model, which proves the `enum` actually reaches the field and will be enforced by the pandera adapter.

  Suite green locally (`uv run pytest src/tests/submission/`).

  ## Notes for reviewer

  **Base is `dev`, not `main`.** `main...HEAD` pulls in PRs #80–#82, which already landed.

  **Deliberate non-goals**, each recorded in `TODO.md` rather than implemented:

  - *Contested rows* (claimed by more than one target). ADR 0004 makes overlap legal, so this is a question, not a bug — but note `unclaimed_rows` folds each target's mask into a single accumulator and keeps no intermediates, so adding contested detection later means reshaping that loop rather than adding a line. That is the shape decision most
    worth a second opinion here.
  - *Load-time filter parseability* (`{year: "abc"}` on an integer column). Would sit beside the existing filter-key check and needs no backend. It would
  **not** catch the datetime case, which is why that trap is documented on `Target.filters` instead.
  - *Raise-or-warn on unclaimed rows*, which belongs at the execution site.

  **Known sharp edge:** a filter on a datetime column must match the full string form (`2030-01-01 00:00:00`). It fails toward unclaimed, so it surfaces rather than corrupting anything, but the report will not name the cause. Documented on the field description.

  **Precondition, not a branch:** `unclaimed_rows` assumes a frame conforming to the `tableschema`. A missing filter column raises `KeyError` from the hoisted column selection, which names the columns and fails before any target is scanned.



## v0.16.0 (2026-08-22)

### Features


- **identify extraction targets by name** ([`c71a035`](https://github.com/sweet-cross/crosscontract/commit/c71a035614b250fe0ac3f8fe5fce6af747fcf6b8))

  # feat: identify extraction targets by name

  ## Summary

  A `Target` had no identifier of its own. In practice it was identified by its `contract`, which the contract-uniqueness validator happened to enforce — an accident of that check rather than a design. This branch gives targets a `name`, and uses it to derive the routing filter when none is authored.

  Two problems go away. `contract` is a platform-side resource name that ends up in a URL, so using it as a spec-local identifier was semantically wrong. More importantly, binding identity to it cemented contract-uniqueness as an *identity* constraint rather than the primary-key-collision guard it actually is — which would have made it expensive to relax if combining several targets into one dataset (netting supply against demand, say) ever becomes a feature. That combination is **not** implemented here and is not planned as part of this work; the point is only that identity no longer rides on `contract`.

  Base branch is `dev`.

  ## Changes

  **`Target.name`** — required, `min_length=1`, whitespace-stripped, and deliberately carrying **no pattern and no maximum length**. It is spec-local identification: what an author calls their own target is their decision, and `"StUpid nAming 0f a V@riable"` is legal. `contract` keeps `CONTRACT_NAME_PATTERN` and `max_length=100` for the opposite reason — it names a platform resource that appears in URLs. The constraint is expressed as `Annotated[str, StringConstraints(...)]`, matching `ValidFieldName` in `contracts/valid_items.py`, rather than a model-wide `str_strip_whitespace`, which would also have stripped `filters` values and silently changed row matching.

  **Filters derive from the name; the scalar shorthand is gone.** The authoring surface is now two forms instead of three: omit `filters` and it becomes `{routing_column: name}`, or write the mapping out and `name` plays no part in routing. The old scalar `filters: some_value` is rejected. `filters` stays `dict[str, str]` and required on the model — the before-validator populates it — so the annotation continues to describe the stored value rather than the input that produced it.

  The derivation replaces the scalar branch in the existing `field_validator("targets", mode="before")`, keeping its shape: it reads `routing_column` off `info.data` (which is why it is a field validator rather than a model validator — the value is already validated there), copies rather than mutating the caller's dicts, and hands unrecognised shapes through so pydantic reports them. Two details are deliberate and easy to undo by accident: it triggers on the `filters` key being
  **absent**, not on its value being `None`, so a half-written `filters:` is rejected rather than silently derived; and it `.strip()`s the name, because `strip_whitespace` on `Target.name` runs
  *after* this validator and the stored name would otherwise differ from the derived routing value.

  **Two independent uniqueness rules.** `_check_name_unique` joins `_check_contract_unique` as a separate validator with its own message, rather than being folded in. They enforce different things and have different futures: name-uniqueness is structural and permanent; contract-uniqueness guards against merged rows colliding on the contract's primary key and is relaxable. Folding them together would have re-created the coupling this branch removes.

  **Documentation.** ADR 0004's Consequences split the single "one target per contract" bullet into the two rules, recording explicitly that contract-uniqueness is a guard and not an identity constraint, and that keeping it distinct is what leaves it relaxable. Its "filters are mapping-only" bullet now describes the two current authoring forms and notes the scalar form's removal. `CONTEXT.md`'s **Target** entry leads with the name and covers the routing-value default — the one place in that vocabulary where an identifier doubles as data.

  ## Testing

  `src/tests/submission/` — 17 tests, no new dependencies.

  - **New:** duplicate target names raise, with a message distinct from the duplicate
    contract one; and `filters` omitted yields `{routing_column: name}`.
  - **Rewritten:** `test_filter_raises_validation_error_no_routing_column` previously fed a scalar `filters` and no `name`, so its payload was invalid three ways and it passed on whichever error happened to land. It now supplies a well-formed target relying on the derivation, making the missing `routing_column` the only defect — which is what the test claims to check.
  - **Updated:** every fixture gains a `name`; `example_submission.yaml` drops the two scalar-filter targets in favour of derived ones, keeping the explicit-mapping target so
    the round-trip tests still cover both forms.

  ## Notes for reviewer

  **The `.strip()` in the validator duplicates knowledge that also lives in `StringConstraints(strip_whitespace=True)`.** They cannot share, because the derivation runs on raw input before field constraints apply. Without the strip, `name: " electricity "` stores `name == "electricity"` but derives `filters == {"variable": " electricity "}` — a routing value matching no rows, which only warns and skips at runtime. The docstring says why the duplication exists so nobody removes it as redundant. The alternative is dropping `strip_whitespace` and accepting `" "` as a legal name.

  **"A scalar `filters` is rejected" has no test.** It reduces to pydantic refusing a `str` for `dict[str, str]`, and the project's convention is not to test pydantic's own behaviour. Flagging it because it *is* a behaviour change from the previous release — though no authored file uses the old form, so there is nothing to migrate.

  **No test pins "`name` has no pattern" either**, for the same reason: it would assert the absence of a constraint. The reasoning now lives in ADR 0004 and `CONTEXT.md` instead, which is what stops someone adding `CONTRACT_NAME_PATTERN` to `name` out of symmetry with `contract`.

  **`Target.name`'s field description** was written during WP1, when the derivation did not exist yet; it has been correct since WP2 landed but is worth reading against the final behaviour.



## v0.15.0 (2026-08-21)

### Features


- **add extraction instructions and the submission contract** ([`3680600`](https://github.com/sweet-cross/crosscontract/commit/3680600c4bcee211383c102caff23e5dc975c896))

  # feat: add extraction instructions and the submission contract

  ## Summary

  Completes the submission-contract feature: the declarative models that describe how a delivered bundle is split (`Target`, `ExtractionInstructions`), the `SubmissionContract` that binds them to a schema, and the language and decision record that keep the design findable once the planning documents are gone.

  A submission bundle is one wide file carrying rows for many datasets at once. Until now the knowledge of how to split it lived in hand-written Python dictionaries that could not be authored, reviewed or versioned. This branch makes that knowledge a YAML artifact that loads, validates standalone, and round-trips.

  Base branch is `dev`. The transformations and the `Submission` contract type landed earlier; this branch is the ingress spec on top of them.

  ## Changes

  **`submission/` becomes a real package.** `submission_contract.py` moves out of `contracts/contracts/` (history preserved via `git mv`), and `submission/extraction/` is added alongside it. The package now owns the contract, the spec models, and — when it lands — the code that executes them. `SubmissionContract` is exported from `crosscontract/__init__.py`.

  **`Target`** carries `filters` (mapping-only; a bare value is accepted as authoring shorthand and expanded on load), a `contract` **name** validated against `CONTRACT_NAME_PATTERN`, an optional `transformation_profile`, and its own `transformations`. It names its target contract and never resolves it.

  **`ExtractionInstructions`** holds the required `routing_column`, the reusable `transformation_profiles`, and a non-empty `targets` list. Three validators:

  - a `field_validator("targets", mode="before")` that expands scalar `filters` into `{routing_column: value}`. It is a *field* validator rather than a model validator so `info.data` already carries the validated `routing_column`; it copies rather than mutating the caller's dicts, and hands unrecognised shapes straight through so pydantic
    reports them.
  - contract-uniqueness across targets. Repeated *filters* are deliberately allowed — the same rows may feed two contracts through different transformations — because a repeated contract is the only case that actually breaks: after the routing column is dropped the
    merged rows collide on that contract's primary key.
  - every `transformation_profile` reference resolves to a defined profile.

  **`SubmissionContract(CrossContract)`** adds `project_name`, `extraction`, and `contract_type` pinned to `Literal["Submission"]`, plus two model validators: the routing

  column must exist in the tableschema, be `required`, be `type: string`, and carry no authored `enum` (it is derived); and every key of every target's `filters` must name a field in the tableschema.

  **Documentation.** `CONTEXT.md` gains a **Submission and extraction** section defining
  *Submission contract*, *Extraction instructions*, *Transformation profile*, *Target* and
  *Routing column*, three new **Relationships** bullets for the ingress path, and an updated
  **Table type** entry — the mapping is no longer the identity. The
  **General** ambiguity is resolved in place: "General is legacy" is true of the *contract type* only, since `Submission` maps onto the General *table type*, which outlives it. `ADR 0004` records the three decisions that are expensive to reverse. `CLAUDE.md` gains the `submission/` architecture entry.

  **The PRD and its task files are deleted.** They were planning artifacts; their durable content is now in ADR 0004 and `CONTEXT.md`.

  ## Testing

  `src/tests/submission/` — 16 tests, no new dependencies.

  - **Extraction models** (8): valid construction, scalar-`filters` expansion, an invalid contract name, omitted and empty `targets`, duplicate contracts, an undefined profile reference, and a missing `routing_column` — the last one pinning that the before-validator hands input through so pydantic reports the real error rather than
    failing on raw data first.
  - **`SubmissionContract`** (6): each routing-column invariant separately, plus a filter
    key naming a column absent from the tableschema.
  - **Round-trip** (2): `example_submission.yaml` → model → YAML file → model, and the same through JSON, asserting model equality. Both hops go through an actual file, so the dump
    is proven serializable rather than merely re-validatable.

  `example_submission.yaml` is purpose-built and deliberately small, but covers what can silently break: both `filters` forms, a profile shared by two targets, a target appending its own steps after a profile, and a `map_column_values` with `default_value` omitted — the `KEEP_ORIGINAL` sentinel, which has no serialized form and is nested inside a contract here for the first time.

  ## Notes for reviewer

  **Nothing derives the routing enum yet.** The format's central claim is that the routing field's permitted values come from the targets rather than being authored — the contract
  *rejects* an authored `enum` for exactly that reason. But no code assembles the derived set. Where it belongs (a property on the contract, a helper on the instructions, or the validator that checks data against the contract) was deliberately left open, and it is recorded for follow-up. Worth confirming you're happy shipping the rejection without the derivation.

  **The cross2025 acceptance test was dropped on purpose.** `.ai-context/prds/cross2025_submission.yaml` was written to drive design discussion, not as a fixture; this is all new work with no legacy specification to match, so pinning the models to one hand-written file would have measured that file rather than the format. If the PRD directory goes, decide whether that YAML goes with it.

  **Deferred, recorded for planning rather than fixed here:** column tracking through a transformation pipeline (the `output_columns` hook was never added, so adopting it now means retrofitting all six transformations), the `MapColumnValues` `on_conflict` guard, and the execution package itself.

  **Minor:** the module is `extraction_instruction.py` (singular) while the class is `ExtractionInstructions` (plural).

  ---------

  Co-authored-by: Copilot Autofix powered by AI <175728472+Copilot@users.noreply.github.com>



## v0.14.0 (2026-08-21)

### Features


- **Submission contract I - Initial contract and transformations** ([`fd55e43`](https://github.com/sweet-cross/crosscontract/commit/fd55e4328ce8c336d0bdebe30d75cffce2dfd9dd))

  # feat: add the Submission contract type and the first transformation union

  ## Summary

  Lays the two independent foundations for submission contracts (PRD `2026-08-14-submission-contracts.md`, WP0 and WP1): a `Submission` contract type, and the vocabulary of transformations plus the discriminated union that authored extraction specs will dispatch on. Neither half depends on the other — `Submission` is inert until something emits it, and the three new transformations are additive. The one behavioural change is to `MapColumnValues.default_value` (below); no authored specs exist yet, so nothing in the wild changes meaning.

  The union is the higher-leverage half: no discriminated union over transformations had ever been defined, and `DataInstructions` in the release spec is documented as an extension point waiting for one. This PR supplies it.

  Base branch is `dev`.

  ## Changes

  **`Submission` contract type (WP0).** `ContractType` gains `"Submission"`, and `CONTRACT_TYPE_TO_TABLE_TYPE` maps it onto the existing `General` table type. No new schema class: the submission bundle is a standard flat table with a primary key and foreign keys, so it needs its own contract type but not its own schema. This is the first entry that makes the mapping non-identity, and the comment above the table was rewritten accordingly — including the note that the relation is many-to-one, so a `table_type` no longer determines a `contract_type`.

  **Three new transformations (WP1).** Each is a pure function plus a thin `BaseTransformation` subclass whose `apply()` is a single delegating call:

  - `cast_column` / `CastColumn` — `to_type` is a `CastableType` literal spelled with the Frictionless field-type vocabulary (`integer`, `number`, `string`, `boolean`), not pandas dtype strings, so a bad value fails at load rather than at execution. Integer and number casts target the pandas nullable `Int64` / `Float64`, so fractional floats raise rather than truncating and nulls survive the cast. `datetime` is deliberately
  *not* a member: including it would let a spec validate at load and then fail at `apply()` time, which is precisely what the literal exists to prevent. The pure function keeps a dedicated branch raising a pointer to `parse_datetime_column`, since it is the obvious thing a direct caller tries. The literal is declared locally rather than imported from `contracts/schema/fields/`, because `contracts/` imports from this
    package and the reverse import would be circular.
  - `parse_datetime_column` / `ParseDatetimeColumn` — `format` defaults to `None` (pandas infers); `format: mixed` and `dayfirst` pass through. Parse errors propagate
    from pandas unchanged.
  - `drop_rows_by_value` / `DropRowsByValue` — boolean-mask filter, copied before it is returned so callers do not inherit a slice and the `SettingWithCopyWarning` that comes with it. The original index is preserved deliberately and pinned by tests.

  **`TransformationUnion`.** New `transformation/union.py` holding `Annotated[... , Field(discriminator="type")]` over all six transformations, following the house idiom and the `field_descriptors/` split of classes from union. It imports the leaf modules rather than the package `__init__`, which re-exports it — going through `__init__` would be circular. Exported from both `transformation/` and `transformations/`, along with the four new symbols that were previously reachable only from the leaf module.

  **`MapColumnValues` serialization.** `default_value` now defaults to the `KEEP_ORIGINAL` sentinel directly, so `apply()` is a pure delegation instead of translating `None` into the sentinel — which is what previously made "map unmapped entries to `None`" unreachable from a spec. Because the sentinel has no serialized form and would crash the JSON encoder, the field carries `exclude=True` and a `mode="wrap"` serializer re-adds the key only when it holds a real value. Omission is therefore the default path, which is exactly what "keep the original values" means on reload. Three cases now round-trip: omitted → keep original, explicit `null` → `None` is the fallback, explicit value → that value.

  **Test restructure.** Function tests and spec tests for a transformation now live in the same file and class, so `test_transformation_specs.py` is deleted and its union-and-discrimination tests move to a new `test_union.py`. Two principles are applied throughout: don't re-test pandas, and test spec pass-through by patching the underlying function. `MapColumnValues` is the deliberate exception — its default handling is involved enough to be worth exercising end to end.

  That file's two chained-application tests (`test_ordered_application` and `test_rename_after_drop_raises_on_missing_column`) are dropped rather than moved. There is no function yet that applies a list of specs to a DataFrame, so a hand-rolled `for` loop over `apply()` tests the test rather than the package. They return as integration tests once that function exists.

  **Docs.** PRD and task files updated as decisions were settled: §4.5 (no `SubmissionSchema`), §5.3 (`SubmissionContract` shape and the deferred routing-enum question), §5.4 (`project` renamed `project_name` to match the existing `ContractService` keyword), §3.5 and §5.1 (integer casts keep nulls; datetime parse errors come from pandas; the `format` default). WP0's task file is deleted, per the convention of removing a task description once it lands. `CLAUDE.md` gains a section on implementing only what was asked, as simply as possible.

  **Housekeeping.** Removed two stale PR descriptions from `.github/PRs/`, and wrapped four over-long `description=` strings in `_standards/frictionless/fields.py`.

  ## Testing

  Suite reported green by the author.

  - `test_union.py` — discriminator resolution parametrized over all six members, `extra="forbid"` through the union, and rejection of an unknown `type`.
  - `test_column_transformations.py` — cast success matrix and error cases (kept deliberately broad, since type casting is sensitive and the behaviour is worth documenting), datetime wiring and kwarg pass-through, and a three-case round-trip test for `MapColumnValues` across both the python and JSON dump paths. The two halves of the `datetime` decision are pinned separately: the spec rejects it at load, while a direct call to `cast_column` still gets the pointer to `parse_datetime_column`.
  - `test_dataframe_transformations.py` — per-transformation success and error cases plus
    a patched pass-through test for each spec.
  - `test_contract_types.py` — `contract_type: Submission` resolving to `TableSchema`, and the pre-instantiated-schema pass-through parametrized over `General` and `Submission`, which is the branch that breaks if the lookup ever regresses to comparing
    `contract_type` against `table_type` directly.

  ## Notes for reviewer

  **`submission_contract.py` lands as a draft and is finished in WP3.** It composes `BaseContract, CrossMetaData` as a sibling and has `extraction` commented out behind a TODO. The design settled later on inheriting `CrossContract` — for `validate_references`'s `enforce_star_schema=True` default, which is correct here since the submission foreign keys all point at dimensions, and to stay usable wherever a `CrossContract` is accepted. PRD §5.3 and the WP3 task file record that shape.

  Until then the class is deliberately inert: it is exported from nowhere, has no tests, and — because it is not a `CrossContract` — has no `to_server()`, so `ContractService.create()` cannot accept it. Nothing can reach it by accident. It carries drafted docstrings so the file reads as intended rather than as an orphan; the class docstring states the `Submission` → `General` mapping as a design fact rather than as something this class performs, since `_inject_table_type` only runs on `CrossContract`. That sentence can take its stronger form once WP3 changes the base.

  **The `output_columns` hook was not implemented.** WP1's task file noted that adding it while the transformations were being written is cheap and retrofitting is not. It went in without. If WP3 adopts option (a) or (b) for column tracking, the cost is now retrofitting all six rather than writing three — recorded in the WP3 task file.

  **Still open, tracked in the WP4 task file:** `MapColumnValues` has no `on_conflict` guard, so mapping a value onto one already present in the column merges the two silently. On a foreign-key column that produces duplicate primary keys downstream, breaking the sum invariant of ADR 0001.

  **Worth extra scrutiny:** the `exclude=True` plus wrap-serializer pattern on `MapColumnValues.default_value` is the only place in the package where a field is hidden from the standard serializer and reinstated by hand. An earlier attempt using only a wrap serializer crashed inside `handler(self)`, because the handler serializes the sentinel before the callback can drop it; `exclude=True` is what keeps the handler away from it. `model_json_schema()` emits a `PydanticJsonSchemaWarning` about the non-serializable default and omits it — the resulting schema is correct, but the warning is visible.


### Refactoring


- **decouple `contract_type` from `table_type` via an explicit mapping** ([`abb7a91`](https://github.com/sweet-cross/crosscontract/commit/abb7a91961d91dc966874a51fc92fef77419ac34))

  # refactor: decouple `contract_type` from `table_type` via an explicit mapping

  ## Summary

  `CrossContract._inject_table_type_to_schema` established the schema discriminator by copying the contract type straight into the tableschema (`schema_copy["table_type"] = contr_type`). That made the two vocabularies string-identical by construction: a contract type could never map onto an existing schema, and the identity was implicit in an assignment rather than stated anywhere. This branch replaces that assignment with an explicit `CONTRACT_TYPE_TO_TABLE_TYPE` table, so adding a contract type that reuses `DimensionSchema` (or any other) becomes a one-line dict entry.

  The mapping is the identity today, so **behaviour is unchanged** apart from the wording of one error message (below). This is a refactor that opens a door, not a fix.

  ## Changes

  - Added a `TableType` literal alias alongside `ContractType`. The two carry identical members today; declaring them separately is the statement that they are different
    vocabularies that happen to coincide.
  - Added `CONTRACT_TYPE_TO_TABLE_TYPE: dict[ContractType, TableType]` as the single place relating the two. Both the discriminator injection and the mismatch check now
    read from it.
  - An unmapped `contract_type` is no longer rejected inside the before-validator. The helper returns the data untouched so the `Literal`-typed `contract_type` field raises pydantic's own `literal_error` at `loc=("contract_type",)`, preserving field
    anchoring for callers that inspect `.errors()`.
  - **Reworded the mismatch error** to name the expected table type. It previously read `Mismatch between contract_type 'X' and tableschema.table_type 'Y'`, which silently assumed the two vocabularies are equal; it now reads `... contract_type 'X', which maps to table_type 'Z', and the provided tableschema.table_type 'Y'`. This is the
    only observable change on the branch.
  - Documented the design in the helper docstring and added the missing `Raises:`
    section.
  - Recorded the branches that still key schema behaviour off a contract type in
    `.ai-context/TODO.md` — `from_server` / `to_server`, plus
    `CrossRegistry.add_variable`.
  - Added a **Table type** term to `.ai-context/CONTEXT.md` and updated the **Contract type** entry, since this change splits one concept into two. `CLAUDE.md`'s
    "maps 1:1" note was updated to point at the mapping table.

  ## Testing

  New tests, none run in this session (per the repo's no-automatic-validation rule):

  - `TestContractTypeToTableTypeMapping` — three guards: every `ContractType` member has a mapping; every mapped value is a `table_type` some schema class actually declares; and the `TableType` alias itself still matches the schema union. The latter two read the tags off `AnyTableSchema`'s members rather than off `TableType`, so a mapping pointing at a table type no schema can resolve fails here instead of at runtime.
  - `test_instantiated_subclass_schema_mismatch_raises_value_error` — covers the subclass direction of the mismatch check, which had no coverage. Note this passes on `dev`
    too; it is a regression guard, not new behaviour.
  - Updated the two mismatch-message assertions for the reworded error.

  **Please run `uv run pytest` and `uv run mypy src/crosscontract/` before merging.**

  ## Notes for reviewer

  - **Two identical literal definitions.** `ContractType` and `TableType` list the same four members. That is deliberate, but it reads as duplication and invites someone to alias one to the other later, which would re-introduce the coupling. The mapping
    tests are the guard against that.
  - **The unknown-contract-type path produces two validation errors**, not one: the `literal_error` on `contract_type`, plus a discriminator error on `tableschema` because no `table_type` was injected. This is unchanged from `dev` (which produced a `union_tag_invalid` there instead), and is now stated in the helper docstring and in
    the test docstring so nobody tightens the assertion to an error count.
  - **`refactor:` rather than `fix:`.** The mapping is the identity, so no input changes its outcome; the only observable delta is the error-message wording. Under PSR a `refactor:` prefix does not bump the version, which is the right outcome for a change with no user-visible behaviour. The branch name still says `fix/` — harmless,
    since the squash-commit message comes from this title.
  - **`uv.lock` carries an incidental one-line change** syncing `crosscontract` to `0.13.1` to match `pyproject.toml`; it was picked up by a `uv run` during the
    session and is unrelated to the logic here.



## v0.13.1 (2026-08-20)

### Bug fixes


- **deprecate the construction-time `filters` argument on `CrossDataVariable`** ([`56a24eb`](https://github.com/sweet-cross/crosscontract/commit/56a24eb1a65950554f94d9b2ec7b9434925f6bbe))

- **deprecate the construction-time `filters` argument on** ([`56a24eb`](https://github.com/sweet-cross/crosscontract/commit/56a24eb1a65950554f94d9b2ec7b9434925f6bbe))


### Code style


- **apply sweet-cross branding to docs** ([`5357f0d`](https://github.com/sweet-cross/crosscontract/commit/5357f0d01ef3380c4929c9a24fca587c9786f3e5))

  Match the docs theme to sweet-cross.ch: brand palette (red/orange/yellow/ green gradient, white/black header per scheme), Space Grotesk/IBM Plex Sans/JetBrains Mono fonts, logo/favicon, gradient stripe under the header, navigation.indexes so section titles link to their overview page, and a wider content column (80rem) to match the data-model docs.


### Chores


- **planning submission contract** ([`b462914`](https://github.com/sweet-cross/crosscontract/commit/b462914fe1fc4011cdf51840105a01b561f5d160))





## v0.13.0 (2026-08-07)

### Features


- **scope data writes and deletes to a project** ([`767e3a1`](https://github.com/sweet-cross/crosscontract/commit/767e3a1e8ffb2ebc3dae8cd1b4bd2a1d2dde789d))

  # feat: scope data writes and deletes to a project

  ## Summary The CROSS platform now owns submitted data by project and requires a caller to act on behalf of one project when writing or deleting data. This adds an optional `project_name` parameter to the client's data-write and data-delete paths (`ContractService._add_data`/`_delete_data` and `ContractResource.add_data`/`delete_data`), so callers who belong to more than one project can say which one they're acting for. Callers with exactly one project membership are unaffected — the platform infers it as before.

  Alongside `project_name`, `delete_data` gains a `confirm_delete_all` flag that authorizes clearing every row the resolved project owns under a contract, without dropping the storage table. This closes a gap the project change otherwise opened: the existing `filters`-required guard on `delete_data` pointed users at `drop_data()` for a full wipe, but `drop_data()` now destroys every project's data and requires the contract to be `Retired` — not the scoped, `Active`-only operation a project owner actually wants.

  ## Changes
  - `ContractService._add_data` accepts `project_name: str | None = None`,
    sent as a query parameter on the POST (previously the method sent no
    `params` at all). Omitted from the query string when `None`; sent when
    `""` — the guard is `is not None`, not truthiness, since an omitted parameter means "infer the project" and a falsy-but-not-None value must
    not be silently reinterpreted that way.
  - `ContractService._delete_data` accepts `project_name` (same omission rule)
    and `confirm_delete_all: bool = False`. The empty-`filters` guard now
    reads `if not filters and not confirm_delete_all`, and its message no longer points at `drop_data()`. The client parameter `confirm_delete_all`
    is mapped to the platform's `delete_all` query key in exactly this one
    place, so the client and wire vocabularies can differ without a rename
    leaking through the resource → service boundary. The flag is sent only
    when `filters` is empty: combining the two is allowed and resolves as "filters win", enforced client-side by dropping the flag rather than by assuming how the platform orders the two — the fallout of guessing that
    wrong is every row the project owns.
  - `ContractResource.add_data` and `delete_data` gain the same parameters, both keyword-only, and forward to the service unchanged. `delete_data`'s existing `Active`-status check still runs first, ahead of the empty-filter
    check and ahead of `confirm_delete_all` — an unfiltered delete on a
    non-`Active` contract still can't reach the platform.
  - `drop_data()` docstring rewritten to state plainly that it is a
    decommissioning operation restricted to administrators, crossing every
    project, as distinct from the newly-scoped `delete_data`.
  - No client-side project resolution, validation, or default project was
    added — `project_name` is an opaque pass-through string; the platform
    remains the sole authority on which project a caller may act under.
  - `docs/client/index.md`: new "Projects" section, and the removal-operations
    table grows a Scope column and a third row for the unfiltered
    `confirm_delete_all` form.
  - `notebooks/client_tutorial.ipynb`: one markdown cell added ahead of the
    `add_data` example, noting when `project_name` is needed. Code cells unchanged — the parameter is optional, so the existing calls stay valid.
  - `.ai-context/CONTEXT.md`: added a **Project** entry to the ubiquitous language, noting that a contract itself belongs to no project (only its
    rows do) and that reads are not scoped the way writes are.
  - `.claude/CLAUDE.md`: tightened the docstring convention to explicitly ban
    rST double-backtick literals and field markers (matching the sibling `cross_back` repo's rule) and to require `Args`/`Returns`/`Raises` on every
    applicable docstring. Existing double-backtick usage elsewhere in the package is pre-existing and out of scope; tracked in `.ai-context/TODO.md`
    for a dedicated sweep.

  ## Testing
  - New `respx`-backed tests in `test_contracts_service.py` covering, for both `_add_data` and `_delete_data`: `project_name` present when set, absent when `None`, and present-but-empty when `""` (guards the truthiness-vs-
  `is not None` distinction); `_add_data`'s `project_name` landing in the query string and not the multipart body; `confirm_delete_all` mapping to the wire key `delete_all` (and `confirm_delete_all` itself never reaching the wire, where it would be swept up as a bogus filter); the empty-filters guard raising with no filters and no confirmation, issuing a request with confirmation, and `delete_all` being dropped when filters are also given.
  - New delegation tests in `test_contract_resource.py` asserting non-default `project_name` / `confirm_delete_all` values actually reach the service — the three pre-existing pinned assertions only pinned the default (`None`
    / `False`) case, which would still pass if the parameter were accepted
    and silently dropped.
  - A parametrized test pinning that the `Active`-status check fires ahead of
    `confirm_delete_all`, so the widest deletion the client offers stays
    behind the same local gate as a filtered one. The pre-existing status test only covered the filtered call, which would keep passing if the
    ordering were inverted.
  - Full suite, `ruff check`, `ruff format --check`, and `mypy` all green.

  ## Notes for reviewer
  - `drop_data()` was deliberately left without its own confirmation
    parameter: it's already an admin-only route, so the extra ceremony
    wasn't judged to buy anything. Its service-level counterpart
    `_drop_data_table` now carries the same "every project, `Retired`,
    admin-only" framing as the public method, so the two layers no longer
    describe the operation differently.
  - `_delete_data`'s empty-filters rule is mirrored client-side (raising
    before any request when `filters` is empty and `confirm_delete_all` is `False`), which duplicates a rule the platform also enforces. This was a deliberate choice — the rule is stated in the platform's own 400 response,
    so both sides enforce one rule rather than two that can drift, and it
    saves a round trip on an obvious mistake. By contrast, no client-side guard was added against filter keys that shadow reserved query parameters
    (e.g. a contract column literally named `project_name`) — that would require copying a platform constant the platform doesn't expose, and the
    platform already rejects the realistic collision with a fast 404.




### Documentation


- **data pakcage release** ([`9302679`](https://github.com/sweet-cross/crosscontract/commit/9302679cbdc5d0964860d515eda1a32c9b876c72))


### Chores


- **action update** ([`8c24cb0`](https://github.com/sweet-cross/crosscontract/commit/8c24cb0614faf86a1973d64080fd2973600e7519))



## v0.12.2 (2026-06-18)

### Bug fixes


- **Filter model scenario dimension** ([`e799f66`](https://github.com/sweet-cross/crosscontract/commit/e799f6621177faadd351f54ba456bef6a31f426d))

  ## Pull request overview

  This PR introduces a safeguard in the data-package release pipeline to *prune* sensitive/non-hierarchical dimensions (model/scenario catalogs) down to only the rows referenced by released fact data, reducing the risk of shipping full catalogs unintentionally.

  **Changes:**
  - Add `PRUNE_DIMENSIONS` and `_filter_pruned_dimensions()` to restrict `dim_model` / `dim_scenario` rows to referenced keys before FK cleanup.
  - Wire `_filter_pruned_dimensions()` into `resolve_resources()` ahead of `_drop_dangling_foreign_keys()`.
  - Add unit + wiring tests covering single-key and composite-key pruning behavior and edge cases.

  ### Reviewed changes

  Copilot reviewed 2 out of 2 changed files in this pull request and generated 6 comments.

  | File | Description | | ---- | ----------- | | `src/crosscontract/release/data_package/_resolve_resource.py` | Adds pruned-dimension filtering logic and integrates it into resource resolution. | | `src/tests/release/data_package/test_resolve_resource.py` | Adds test fixtures and coverage for pruning behavior and end-to-end wiring via `resolve_resources()`. |



## v0.12.1 (2026-06-17)

### Bug fixes


- **Include refernced resource in data package** ([`2120961`](https://github.com/sweet-cross/crosscontract/commit/2120961f0a0548988ca9a1a3ff7471c7e3cd5dba))

  ## Pull request overview

  This PR updates the data package release pipeline to automatically include resources referenced via foreign keys (e.g., dimensions) so exported Frictionless data packages are self-contained by default. It also adds an opt-out flag to skip reference resolution while pruning now-dangling foreign keys to keep the descriptor Frictionless-compliant.

  **Changes:**
  - Add `resolve_references` flag (default `True`) to `create_data_package()` / `resolve_resources()` and wire it through.
  - Implement referenced-resource collection and pruning of dangling foreign keys in released schemas.
  - Expand test coverage for referenced resource inclusion and foreign-key pruning behavior.

  ### Reviewed changes

  Copilot reviewed 6 out of 7 changed files in this pull request and generated 2 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | uv.lock | Updates locked metadata (markers) and bumps local package version to 0.12.0. | | pyproject.toml | Extends mypy exclude list to include `main_dev.py`. | | src/crosscontract/release/data_package/create_data_package.py | Adds `resolve_references` parameter and forwards it to `resolve_resources`. | | src/crosscontract/release/data_package/_resolve_resource.py | Adds referenced-resource resolution + foreign key pruning logic; updates resolver API. | | src/tests/release/data_package/test_resolve_resource.py | Adds tests for collecting referenced resources and pruning dangling foreign keys; expands resolve_resources tests. | | src/tests/release/data_package/test_create_data_package.py | Updates mocks and adds coverage to ensure `resolve_references` is passed through. | | src/tests/release/data_package/conftest.py | Adds `make_dimension` fixture for dimension-like registry variables. | </details>



## v0.12.0 (2026-06-16)

### Features


- **Data package** ([`6108ca8`](https://github.com/sweet-cross/crosscontract/commit/6108ca81ad48764db97f077fef1f559b8dd82b30))

  ## Pull request overview

  Adds a new “release/data_package” pipeline that exports CROSS contracts + fetched data as a Frictionless Data Package (zip on disk), backed by a new internal `_standards.frictionless` Pydantic mirror of the upstream Frictionless schemas.

  **Changes:**
  - Introduces permissive Frictionless descriptor/schema models under `crosscontract._standards.frictionless` plus shared internal helpers under `crosscontract._helpers`.
  - Implements data package release spec models + resolver/writer functions and wires a new public entry point `create_data_package`.
  - Refactors metadata models (`Contributor`/`Source`/`License`) and contract metadata list handling to align with the new standards layer, and adds/updates tests accordingly.

  ### Reviewed changes

  Copilot reviewed 54 out of 60 changed files in this pull request and generated 11 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | uv.lock | Bumps local package version in lockfile. | | src/crosscontract/transformations/fetch/fetch_spec.py | Makes `FetchSpecMixin` require `contract` and adds `format` for release output. | | src/crosscontract/release/data_package/release_specification.py | Adds release spec models for packages/resources and validation rules. | | src/crosscontract/release/data_package/create_data_package.py | Adds orchestrator to load spec, resolve resources, and write package zip. | | src/crosscontract/release/data_package/_resolve_resource.py | Adds fetch/build/resolve logic to turn registry variables into Frictionless resources. | | src/crosscontract/release/data_package/_resolve_package.py | Adds zip writer that emits data files + datapackage descriptors. | | src/crosscontract/release/data_package/__init__.py | Re-exports new release spec + `create_data_package`. | | src/crosscontract/release/__init__.py | Updates public release exports to new adapter surface. | | src/crosscontract/contracts/contracts/base_contract.py | Renames identifier pattern constant to `CONTRACT_NAME_PATTERN`. | | src/crosscontract/contracts/contracts/cross_contract.py | Switches contributors/licenses to `OptionalNonEmptyList`; renames DataSource→Source. | | src/crosscontract/contracts/contracts/metadata_models.py | Re-bases curated metadata models on `_standards.frictionless` leaf models. | | src/crosscontract/contracts/schema/schema.py | Updates YAML/JSON reader import to new `_helpers` module. | | src/crosscontract/contracts/utils.py | Removes old YAML/JSON reader (now in `_helpers`). | | src/crosscontract/release/data_package/data_resource.py | Removes retired bespoke release descriptor class. | | src/crosscontract/release/data_package/data_package.py | Removes retired bespoke package descriptor class. | | src/crosscontract/_helpers/_pydantic.py | Adds `OptionalNonEmptyList` validator helper. | | src/crosscontract/_helpers/_io.py | Adds YAML/JSON read + dump helpers used across codebase. | | src/crosscontract/_helpers/__init__.py | Exposes internal helper utilities. | | src/crosscontract/_standards/frictionless/fields.py | Adds permissive Frictionless field models + constraints. | | src/crosscontract/_standards/frictionless/table_schema.py | Adds permissive Frictionless TableSchema model with normalization/dispatch. | | src/crosscontract/_standards/frictionless/metadata.py | Adds composable Frictionless metadata models and validators/serializers. | | src/crosscontract/_standards/frictionless/descriptors.py | Adds `DataResource`/`DataPackage` descriptor compositions. | | src/crosscontract/_standards/frictionless/__init__.py | Exposes Frictionless standard models internally. | | src/crosscontract/_standards/__init__.py | Declares `_standards` internal package. | | src/tests/transformations/fetch/test_fetch_spec.py | Updates tests for new required `contract` field (one case still missing it). | | src/tests/release/data_package/conftest.py | Adds fixtures for package/resource spec and mock registry variables. | | src/tests/release/data_package/test_resolve_resource.py | Adds unit tests for resource fetch/build/resolve behavior. | | src/tests/release/data_package/test_resolve_package.py | Adds unit tests for zip writer and descriptor round-tripping. | | src/tests/release/data_package/test_release_specification.py | Adds tests for spec validation (e.g., unique resource names). | | src/tests/release/data_package/test_create_data_package.py | Adds orchestrator tests (incl. end-to-end with fake registry). | | src/tests/release/data_package/__init__.py | New test package marker. | | src/tests/release/__init__.py | New test package marker. | | src/tests/release/data_package/test_data_resource.py | Removes tests for retired bespoke descriptor class. | | src/tests/release/data_package/test_data_package.py | Removes tests for retired bespoke package class. | | src/tests/contracts/test_utils.py | Removes tests tied to deleted `contracts.utils.read_yaml_or_json_file`. | | src/tests/contracts/contracts/test_metadata_models.py | Updates tests for DataSource→Source and new License validation message. | | src/tests/conftest.py | Updates factory comment/pattern reference (still mentions retired class in comment). | | src/tests/_standards/frictionless/test_table_schema.py | Adds coverage for standards TableSchema normalization/dispatch. | | src/tests/_standards/frictionless/test_metadata.py | Adds coverage for standards metadata blocks. | | src/tests/_standards/frictionless/test_descriptors.py | Adds coverage for standards resource/package composition + round-trip. | | src/tests/_standards/frictionless/__init__.py | New test package marker. | | src/tests/_standards/__init__.py | New test package marker. | | src/tests/_helpers/test_pydantic.py | Adds coverage for `OptionalNonEmptyList`. | | src/tests/_helpers/test_io.py | Adds coverage for YAML/JSON read + dump helpers and formatting. | | src/tests/_helpers/__init__.py | New test package marker. | | main_dev.py | Adds a dev script (currently includes hardcoded credentials). | | .claude/CLAUDE.md | Updates architecture docs to include `_standards` and release adapter. | | .ai-context/TODO.md | Updates TODOs for release adapter follow-ups and removes obsolete items. | | .ai-context/prds/2026-06-14-release-data-package-adapter.md | Adds PRD describing the release adapter feature. | | .ai-context/prds/.gitignore | Removes ignore pattern. | | .ai-context/issues/2026-06-14-release-data-package-adapter/01-spec-models.md | Adds implementation task note. | | .ai-context/issues/2026-06-14-release-data-package-adapter/02-adapter-build-helpers.md | Adds implementation task note. | | .ai-context/issues/2026-06-14-release-data-package-adapter/03-adapter-orchestration.md | Adds implementation task note. | | .ai-context/issues/2026-06-14-release-data-package-adapter/04-retire-and-wire-exports.md | Adds implementation task note. | | .ai-context/issues/2026-06-14-release-data-package-adapter/05-unit-tests.md | Adds implementation task note. | | .ai-context/issues/2026-06-14-release-data-package-adapter/06-integration-tests.md | Adds implementation task note. | | .ai-context/issues/.gitignore | Removes ignore pattern. | | .ai-context/CONTEXT.md | Updates glossary/context for the new release adapter approach. | | .ai-context/adrs/0003-release-is-a-contract-to-frictionless-adapter.md | Adds ADR formalizing the new release adapter design. | | .ai-context/adrs/0002-metadata-follows-frictionless-with-deviations.md | Clarifies two-layer metadata approach (curated vs faithful mirror). | </details>

  Co-authored-by: Copilot Autofix powered by AI <175728472+Copilot@users.noreply.github.com>



## v0.11.1 (2026-06-12)

### Bug fixes


- **Transformations** ([`2176fc7`](https://github.com/sweet-cross/crosscontract/commit/2176fc75a4bc1e05cfceba0f662c7470625a8749))

  ## Pull request overview

  Adds a new `crosscontract.transformations` package to support declarative fetch-shaping and pandas DataFrame transformations, with accompanying unit tests and supporting documentation updates.

  **Changes:**
  - Introduces declarative fetch specs (`FetchSpecMixin`, `ColumnAggregation`, `LevelKeepSpec`) that serialize into the raw shapes expected by `CrossDataVariable.get_data`.
  - Adds transformation specs + pure functions for common DataFrame operations (map values, rename columns, drop columns).
  - Adds a comprehensive pytest suite for the new transformation/fetch behavior and strengthens an existing aggregation equivalence test.

  ### Reviewed changes

  Copilot reviewed 16 out of 20 changed files in this pull request and generated 2 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | uv.lock | Updates lock metadata (including editable project version and marker normalization). | | src/crosscontract/transformations/__init__.py | Exposes the new transformations public API surface. | | src/crosscontract/transformations/fetch/__init__.py | Re-exports fetch-spec types. | | src/crosscontract/transformations/fetch/aggregation_spec.py | Adds validated aggregation directive models (including dict disambiguation). | | src/crosscontract/transformations/fetch/fetch_spec.py | Adds `FetchSpecMixin.get_data_kwargs` shaping logic. | | src/crosscontract/transformations/transformation/__init__.py | Re-exports transformation specs and pure functions. | | src/crosscontract/transformations/transformation/base.py | Introduces a strict base model for transformation specs (`extra='forbid'`). | | src/crosscontract/transformations/transformation/column_transformations.py | Adds `map_column_values` + `MapColumnValues` spec. | | src/crosscontract/transformations/transformation/dataframe_transformations.py | Adds `rename_columns`/`drop_columns` + corresponding specs. | | src/tests/transformations/__init__.py | Creates tests package for transformations. | | src/tests/transformations/fetch/__init__.py | Creates fetch tests package. | | src/tests/transformations/fetch/test_aggregation_spec.py | Tests `ColumnAggregation` parsing/dumping and validation. | | src/tests/transformations/fetch/test_fetch_spec.py | Tests `FetchSpecMixin.get_data_kwargs` output shapes and validation. | | src/tests/transformations/transformation/__init__.py | Creates transformation tests package. | | src/tests/transformations/transformation/test_colum_transformations.py | Tests `map_column_values` behavior and edge cases. | | src/tests/transformations/transformation/test_dataframe_transformations.py | Tests `rename_columns` / `drop_columns` behavior and errors. | | src/tests/transformations/transformation/test_transformation_specs.py | Tests spec/application parity + discriminator union behavior. | | src/tests/registry/test_data_variable.py | Adds regression test ensuring empty `keep` matches plain `level`. | | src/crosscontract/contracts/contracts/metadata_models.py | Expands `License` docstring attribute documentation. | | .ai-context/CONTEXT.md | Documents terminology for “Transformation” vs “Build spec”. | </details>



## v0.11.0 (2026-06-10)

### Features


- **Data package** ([`0a924e6`](https://github.com/sweet-cross/crosscontract/commit/0a924e64dc2b8c06bdf9af908148b60369c18e87))

  ## Pull request overview

  This PR introduces a Frictionless Data Package release artifact (`CrossDataPackage`) alongside existing data-resource support, and tightens validation/serialization to better match Frictionless wire formats.

  **Changes:**
  - Add `CrossDataPackage` model with `to_descriptor()` and `to_file()` for JSON/YAML emission.
  - Strengthen Frictionless-related constraints (contract `name` pattern; data-resource `path` validation; omit `None` fields in descriptors).
  - Add comprehensive tests + vendored Frictionless `data-package.json` schema for compliance checks.

  ### Reviewed changes

  Copilot reviewed 13 out of 14 changed files in this pull request and generated 5 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | uv.lock | Bumps locked package version to 0.10.3. | | src/tests/release/data_package/test_data_resource.py | Expands resource descriptor/path/metadata tests (includes new path constraint cases). | | src/tests/release/data_package/test_data_package.py | Adds end-to-end tests for data-package descriptor + file output + schema validation. | | src/tests/release/data_package/data-package.json | Adds Frictionless Data Package JSON Schema fixture used by tests. | | src/tests/contracts/contracts/test_contracts.py | Adds tests for updated Frictionless-compatible contract name constraints. | | src/tests/conftest.py | Pins factory `name` to a Frictionless-legal lowercase value for release tests. | | src/crosscontract/release/data_package/data_resource.py | Tightens `path` constraints and excludes `None` fields in `to_descriptor()`. | | src/crosscontract/release/data_package/data_package.py | Introduces `CrossDataPackage` model and JSON/YAML serialization. | | src/crosscontract/release/data_package/__init__.py | Exports `CrossDataPackage` from the subpackage. | | src/crosscontract/release/__init__.py | Re-exports `CrossDataPackage` at `crosscontract.release` level. | | src/crosscontract/contracts/contracts/cross_contract.py | Normalizes empty optional metadata lists to `None` prior to serialization. | | src/crosscontract/contracts/contracts/base_contract.py | Introduces `FRICTIONLESS_NAME_PATTERN` and applies it to contract `name`. | | .ai-context/TODO.md | Captures an open design decision around `tags` vs Frictionless `keywords`. | </details>

  <details> <summary>Comments suppressed due to low confidence (2)</summary>

  **src/tests/release/data_package/test_data_resource.py:154**
  * This call line exceeds the repo’s ruff line-length limit (E501). Wrap the arguments across lines to avoid lint failures in tests.
  **src/tests/release/data_package/test_data_resource.py:144**
  * This test function definition exceeds the repo’s ruff line-length limit (E501). Please wrap the parameters onto multiple lines to keep lint passing. </details>



## v0.10.3 (2026-06-10)

### Bug fixes


- **Data resource** ([`778c70a`](https://github.com/sweet-cross/crosscontract/commit/778c70a188bb93800582c91b659c2f184cfb777b))

  ## Pull request overview

  This PR introduces a new “release” surface area to represent a Frictionless-style **Data Resource** (a `CrossContract` bound to a physical data file) and adds initial tests/docs for it.

  **Changes:**
  - Add `CrossDataResource` model under `crosscontract.release`, including computed `profile` and path/format validation.
  - Add pytest coverage for `CrossDataResource` and a shared `contract_factory` fixture for release tests.
  - Update internal context docs to define “Data Resource / Data specification / Data Package” terminology; bump lockfile version.

  ### Reviewed changes

  Copilot reviewed 7 out of 8 changed files in this pull request and generated 4 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | `uv.lock` | Updates locked package version to `0.10.2`. | | `src/crosscontract/release/data_package/data_resource.py` | Adds the `CrossDataResource` model (contract + file-binding metadata). | | `src/crosscontract/release/data_package/__init__.py` | Exports `CrossDataResource` from the data_package submodule. | | `src/crosscontract/release/__init__.py` | Exports `CrossDataResource` as the release package public API. | | `src/tests/conftest.py` | Adds a root-level `contract_factory` fixture for tests outside `crossclient/`. | | `src/tests/release/test_data_resource.py` | Adds tests for `CrossDataResource` construction, profile computation, and validation. | | `.ai-context/CONTEXT.md` | Documents release/distribution terminology and intended behavior. | </details>



## v0.10.2 (2026-06-10)

### Bug fixes


- **Metadata extension** ([`6f29341`](https://github.com/sweet-cross/crosscontract/commit/6f29341977c80bc748b814ddc6fcfe4151bd6e68))

  ## Pull request overview

  This PR extends the contract metadata model to support Frictionless-aligned provenance/licensing fields by introducing dedicated Pydantic models and wiring them into `CrossMetaData`, along with tests and documentation updates.

  **Changes:**
  - Add `Contributor`, `DataSource`, and `License` Pydantic models (strict `extra="forbid"`) and document intentional Frictionless deviations.
  - Extend `CrossMetaData` with `contributors`, `sources`, and `licenses` fields.
  - Add unit tests and update docs/reference pages to include the new metadata models.

  ### Reviewed changes

  Copilot reviewed 9 out of 10 changed files in this pull request and generated 3 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | uv.lock | Updates locked editable package version metadata. | | src/tests/crossclient/conftest.py | Updates test factory to build valid nested `licenses` metadata. | | src/tests/contracts/contracts/test_metadata_models.py | Adds tests for new metadata models and validation behavior. | | src/crosscontract/contracts/contracts/metadata_models.py | Introduces new metadata Pydantic models (`Contributor`, `DataSource`, `License`). | | src/crosscontract/contracts/contracts/cross_contract.py | Adds new metadata fields to `CrossMetaData` and imports models. | | docs/reference/contracts.md | Exposes `metadata_models` in the API reference. | | docs/contracts/metadata.md | Documents new metadata fields and Frictionless relationship/deviations. | | .claude/CLAUDE.md | Updates repository guidance to include the new vendored Frictionless schema file. | | .ai-context/adrs/0002-metadata-follows-frictionless-with-deviations.md | Adds ADR clarifying Frictionless alignment and deliberate departures. | | .ai-context/additional_info/tabular-data-resource.json | Adds vendored upstream Frictionless schema reference. | </details>


### Chores


- **Claude setup** ([`60eaff8`](https://github.com/sweet-cross/crosscontract/commit/60eaff8579ad0f631df111c77cb28f576a3a917a))



## v0.10.1 (2026-06-05)

### Bug fixes


- **parquet for data upload** ([`7499ea6`](https://github.com/sweet-cross/crosscontract/commit/7499ea6fe2fb6ddfcfa27a3e30a5ecd02c1f122f))

  ## Pull request overview

  This PR updates the CrossClient contract data upload path to send DataFrames as Parquet instead of CSV, aligning uploads with the existing Parquet-based download path and improving fidelity/efficiency for typed data interchange.

  **Changes:**
  - Switch `ContractService._add_data()` upload serialization from CSV to Parquet (multipart file upload).
  - Set Parquet filename and MIME type for the uploaded payload.
  - Remove a stale CSV-related comment in the Parquet-based `_get_data()` path.





## v0.10.0 (2026-05-22)

### Features


- **delete contract data with client** ([`6bb9767`](https://github.com/sweet-cross/crosscontract/commit/6bb97676b8249c0c62620874e4732d5dced7739c))

  ## Pull request overview

  Adds a client-side API for deleting a *filtered subset* of contract data (row-level deletes) via the crossclient SDK, complementing the existing full-table `drop_data()` behavior.

  **Changes:**
  - Introduced `ContractService._delete_data()` to call `DELETE /contract/{name}/data` with equality filters encoded as query parameters (including repeated params for list values).
  - Added `ContractResource.delete_data()` as the public entry point, with a local guard requiring cached status to be `"Active"`.
  - Added pytest coverage for service- and resource-level delete behavior; updated `uv.lock` to reflect the current package version.

  ### Reviewed changes

  Copilot reviewed 4 out of 5 changed files in this pull request and generated 3 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | uv.lock | Updates locked editable package version to 0.9.0. | | src/crosscontract/crossclient/services/contract_service.py | Adds `_delete_data()` implementation and filter typing/serialization. | | src/crosscontract/crossclient/services/contract_resource.py | Adds `delete_data()` public method with status guard and typed filters. | | src/tests/crossclient/contracts/test_contracts_service.py | Adds tests validating query-param encoding and error propagation for `_delete_data()`. | | src/tests/crossclient/contracts/test_contract_resource.py | Adds tests validating `delete_data()` delegation and non-Active status behavior. | </details>

  Co-authored-by: Copilot Autofix powered by AI <175728472+Copilot@users.noreply.github.com>


### Documentation


- **warn against skip-ci token in PR titles and bodies** ([`eadbdc5`](https://github.com/sweet-cross/crosscontract/commit/eadbdc5bd0a2a9248bd05850f1236d477ad91b2f))

  GitHub scans the squash-merge commit message (PR title plus body) for the built-in skip-ci token and suppresses downstream workflows when it finds one. A prior PR re-introduced that token in its description while explaining the fix, breaking check_pr_main on the next dev to main PR. Add a note to the workflow header so future contributors avoid the same trap.


### Chores


- **replace [skip ci] with custom [skip release] marker** ([`effae1d`](https://github.com/sweet-cross/crosscontract/commit/effae1d75b037e66b271381a3dcdcf4b802420a9))

  GitHub's [skip ci] token suppresses both push and pull_request workflow runs whose head commit carries it. That broke check_pr_main on dev to main PRs whose head was the PSR version-bump commit.

  Switch to a custom [skip release] marker that PSR writes into its bump commit message and that release_dev_branch.yml explicitly checks. GitHub does not recognize this token, so dev to main PRs run check_pr_main normally, but Release Dev Branch still skips itself on PSR's own commits and avoids re-running the full test matrix.



## v0.9.0 (2026-05-08)



### Features


- **Add colors** ([`b060520`](https://github.com/sweet-cross/crosscontract/commit/b060520a890513f102099fc0e2fb7009848bc477))

  ## Pull request overview

  Adds optional `color` support to dimension contracts across the schema template, registry dimension wrappers, tests, and documentation to enable downstream visualization use-cases (e.g., plotting).

  **Changes:**
  - Extend the rigid `DimensionSchema` template with an optional `color` field (hex format constraints) and document it.
  - Add `color_map` to registry-side dimension variables, mirroring `label_map` behavior and introducing caching.
  - Add/extend tests to include the `color` field in dimension fixtures and verify `color_map` behavior.

  ### Reviewed changes

  Copilot reviewed 5 out of 5 changed files in this pull request and generated 4 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | src/crosscontract/registry/variables/base_dimension.py | Adds cached `color_map` accessor and clears its cache alongside existing caches. | | src/crosscontract/contracts/schema/subschemas/dimension.py | Adds `color` field to the rigid Dimension schema template and updates its docstring. | | src/tests/registry/test_dimensions.py | Updates dimension test fixtures to include `color` and adds a new `TestColorMap` suite. | | src/tests/contracts/schema/subschemas/test_dimension_schema.py | Verifies `color` is present in schema fields when loading a Dimension contract from YAML. | | docs/contracts/contract_types.md | Updates Dimension contract documentation to include `color` in the field list (table format). | </details>



## v0.8.7 (2026-04-28)



### Bug fixes


- **skip unparseable commits in changelog template** ([`d754da6`](https://github.com/sweet-cross/crosscontract/commit/d754da6dbdcb15ba8a3be88b6a18cec0a9f98534))

  Fixing error in change logs

- **improve changelog messages** ([`58a44b0`](https://github.com/sweet-cross/crosscontract/commit/58a44b05b07509365b6c67676d0606acdb45c48b))

  Getting changelog from the PR commit messages



## v0.8.6 (2026-04-28)



### Bug fixes


- **versioning on dev** ([`55c7889`](https://github.com/sweet-cross/crosscontract/commit/55c7889601a64872ba9f524b2835604be1465bda))

- **Registry identify dimensions** ([`5808b99`](https://github.com/sweet-cross/crosscontract/commit/5808b99cdb0c5478c6aa94ae3850ba45de4cd4f7))

  ## Pull request overview

  This PR updates the registry layer to identify and wrap contracts based on their declared contract/schema type (Dimension vs FlexibleDimension vs data variable), rather than relying on name prefixes like `dim_`. It also introduces a registry-side abstraction for dimensions that supports both hierarchical and non-hierarchical dimension contracts.

  **Changes:**
  - Add `CrossBaseVariable` / `CrossBaseDimension` and a new `CrossFlexibleDimension` wrapper; make `CrossDimension` inherit from the new dimension base.
  - Update `CrossRegistry.add_variable()` to decide wrappers using `ContractResource.is_dimension` and `contract.contract_type`, and to hydrate FKs with both dimension types.
  - Update tests and tutorial notebook to use `parent_id` and to cover flexible dimensions + flexible-dimension FK behavior; bump lock version.

  ### Reviewed changes

  Copilot reviewed 12 out of 14 changed files in this pull request and generated 2 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | uv.lock | Bumps package version to 0.8.5 in the lockfile. | | src/crosscontract/registry/registry.py | Switches contract discovery/filtering and variable loading to type-based logic; adds `get_contract_overview`. | | src/crosscontract/registry/variables/base_variable.py | Introduces shared registry-side base with common contract/data access. | | src/crosscontract/registry/variables/base_dimension.py | Introduces shared dimension base and `label_map` for all dimension types. | | src/crosscontract/registry/variables/flexible_dimension.py | Adds wrapper for non-hierarchical (flexible) dimensions. | | src/crosscontract/registry/variables/dimension.py | Moves hierarchical dimension wrapper onto the new dimension base; updates to `parent_id`. | | src/crosscontract/registry/variables/data_variable.py | Allows dimensions to be either hierarchical or flexible; prevents hierarchical aggregation on flexible dimensions. | | src/crosscontract/registry/variables/__init__.py | Exposes the new variable/dimension wrapper types. | | src/crosscontract/registry/__init__.py | Re-exports the new types from `crosscontract.registry`. | | src/tests/registry/conftest.py | Updates test ContractResource mocks to include `is_dimension`. | | src/tests/registry/test_registry.py | Updates registry tests for contract-type filtering and flexible dimension behavior. | | src/tests/registry/test_dimensions.py | Updates dimension fixtures/schema to use `parent_id` and explicit `primaryKey`. | | src/tests/registry/test_data_variable.py | Adds coverage for aggregation rejection on flexible dimensions; updates fixtures. | | notebooks/registry_tutorial.ipynb | Clears outputs and updates example code to use `parent_id`. | </details>


### Chores


- **new actions with dev branch** ([`487d9cf`](https://github.com/sweet-cross/crosscontract/commit/487d9cf7271e854661d8b129d5faf35a388eaba3))



## v0.8.5 (2026-04-28)



### Bug fixes


- **introduce contract types at the client level** ([`9c7b548`](https://github.com/sweet-cross/crosscontract/commit/9c7b548c42816ab14ac378cb880784d0ee15ac6f))

  ## Pull request overview

  This PR updates the CrossClient contract surface to carry `contract_type` through client resources and adds optional server-side filtering by contract type when listing contracts.

  **Changes:**
  - Parse contract responses via a centralized `ContractResource.from_response()` payload shape (including `name`, `status`, and `contract_type`).
  - Add `contract_type` filtering to `ContractService.get_list()` and corresponding tests.
  - Introduce `.claude/` repository guidance/config files.

  ### Reviewed changes

  Copilot reviewed 6 out of 7 changed files in this pull request and generated 5 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | `uv.lock` | Updates locked editable package version to `0.8.4`. | | `src/crosscontract/crossclient/services/contract_service.py` | Adds optional `contract_type` query filtering and switches to `ContractResource.from_response()` parsing. | | `src/crosscontract/crossclient/services/contract_resource.py` | Adds response payload validation, persists `contract_type`, and adds `is_dimension` helper. | | `src/tests/crossclient/contracts/test_contracts_service.py` | Updates expected response payloads and adds query-param assertions for filtering. | | `src/tests/crossclient/contracts/test_contract_resource.py` | Refactors resource construction around server-style payloads; adds `is_dimension` tests. | | `.claude/settings.local.json` | Adds Claude local permissions config. | | `.claude/CLAUDE.md` | Adds repository workflow/architecture guidance for Claude. | </details>



## v0.8.4 (2026-04-20)



### Bug fixes


- **refernce validation at the BaseContract using resolver** ([`04c12fd`](https://github.com/sweet-cross/crosscontract/commit/04c12fd0d3e70693dacb1d829bb6ff4a16a0b1a9))

  ## Pull request overview

  Adds reference validation to `BaseContract` using a resolver abstraction, and provides tests to verify existence/field integrity checks plus optional star-schema enforcement (default on for `CrossContract`).

  **Changes:**
  - Introduce `ContractResolver` protocol for resolving referenced contracts by name.
  - Add `BaseContract.validate_references(...)` with aggregated error reporting and optional star-schema enforcement.
  - Add `CrossContract.validate_references(...)` wrapper that defaults `enforce_star_schema=True`, plus comprehensive unit tests.

  ### Reviewed changes

  Copilot reviewed 4 out of 4 changed files in this pull request and generated 3 comments.

  | File | Description | | ---- | ----------- | | `src/crosscontract/contracts/contracts/base_contract.py` | Implements resolver-based reference validation with optional star-schema checks and aggregated errors. | | `src/crosscontract/contracts/contracts/cross_contract.py` | Adds a `validate_references` override that enables star-schema enforcement by default. | | `src/crosscontract/contracts/contracts/resolvers.py` | Introduces `ContractResolver` protocol used by contract reference validation. | | `src/tests/contracts/contracts/test_contract_reference_validation.py` | Adds tests covering pass/fail cases, aggregation, and star-schema behavior for `BaseContract`/`CrossContract`. |



## v0.8.3 (2026-04-20)



### Bug fixes


- **Flexible dimension** ([`c0a8378`](https://github.com/sweet-cross/crosscontract/commit/c0a8378ef3b4e7ad73f27b337e989a53780ff31a))

  ## Pull request overview

  This PR introduces a new “FlexibleDimension” schema type by adding a reusable base dimension schema, plus a mechanism for schema subclasses to enforce mandatory field presence/type.

  **Changes:**
  - Added `BaseDimensionSchema` and refactored `DimensionSchema` to inherit shared dimension invariants.
  - Added `FlexibleDimensionSchema` with mandatory-field validation support in `TableSchema`.
  - Added/updated tests for base-dimension invariants and flexible-dimension mandatory fields.

  ### Reviewed changes

  Copilot reviewed 9 out of 10 changed files in this pull request and generated 6 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | src/tests/contracts/schema/subschemas/test_flexible_dimension.py | New tests for mandatory field enforcement and inherited dimension invariants. | | src/tests/contracts/schema/subschemas/test_base_dimension.py | New tests validating abstract base behavior, primary key requirement, and self-only foreign keys. | | src/crosscontract/contracts/schema/subschemas/value_variable.py | New module location for `ValueVariableSchema` (module naming change). | | src/crosscontract/contracts/schema/subschemas/flexible_dimension.py | Adds `FlexibleDimensionSchema` and declares mandatory fields. | | src/crosscontract/contracts/schema/subschemas/dimension.py | Switches `DimensionSchema` to inherit from `BaseDimensionSchema` and uses `deepcopy` for template injection. | | src/crosscontract/contracts/schema/subschemas/base_dimension.py | Introduces shared validators for dimension-like schemas. | | src/crosscontract/contracts/schema/subschemas/__init__.py | Updates exports/imports to new module layout and adds new schemas to `__all__`. | | src/crosscontract/contracts/schema/schema.py | Adds `MandatoryField` and a `TableSchema` validator enforcing subclass mandatory fields. | | src/crosscontract/contracts/schema/reference/primary_key.py | Adds a `fields` convenience property to `PrimaryKey`. | | src/crosscontract/contracts/schema/__init__.py | Exports `FlexibleDimensionSchema` at the package level. | </details>



## v0.8.2 (2026-04-16)



### Bug fixes


- **other category naming** ([`2ca46d7`](https://github.com/sweet-cross/crosscontract/commit/2ca46d78e689b8b7892b37fc2b4cffb10a9e7005))

  ## Pull request overview

  Updates the dimension “other” category naming convention and related validation messaging across Pandera checks, tests, and documentation.

  **Changes:**
  - Switch “other” sibling ID convention for non-root levels from `other_<parent_id>` to `<parent_id>_other`.
  - Rename Pandera dimension check `name=` prefixes from `DimensionError` to `DimensionCheck`.
  - Update docs/tests to reflect the new naming and check labeling.

  ### Reviewed changes

  Copilot reviewed 4 out of 4 changed files in this pull request and generated 5 comments.

  | File | Description | | ---- | ----------- | | `src/crosscontract/contracts/schema/adapters/_pandera_dimension_checks.py` | Updates Pandera check names and changes `_check_other_entries` expected sibling ID format. | | `src/tests/contracts/schema/adapters/pandera/test_integration_dimension_schema.py` | Adjusts integration test data and error filtering to match new naming/check prefix. | | `src/tests/contracts/schema/adapters/pandera/test_dimension_check.py` | Updates unit tests for `_check_other_entries` to the new `<parent_id>_other` convention. | | `docs/contracts/contract_types.md` | Updates dimension contract docs for the “other” naming rule and id character description. |



## v0.8.1 (2026-04-16)



### Bug fixes


- **allow capital letters for dimension ids (to allow for iso codes)** ([`4496e6a`](https://github.com/sweet-cross/crosscontract/commit/4496e6a2c2b977d0e6201f22bb207193e4ed454b))



## v0.8.0 (2026-04-16)



### Features


- **from_/to_server methods for CrossContract** ([`73af93a`](https://github.com/sweet-cross/crosscontract/commit/73af93a56c657d67579f012354e8c36b7184dc55))

  ## Pull request overview

  Adds explicit server/request serialization helpers for `CrossContract` and updates the crossclient contract service/resource flow to use them, ensuring Dimension contracts can round-trip cleanly with server payloads.

  **Changes:**
  - Introduce `CrossContract.to_server()` and `CrossContract.from_server()` to normalize request/response payloads (notably stripping `tableschema` for Dimension contracts).
  - Update `ContractService` to use these helpers when creating and fetching contracts.
  - Adjust `ContractResource.refresh()` behavior (and tests) to refresh both contract details and status.

  ### Reviewed changes

  Copilot reviewed 5 out of 5 changed files in this pull request and generated 4 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | `src/crosscontract/contracts/contracts/cross_contract.py` | Adds `to_server()` / `from_server()` with Dimension-specific `tableschema` handling. | | `src/crosscontract/crossclient/services/contract_service.py` | Uses new (de)serialization helpers for create/get/list; docstring typo fix. | | `src/crosscontract/crossclient/services/contract_resource.py` | `refresh()` now consumes a `ContractResource` from the service and updates status. | | `src/tests/crossclient/contracts/test_contract_resource.py` | Updates refresh tests to mock `ContractService.get()` returning a `ContractResource`; adds status refresh assertion. | | `src/tests/contracts/contracts/test_contracts.py` | Adds roundtrip tests for `to_server()`/`from_server()`. | </details>



## v0.7.0 (2026-04-02)



### Features


- **28 feature contract types** ([`9386f51`](https://github.com/sweet-cross/crosscontract/commit/9386f51693fbdd5971e600bf701a5cbe4185a7f6))

  ## Pull request overview

  Adds contract “type” support to the contracts layer by introducing a discriminator-based `TableSchema` union and routing logic in `CrossContract`, with accompanying schema subclasses and tests.

  **Changes:**
  - Introduce `contract_type` on `CrossContract` and inject `table_type` into `tableschema` for discriminator-based schema selection.
  - Add `DimensionSchema` / `ValueVariableSchema` subclasses and export them from the schema package.
  - Add a new test suite validating contract-type routing and the injection helper behavior.

  ### Reviewed changes

  Copilot reviewed 9 out of 9 changed files in this pull request and generated 4 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | `src/crosscontract/contracts/contracts/cross_contract.py` | Adds `contract_type`, discriminated `tableschema` union, and pre-validation injection helper. | | `src/crosscontract/contracts/schema/schema.py` | Adds `table_type` discriminator field to `TableSchema`. | | `src/crosscontract/contracts/schema/subschemas/dimension_schema.py` | Adds `DimensionSchema` specialization with `table_type="Dimension"`. | | `src/crosscontract/contracts/schema/subschemas/value_variable_schema.py` | Adds `ValueVariableSchema` specialization with `table_type="ValueVariable"`. | | `src/crosscontract/contracts/schema/subschemas/__init__.py` | Exposes new subschemas via package exports. | | `src/crosscontract/contracts/schema/__init__.py` | Re-exports `DimensionSchema` and `ValueVariableSchema`. | | `src/tests/contracts/contracts/test_contract_types.py` | New tests for contract type routing and `_inject_table_type_to_schema`. | | `src/tests/crossclient/conftest.py` | Sets `contract_type="General"` default for the crossclient `CrossContractFactory`. | | `.vscode/launch.json` | Changes shared pytest debug launch config to target a single test. | </details>



## v0.6.0 (2026-03-15)



### Features


- **Flexible aggregation** ([`52e919b`](https://github.com/sweet-cross/crosscontract/commit/52e919bc80f9a6b6cebcdcdea753088312161a74))

  Introduce more flexible aggregations allowing to aggregation at different levels. Fixed typing errors

  Co-authored-by: Copilot Autofix powered by AI <175728472+Copilot@users.noreply.github.com>



## v0.5.0 (2026-03-14)



### Features


- **Registry refinements** ([`0af990f`](https://github.com/sweet-cross/crosscontract/commit/0af990fc65da267ae3fcffa54a64652237a18bfb))

  ## Pull request overview

  Refines the `CrossRegistry`/variable APIs and documentation to make registry usage more convenient (contract overview listing, improved dimension handling, and new docs/tutorial content).

  **Changes:**
  - Added `CrossRegistry.contract_overview` and expanded docs/tutorial coverage for the registry.
  - Changed `CrossDataVariable.dimensions` to be keyed by the foreign key column name (e.g., `"region"`) and updated related tests.
  - Exported `CrossRegistry` at the package top level and added new MkDocs pages/notebook.

  ### Reviewed changes

  Copilot reviewed 11 out of 11 changed files in this pull request and generated 9 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | src/crosscontract/registry/registry.py | Adds `contract_overview`; refines `add_variable` behavior and return typing/docs. | | src/crosscontract/registry/data_variable.py | Changes dimension storage semantics (keyed by FK column), adds `__repr__`, updates labeling/aggregation lookup. | | src/crosscontract/__init__.py | Re-exports `CrossRegistry` from the top-level package. | | src/tests/registry/test_registry.py | Adds coverage for `contract_overview`; updates dimension expectations to `"region"`. | | src/tests/registry/test_data_variable.py | Adds `__repr__` test; updates dimension expectations; adjusts dimension-add semantics tests. | | notebooks/registry_tutorial.ipynb | New tutorial notebook demonstrating `CrossRegistry` usage. | | mkdocs.yml | Adds CrossRegistry section to docs navigation. | | docs/registry/index.md | New CrossRegistry overview page. | | docs/reference/registry.md | New API reference page for registry-related classes. | | docs/index.md | Adds CrossRegistry to package overview. | | docs/about.md | Updates About page text. | </details>



## v0.4.0 (2026-03-13)



### Features


- **Introduce registry** ([`2c18cb1`](https://github.com/sweet-cross/crosscontract/commit/2c18cb1a07dc95bba99071f3607897f92d9d7263))

  ## Pull request overview

  Introduces a new `crosscontract.registry` module to provide a higher-level registry abstraction over CROSS contracts/resources, including support for lazy loading, dimensions, and common data operations.

  **Changes:**
  - Added `CrossRegistry`, `CrossBaseVariable`, `CrossDataVariable`, and `CrossDimension` implementations.
  - Added comprehensive pytest coverage for registry behavior, dimensions, and data variables (filters, aggregation, titles).
  - Expanded public exports in `crossclient` and `contracts.schema` / `contracts.schema.fields`.

  ### Reviewed changes

  Copilot reviewed 14 out of 14 changed files in this pull request and generated 5 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | src/crosscontract/registry/registry.py | Implements the new registry with lazy loading and FK hydration. | | src/crosscontract/registry/base_variable.py | Adds shared variable base (lazy data caching, contract helpers). | | src/crosscontract/registry/data_variable.py | Adds data variable operations: filters, aggregation, title relabeling. | | src/crosscontract/registry/dimension.py | Adds dimension helpers for label maps and ancestor maps. | | src/crosscontract/registry/__init__.py | Exposes the new registry API via package exports. | | src/crosscontract/crossclient/__init__.py | Exposes additional crossclient service types publicly. | | src/crosscontract/contracts/schema/__init__.py | Re-exports commonly used schema types at the package level. | | src/crosscontract/contracts/schema/fields/__init__.py | Exposes `BaseField` in the fields package exports. | | src/tests/registry/conftest.py | Adds shared fixture for creating mocked contract resources. | | src/tests/registry/test_registry.py | Adds tests for registry init/add/get and dunder behavior. | | src/tests/registry/test_dimensions.py | Adds tests for dimension label/ancestor maps and caching. | | src/tests/registry/test_data_variable.py | Adds tests for data variable filtering, aggregation, titles, FK handling. | | src/tests/registry/test_base_variable.py | Adds tests for base variable properties and lazy data caching. | | .claude/worktrees/eager-chebyshev | Adds a worktree/subproject pointer file (likely unintended). | </details>

  <details>



## v0.3.0 (2026-03-08)



### Features


- **validation returns validated dataframe** ([`ae6a389`](https://github.com/sweet-cross/crosscontract/commit/ae6a3896abdf2ce3a46fa2b848b449a321ff281f))



## v0.2.3 (2026-03-08)



### Bug fixes


- **correct format in csv upload for datetime fields** ([`9501a14`](https://github.com/sweet-cross/crosscontract/commit/9501a14685e90b176982c6cf51d6bd043898b453))

  ## Pull request overview

  This PR fixes datetime formatting for CSV uploads in the crossclient by formatting datetime columns according to the contract’s `DateTimeField.format` before sending data to the API.

  **Changes:**
  - Add `_prepare_dataframe_csv_upload()` to format datetime columns (per TableSchema) prior to CSV serialization.
  - Update `ContractResource.add_data()` to upload the prepared DataFrame instead of the raw input.
  - Add unit tests covering `_prepare_dataframe_csv_upload()` for datetime vs non-datetime schemas.

  ### Reviewed changes

  Copilot reviewed 3 out of 3 changed files in this pull request and generated 3 comments.

  | File | Description | | ---- | ----------- | | `src/crosscontract/crossclient/services/contract_resource.py` | Adds DataFrame pre-processing for datetime columns and uses it in `add_data()`. | | `src/crosscontract/crossclient/services/contract_service.py` | Minor formatting change (blank line) in `_add_data()`. | | `src/tests/crossclient/contracts/test_contract_resource.py` | Adds tests for the new CSV-preparation behavior and imports `TableSchema`. |


### Chores


- **rename action** ([`ba3822a`](https://github.com/sweet-cross/crosscontract/commit/ba3822a13175809738a1e814ab8beba0d3a06d09))



## v0.2.2 (2026-03-05)



### Bug fixes


- **publishing** ([`c49159d`](https://github.com/sweet-cross/crosscontract/commit/c49159da933ab30c12a0e5e5b40f2bffd2fd6b89))



## v0.2.1 (2026-03-05)



### Bug fixes


- **docs** ([`937b76f`](https://github.com/sweet-cross/crosscontract/commit/937b76f8fbf30d4615cdb0178bfc8f72ca66e4ce))


### Chores


- **add PyPI-test publish workflow** ([`c852441`](https://github.com/sweet-cross/crosscontract/commit/c85244124aa00a697521ba3b9c1e30577a80fdfa))



## v0.2.0 (2026-03-05)



### Features


- **Pandera adapter with foreign key checks** ([`e1ab1c5`](https://github.com/sweet-cross/crosscontract/commit/e1ab1c52e125dc7da515b3066e9366269c6d83b2))

  ## Pull request overview

  This PR enhances the Pandera adapter/validation layer to support primary key uniqueness and foreign key integrity checks (including self-references), and consolidates DataFrame validation under a new `validate_dataframe` entrypoint.

  **Changes:**
  - Add PK/FK (incl. self-reference) validation checks to `PanderaPandasAdapter` and expose corresponding parameters through `TableSchema.to_pandera_schema`.
  - Replace the old `validate_pandas_dataframe` module with a new `schema.validation.validate_dataframe` function and re-route `TableSchema.validate_dataframe` through it.
  - Add/adjust tests for reference validation and backend-selection error paths.

  ### Reviewed changes

  Copilot reviewed 8 out of 8 changed files in this pull request and generated 7 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | src/crosscontract/contracts/schema/adapters/pandera_adapter.py | Adds PK/FK Pandera checks and schema conversion options to enforce relational constraints. | | src/crosscontract/contracts/schema/schema.py | Extends `to_pandera_schema` to pass PK/FK validation parameters; routes validation via the new `validate_dataframe`. | | src/crosscontract/contracts/schema/validation/validate_dataframe.py | New unified validation entrypoint with backend selection and SchemaValidationError wrapping. | | src/crosscontract/contracts/schema/validation/__init__.py | Exports `validate_dataframe` for package-level access. | | src/crosscontract/contracts/schema/validation/validate_pandas_dataframe.py | Removed legacy validation function/module. | | src/tests/contracts/schema/test_schema.py | Updates default Pandera schema name expectation and adds unsupported-backend test. | | src/tests/contracts/schema/adapters/test_integration_pandera_references.py | New integration tests covering PK/FK checks using the adapter directly. | | src/tests/contracts/contracts/validation/test_pandas_validation.py | Updates tests to use `validate_dataframe` instead of the removed legacy function. | </details>

  * pandera adapter: include primary key checks

  * tests for primary key validation

  * pandera: foreign key check

  refactor of dataframe_validation

  * Update src/crosscontract/contracts/schema/adapters/pandera_adapter.py

  Co-authored-by: Copilot <175728472+Copilot@users.noreply.github.com>

  * Update src/tests/contracts/contracts/validation/test_pandas_validation.py

  * Update src/crosscontract/contracts/schema/schema.py

  * allow for non-lazy evaluation and associated error parsing in pandera SchemaError (singular) in pandera error parsing (non-lazy evaluation).

  * testing

  * typing

  * copilote comments

  ---------


### Refactoring


- **Pandera adapter** ([`b6ba131`](https://github.com/sweet-cross/crosscontract/commit/b6ba1319c54ed9ab994682fabf0cadc4b5852be2))

  ## Pull request overview

  This PR refactors the Pandera adapter implementation to follow a consistent adapter pattern similar to the SQLAlchemy and Pydantic adapters. The refactoring moves Pandera-specific logic from individual field classes into a centralized `PanderaPandasAdapter` class.

  **Changes:**
  - Moved Pandera conversion logic from `converter.py` to `adapters/pandera_adapter.py` with a proper adapter class
  - Removed Pandera-specific methods (`get_pandera_kwargs`, `python_type`, `pandera_type`) from field classes, centralizing this logic in the adapter
  - Migrated and reorganized test suite to match the new adapter structure

  ### Reviewed changes

  Copilot reviewed 19 out of 20 changed files in this pull request and generated 3 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | src/crosscontract/contracts/schema/adapters/pandera_adapter.py | New adapter class implementing centralized Pandera schema conversion | | src/crosscontract/contracts/schema/adapters/__init__.py | Added exports for new Pandera adapter | | src/crosscontract/contracts/schema/__init__.py | Updated import to use new adapter location | | src/crosscontract/contracts/schema/schema.py | Updated import path from converter to adapters | | src/crosscontract/contracts/schema/fields/base.py | Removed Pandera-specific methods from base classes | | src/crosscontract/contracts/schema/fields/string_field.py | Removed Pandera-specific implementation details | | src/crosscontract/contracts/schema/fields/numeric_field.py | Removed Pandera-specific implementation details | | src/crosscontract/contracts/schema/fields/list_field.py | Removed Pandera-specific implementation details | | src/crosscontract/contracts/schema/fields/datetime_field.py | Removed Pandera-specific implementation details and moved parse_datetime to utils | | src/crosscontract/contracts/schema/converter.py | Deleted - replaced by adapter pattern | | src/crosscontract/contracts/schema/adapters/sqlalchemy_adapter.py | Made metadata parameter optional with default None | | src/tests/contracts/schema/adapters/test_pandera_pandas_adapter.py | New comprehensive test suite for Pandera adapter | | src/tests/contracts/schema/adapters/test_sqlaqlchemy_adapter.py | Updated test to use new convert function directly | | src/tests/contracts/schema/test_converter.py | Deleted - tests moved to new adapter test file | | src/tests/contracts/schema/fields/test_*.py | Deleted - field-level Pandera tests no longer needed | </details>

  * pandera adapter

  * replaced old covnertor in schema

  * cleaning: keep field models lean

  * removed usage of convert_... functions

  * pandera integration checks

  * copilote comments

- **Sql adapter** ([`9adabc2`](https://github.com/sweet-cross/crosscontract/commit/9adabc2e4997be35c2406da38ff90d56f6b2aa88))

  ## Pull request overview

  This PR refactors the SQLAlchemy conversion logic by introducing a new adapter pattern for schema conversions. The changes move SQLAlchemy-specific functionality from individual field classes to a centralized `SQLAlchemyPostgresAdapter`, following the same pattern as the existing `PydanticAdapter`. This improves maintainability and separation of concerns.

  **Changes:**
  - Introduced `AbstractAdapter` base class and `SQLAlchemyPostgresAdapter` for SQLAlchemy table conversion
  - Removed `to_sqlalchemy_column()` method from field classes (BaseField, StringField, NumericField, ListField, DateTimeField)
  - Migrated SQLAlchemy conversion logic from `converter.py` to new `adapters/sqlalchemy_adapter.py`
  - Renamed `_convert_number_field` to `_convert_numeric_field` in PydanticAdapter for consistency
  - Updated all adapter classes to provide both instance `convert()` and classmethod `convert_schema()` methods

  ### Reviewed changes

  Copilot reviewed 20 out of 20 changed files in this pull request and generated 4 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | src/crosscontract/contracts/schema/adapters/abstract_adapter.py | New abstract base class defining the adapter pattern with convert() and convert_schema() methods | | src/crosscontract/contracts/schema/adapters/sqlalchemy_adapter.py | New SQLAlchemyPostgresAdapter implementation with centralized column creation logic | | src/crosscontract/contracts/schema/adapters/pydantic_adapter.py | Updated to extend AbstractAdapter and renamed _convert_number_field to _convert_numeric_field | | src/crosscontract/contracts/schema/fields/base.py | Removed abstract to_sqlalchemy_column() method | | src/crosscontract/contracts/schema/fields/*.py | Removed to_sqlalchemy_column() implementations from all field classes | | src/crosscontract/contracts/schema/converter.py | Removed convert_schema_to_sqlalchemy function | | src/crosscontract/contracts/schema/schema.py | Updated to use SQLAlchemyPostgresAdapter.convert_schema() and PydanticAdapter.convert_schema() | | src/crosscontract/contracts/schema/adapters/__init__.py | Added SQLAlchemyPostgresAdapter and convert_schema_to_sqlalchemy exports | | src/tests/contracts/schema/adapters/test_sqlqlchemy_adapter.py | New comprehensive test suite for SQLAlchemyPostgresAdapter | | src/tests/contracts/schema/fields/test_*.py | Removed to_sqlalchemy_column tests from field test files | | src/tests/contracts/schema/test_converter.py | Removed SQLAlchemy conversion tests | | src/tests/contracts/schema/adapters/test_pydantic_adapater.py | Updated test calls to use _convert_numeric_field | | src/tests/contracts/schema/adapters/test_integration_pydantic.py | Updated to use PydanticAdapter.convert_schema() classmethod | </details>

  * sqlqlchemy postgres adapter

  * remove old sqlconverter; cleaning

  * abstract adapter class

  * copilote comments

- **Pydantic adapter** ([`2ad53cc`](https://github.com/sweet-cross/crosscontract/commit/2ad53ccb26df786e8db583c779efd03c80f91a68))

  ## Pull request overview

  This PR refactors the Pydantic model generation from schemas by introducing a dedicated adapter pattern. The main goal is to separate concerns and provide better organization for schema conversion functionality while adding support for ListField types.

  **Changes:**
  - Introduced a new `PydanticAdapter` class that encapsulates Pydantic model generation logic using an adapter pattern
  - Moved Pydantic-specific field conversion logic from field classes (removal of `get_pydantic_field_kwargs()` methods) to the adapter
  - Added support for ListField types with integer, string, number, and boolean item types
  - Created comprehensive unit and integration tests for the new adapter

  ### Reviewed changes

  Copilot reviewed 21 out of 21 changed files in this pull request and generated 9 comments.

  <details> <summary>Show a summary per file</summary>

  | File | Description | | ---- | ----------- | | src/crosscontract/contracts/schema/adapters/pydantic_adapter.py | New adapter class with field conversion methods for all field types | | src/crosscontract/contracts/schema/adapters/utils.py | Utility function for datetime parsing (moved from datetime_field.py) | | src/crosscontract/contracts/schema/adapters/__init__.py | Module exports for the new adapters package | | src/crosscontract/contracts/schema/schema.py | Updated imports and added ListField to FieldUnion | | src/crosscontract/contracts/schema/fields/*.py | Removed `get_pydantic_field_kwargs()` methods from field classes | | src/crosscontract/contracts/schema/converter.py | Removed `convert_schema_to_pydantic()` function (moved to adapter) | | src/crosscontract/contracts/schema/__init__.py | Updated import path for convert_schema_to_pydantic | | src/tests/contracts/schema/adapaters/*.py | New comprehensive test suite for the adapter | | src/tests/contracts/schema/fields/*.py | Removed Pydantic-specific tests from field test files | | src/tests/contracts/schema/test_converter.py | Removed Pydantic conversion tests (migrated to new test files) | | pyproject.toml | Added commit_message configuration (unrelated to main PR purpose) | </details>

  chore: add skip ci to semantic release commit message

  * pydantic converter

  * connect pydantic adpater

  * add list field conversion

  * cleaning: remove pydantic covnersion from fields

  * integration tests

  * mypy, copilot comments



## v0.1.2 (2026-02-16)



### Bug fixes


- **Introduce base url** ([`9b9c951`](https://github.com/sweet-cross/crosscontract/commit/9b9c951c28c11375fcd2dff00a3f1420ebce4c69))

  * introduce base_url equal to prod server, remove py3.10 typing

  * remove main_dev

  docs

  * linting

  * Update docs/contracts/schema.md

  Co-authored-by: Copilot <175728472+Copilot@users.noreply.github.com>

  * Update notebooks/client_tutorial.ipynb

  * Update src/crosscontract/crossclient/crossclient.py

  ---------



## v0.1.1 (2026-02-12)



### Bug fixes


- **Constrains use objects instead of instances for default_factory** ([`c28204b`](https://github.com/sweet-cross/crosscontract/commit/c28204b40db50499551aae88471a0eba17178f1c))

  * updated dev docs

  * user generics for py3.11 compliance

  * no class attributes in default_factories

  * action optimization


### Chores


- **check pr on edit** ([`342f53d`](https://github.com/sweet-cross/crosscontract/commit/342f53d5650f989e91159bf8efd2f25ed49dfb2e))



## v0.1.0 (2026-02-12)

### Chores


- **fix semantic release config for zero version** ([`2b1acaa`](https://github.com/sweet-cross/crosscontract/commit/2b1acaa6e84d3c9f25dfb30c75db73ce0f143d26))

- **remove build command from semantic release config** ([`f3473cc`](https://github.com/sweet-cross/crosscontract/commit/f3473cc51ad46e0fcbcea159240f7d1987c38203))

- **move semantic_release config under correct section** ([`b35d5b2`](https://github.com/sweet-cross/crosscontract/commit/b35d5b2da8312b51ad53d84144d2eea42b4554f9))

- **reset version to 0.1.0** ([`8513f44`](https://github.com/sweet-cross/crosscontract/commit/8513f4454e58f75cdf6896c25aa288e3e5b51515))




### Bug fixes


- **contract route** ([`68c5c14`](https://github.com/sweet-cross/crosscontract/commit/68c5c1482150daa9e867002ab9e209bb17767c58))
