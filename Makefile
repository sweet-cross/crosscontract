# Development commands. Every target runs through uv.

.PHONY: test mypy test-types coverage test-min-version

# Run all tests; the summary lists every failed test.
test:
	uv run pytest -rfE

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

# Run the tests against the minimum versions: the oldest allowed Python and
# every direct dependency at its lower bound. Runs the same script as CI.
test-min-version:
	scripts/test_lowest_versions.sh -rfE
