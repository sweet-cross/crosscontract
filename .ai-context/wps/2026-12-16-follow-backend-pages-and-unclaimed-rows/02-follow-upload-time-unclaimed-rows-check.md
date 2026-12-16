# WP 02: Follow the upload-time unclaimed-rows check

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build
A bundle the platform refuses at upload because of unclaimed rows raises the client's `ValidationError` (before: `UnprocessableEntityError`), with the routing-value entries available through `to_list()`/`to_pandas()`. `Submission.processing_outcome.errors` describes only errors the platform still produces: `ProcessingError` loses its unclaimed-rows fields.

## Acceptance criteria
- [ ] `NAME_ERROR_MAPPING` in `crossclient/exception_factory.py` maps `"BundleUnclaimedRowsError"` to `ValidationError`.
- [ ] The mapping test in `test_exception_factory.py` is parametrized over `RequestValidationError` and `BundleUnclaimedRowsError`; for the new name a `422` raises `ValidationError` and `to_list()` returns entries such as `{"variable": "c", "region": "DE", "count": 120}` unchanged.
- [ ] `ProcessingError` in `crossclient/services/submission/schemas.py` has no `unclaimed_rows` or `unclaimed_total` field; `Any` leaves the imports if nothing else uses it.
- [ ] The outcome-parsing test in `test_schemas.py` no longer holds the `UnclaimedRowsError` entry or the `unclaimed_total` assertion, and still parses a target error.

## Notes
- Applies the overview decisions on mapping to plain `ValidationError` and on removing the fields without a breaking marker.
- The `422` body shape is in the comment on [#176](https://github.com/sweet-cross/crosscontract/issues/176): `detail.exception_name`, `detail.message`, `detail.validation_errors` with the filter columns plus `count` as keys.
