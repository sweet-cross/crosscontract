# Development commands. Every target runs through uv.

.PHONY: test min mypy test-types coverage pre-commit

# Run all tests; the summary lists every failed test.
# `make test min` runs them against the minimum versions instead: the oldest
# allowed Python and every direct dependency at its lower bound, through the
# same script as CI.
test:
ifneq ($(filter min,$(MAKECMDGOALS)),)
	scripts/test_lowest_versions.sh -rfE
else
	uv run pytest -rfE
endif

# Modifier for `test`; does nothing on its own.
min:
	@:

# Type-check the package.
mypy:
	uv run mypy src/crosscontract/

# Run the tests, then type-check.
test-types: test mypy

# Run the tests under coverage and print the report with missing lines, also
# when tests fail; the exit code is the one of the test run.
coverage:
	uv run coverage run -m pytest -rfE; status=$$?; \
	uv run coverage report -m; \
	exit $$status

# Run the pre-commit hooks on all files, not only the staged ones.
pre-commit:
	uv run pre-commit run --all-files
