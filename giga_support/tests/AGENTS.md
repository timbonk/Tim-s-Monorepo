# Agent Service Testing Guide

Comprehensive testing guide for the `giga_support` codebase. Follow these patterns to maintain consistency and quality.

---

## Getting Started

### Prerequisites

1. **Python virtual environment with dependencies**: `python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt`
2. **Docker Desktop** (for Elasticsearch): https://docs.docker.com/desktop/setup/install/mac-install/

### Quick Start

```bash
# Setup Elasticsearch (from tests/ directory)
cd tests && source ./setup_tests.sh

# IMPORTANT: Must source (not execute) to set ELASTICSEARCH_TEST_HOST env var
# The env var tells elastic_client to use localhost:9200 instead of production

# Run tests (from project root)
cd .. && pytest tests/agents/ -v
pytest tests/analytics/ -v
pytest tests/utils/ -v

# Run with coverage
pytest tests/agents/ --cov=agents --cov-report=term-missing

# Cleanup (optional)
cd tests && docker-compose -f docker-compose.test.yml down
```

**Why source instead of execute?**
- `./setup_tests.sh` runs in a subshell → env var is lost
- `source ./setup_tests.sh` runs in current shell → env var persists

**Alternative:** Set env var manually before running pytest:
```bash
export ELASTICSEARCH_TEST_HOST=http://localhost:9200
pytest tests/
```

## Test Infrastructure

### Directory Structure

```
tests/
├── setup_tests.sh              # Setup script (starts Elasticsearch)
├── docker-compose.test.yml     # Elasticsearch test container config
├── conftest.py                 # Shared fixtures (TODO: extract from agents/)
├── AGENTS.md                   # This guide
├── agents/                     # Agent service tests
│   ├── conftest.py             # Agent-specific fixtures
│   ├── README.md               # Agent tests status
│   ├── es_mappings.py          # ES mappings
│   └── test_*.py
├── analytics/
│   └── test_*.py
└── utils/
    └── test_*.py
```

### Setup Script (`setup_tests.sh`)

### Available Fixtures

**Core Fixtures** (in `tests/agents/conftest.py`)
**Elasticsearch Fixtures**:


## Writing Tests

### File Naming

**Pattern**: `test_<service>_<method>.py`

**Examples**: `test_agent_service_duplicate.py`, `test_tests_service_create_test_case.py`, `test_tests_service_run_tests.py`

### Test Function Structure

- Use `@pytest.mark.django_db` for tests that touch the database
- Use flat functions, NOT classes
- Define test data as local variables and reuse them
- Use exact equality assertions (`==`), avoid "in" assertions
- Structure: Setup → Execute → Verify

### Mocking External Services

1. Use `@patch` decorator
2. Configure mock return value
3. Execute service method
4. Verify mock was called and result is correct
5. Optionally assert mock was called with specific args using `mock.assert_called_once_with(...)`

## Summary

**Golden Rules**:
1. Be simple
2. Be flexible
3. Reuse variables
4. Use exact assertions
5. Mock external services
6. Test critical paths, not every edge case

**File Structure**: One file per service method, flat functions (not classes), 3-6 focused tests per file

**Conftest Hierarchy**: Shared fixtures in `tests/conftest.py` (when needed), domain-specific fixtures in `tests/<domain>/conftest.py`, tests can use fixtures from both parent and local conftest

**Follow existing patterns** in `test_tests_service_*.py` and `test_agent_service_*.py` files for consistency.
