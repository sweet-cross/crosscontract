# Follow the platform's Page envelope and upload-time unclaimed-rows check

**Source:** [#176](https://github.com/sweet-cross/crosscontract/issues/176) (open: list endpoints now return a `Page`), including its comment on [cross_back#699](https://github.com/sweet-cross/cross_back/pull/699)

## Goal
The CROSS platform released two API changes to prod (cross_back#709): every list endpoint returns a `Page` envelope ([cross_back#697](https://github.com/sweet-cross/cross_back/pull/697)), and a bundle with unclaimed rows is refused at upload with a `422` named `BundleUnclaimedRowsError` instead of failing in processing ([cross_back#699](https://github.com/sweet-cross/cross_back/pull/699)). Three client methods break or silently return wrong data on the new shape, and the new `422` surfaces as the wrong exception. This work brings `crossclient/` in line so data providers and consumers using `CrossClient`, `CrossReader` and `CrossSubmitter` work against the current platform.

## Decisions
- **One public list reader, `CrossClient.get_items`**: every list endpoint now returns a `Page`, so "send no `limit`, read `items`" is a transport rule with one home. The method makes the request itself so it owns the no-`limit` rule, and is the one place to add paging should the platform ever cap a request without `limit`. Public, like `get`/`post`. Not named `get_list`, which `ContractService.get_list` already is.
- **All list readers move to it**, including the two that already read `["items"]`, so the pattern exists in one form only.
- **`has_next` is ignored**: without `limit` the platform returns every entry in one `Page`.
- **`BundleUnclaimedRowsError` maps to the client's plain `ValidationError`**, not a new subclass: callers catching `ValidationError` on upload keep working, and `to_list()`/`to_pandas()` carry the routing-value entries whatever their keys. A subclass waits until a caller needs to tell the case apart.
- **`ProcessingError.unclaimed_rows` and `unclaimed_total` are removed**: the platform no longer sends them. Breaking in effect, but deliberately not marked as breaking in the PR title (maintainer's choice); the PR description names the removal.
- **The test `Page` builder `page()` moves to `src/tests/crossclient/conftest.py`**: the contract and submission service tests both need it, and importing plain helpers from a conftest is an existing pattern.

## Scope
- **In:** the list readers of `crossclient/services/contract/` and `crossclient/services/submission/`; `NAME_ERROR_MAPPING`; `ProcessingError`; their tests; the AGENTS.md rule on list requests.
- **Out:** `SubmissionHandler.validate_bundle()` and the unclaimed-rows `validation_errors` format ([#174](https://github.com/sweet-cross/crosscontract/issues/174), separate PR); paging with `skip`/`limit`; endpoints the client does not call (`/model/`, `/project/{p}/users`, `/project/{p}/data_access/`, `/file/`, `/user/me`); a new branch (the work runs on the existing feature branch).

## Edge cases & failure modes
- The fixed client no longer works against a platform before cross_back#697 (no `items` key). Accepted: prod already runs the new release.
- `ContractService.overview` did not raise on a `Page`; it built a frame with the envelope keys as columns. Tests must assert the entries' fields as columns, not just that a frame comes back.

## Related ADRs
- [0011](../../adrs/0011-submission-execution-lives-in-handlers-transport-in-crossclient.md): the changes stay in `crossclient/` as transport; no decision changes.

## Work packages

| WP | Title | Blocked by |
|----|-------|------------|
| 01 | List endpoints read the `Page` envelope through `CrossClient.get_items` | — |
| 02 | Follow the upload-time unclaimed-rows check | — |
