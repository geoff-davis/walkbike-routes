.PHONY: help hooks format format-all lint typecheck test check audit demo \
	validation-lint validation-typecheck validation-test validation-check
.DEFAULT_GOAL := help

PY_PATHS := src tests scripts
PIP_AUDIT := pip-audit@2.10.0

help:  ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "%-20s %s\n", $$1, $$2}'

hooks:  ## Install git hooks (once per clone)
	uv run --locked prek install

# Scoped on purpose: formatting touches only the files you name, so unrelated
# work in the tree is not rewritten.
format:  ## Fix and format the given files: make format FILES="src/a.py tests/test_a.py"
	@test -n "$(FILES)" || { echo 'usage: make format FILES="path ..."  (whole tree: make format-all)'; exit 2; }
	uv run --locked ruff check --fix $(FILES)
	uv run --locked ruff format $(FILES)

format-all:  ## Maintenance: fix and format the whole tree (commit it separately)
	uv run --locked ruff check --fix $(PY_PATHS) validation
	uv run --locked ruff format $(PY_PATHS) validation

lint:  ## Lint and check formatting without modifying files
	uv run --locked ruff check $(PY_PATHS)
	uv run --locked ruff format --check $(PY_PATHS)

typecheck:  ## Run mypy on the scope configured in pyproject.toml
	uv run --locked mypy

# Tests run in parallel. A fixed worker count, not "auto", so several checks on one
# shared machine do not each take every core; CI, on a runner of its own, uses auto.
# Worksteal lets an idle worker take tests queued for a busy one, so the slow
# tests do not leave one worker running long after the rest (issue #159).
TEST_WORKERS ?= 8
PYTEST_ARGS ?=

test:  ## Run the tests with coverage, in parallel (TEST_WORKERS=8)
	uv run --locked pytest -q --cov -n $(TEST_WORKERS) --dist worksteal $(PYTEST_ARGS)

# Recursive calls in one shell line keep this order under `make -j`: a failed
# cheap check stops before the tests start. A pass records the tree of the files
# on disk, so the pre-push hook can skip the tests on it (scripts/checked_tree.sh).
# The record is optional: a failed snapshot leaves the checks to run as before.
# No record under -n, -t or -q, which run no tests (make still runs lines that
# call $(MAKE) under them), or -i, which hides failures.
NO_RECORD = $(strip $(foreach f,n t q i,$(findstring $(f),$(firstword -$(MAKEFLAGS)))))

check:  ## Definition of done: lint, types, tests
	tree=$$(scripts/checked_tree.sh snapshot 2>/dev/null) || tree=; \
	$(MAKE) lint && \
	$(MAKE) typecheck && \
	$(MAKE) test && \
	$(if $(NO_RECORD),true,{ [ -z "$$tree" ] || PYTEST_ARGS='$(if $(strip $(PYTEST_ARGS)),set)' scripts/checked_tree.sh record "$$tree"; })

audit:  ## Check every locked dependency for known vulnerabilities
	@req=$$(mktemp) && trap 'rm -f "$$req"' EXIT && \
	uv export --frozen --all-groups --no-emit-project --quiet -o "$$req" && \
	uvx $(PIP_AUDIT) --strict --disable-pip --no-deps -r "$$req"

demo:  ## Run the made-up demo town end to end (no downloads)
	uv run --locked walkbike-routes run --config config/demo.yaml --out output/demo

# validation/ is a separate experiment, not part of `check`; CI runs it too.
validation-lint:  ## Lint and check formatting of the validation folder
	uv run --locked ruff check validation
	uv run --locked ruff format --check validation

validation-typecheck:  ## Type-check the validation folder against the package
	MYPYPATH=src:validation uv run --locked mypy validation/wbvalidate validation/tests validation/run.py

validation-test:  ## Test the validation folder
	uv run --locked pytest -q validation/tests

validation-check:  ## Lint, type-check and test the validation folder
	$(MAKE) validation-lint
	$(MAKE) validation-typecheck
	$(MAKE) validation-test
