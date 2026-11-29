# Development commands. Every target runs through uv.

# Environment for test-min-version: the oldest Python and direct runtime
# dependencies that pyproject.toml allows.
MIN_PYTHON := 3.11
MIN_VENV := .venv-min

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
# every direct runtime dependency at its lower bound. The test tools are
# installed at their latest versions afterwards; packages already installed
# are kept. Uses its own environment, so neither .venv nor uv.lock changes.
test-min-version:
	uv venv --quiet --clear --python $(MIN_PYTHON) $(MIN_VENV)
	uv pip install --quiet --python $(MIN_VENV) --resolution lowest-direct -e .
	uv pip install --quiet --python $(MIN_VENV) --group test
	uv pip list --python $(MIN_VENV) | grep -E -i "^(pandas|pandera|pyarrow|pydantic|httpx|python-calamine|pyyaml) "
	$(MIN_VENV)/bin/python -m pytest -rfE
