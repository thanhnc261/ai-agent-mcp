# Testing Guide - AI Agent MCP

**Version:** 1.0
**Last Updated:** 2025-11-09

This guide covers everything you need to know about testing the AI Agent MCP implementation locally.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Testing Environment Setup](#testing-environment-setup)
3. [Running Tests](#running-tests)
4. [Test Organization](#test-organization)
5. [Writing New Tests](#writing-new-tests)
6. [Common Testing Patterns](#common-testing-patterns)
7. [Debugging Tests](#debugging-tests)
8. [Coverage Reports](#coverage-reports)
9. [CI/CD Testing](#cicd-testing)
10. [Troubleshooting](#troubleshooting)
11. [Manual Testing with Local MCP Services](#manual-testing-with-local-mcp-services)

---

## Quick Start

### Minimal Setup

```bash
# Clone and navigate to project
cd /path/to/ai-agent-mcp

# Install dependencies (includes test dependencies)
uv sync

# Run all tests
make test

# Or run with pytest directly
.venv/bin/pytest
```

### Quick Test Commands

```bash
# Fast test run (quiet mode)
make test-fast

# Test with coverage report
make test-cov

# Run specific test file
.venv/bin/pytest tests/unit/test_security.py -v

# Run specific test
.venv/bin/pytest tests/unit/test_security.py::TestTokenValidation::test_valid_token_passes -v
```

---

## Testing Environment Setup

### Prerequisites

- **Python:** 3.11+ (3.13 recommended)
- **UV:** Package manager (installed automatically if using `make`)
- **Git:** For pre-commit hooks

### Initial Setup

```bash
# 1. Install UV (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. Clone repository
git clone <repository-url>
cd ai-agent-mcp

# 3. Install all dependencies (including dev dependencies)
uv sync

# 4. Install pre-commit hooks (recommended)
uv run pre-commit install

# 5. Verify installation
uv run pytest --version
# Should show: pytest 8.3.0 or higher
```

### Environment Variables for Testing

Create a `.env.test` file for test-specific configuration:

```bash
# .env.test
ANTHROPIC_API_KEY=test_key_1234567890123456
LOG_LEVEL=DEBUG
LOG_FORMAT=console
```

Most tests use mocked services and don't require real API keys, but some integration tests may need them.

---

## Running Tests

### Make Commands (Recommended)

```bash
# Run all tests with verbose output
make test

# Run tests in quiet mode (faster feedback)
make test-fast

# Run tests with coverage report
make test-cov

# Run only contract tests
make contracts

# Run only resilience tests
make test-resilience

# Run all quality checks (format, lint, typecheck, test)
make check
```

### Direct pytest Commands

```bash
# Run all tests
.venv/bin/pytest

# Run with verbose output
.venv/bin/pytest -v

# Run with very verbose output (shows test parameters)
.venv/bin/pytest -vv

# Run in quiet mode
.venv/bin/pytest -q

# Stop on first failure
.venv/bin/pytest -x

# Run last failed tests only
.venv/bin/pytest --lf

# Run failed tests first, then others
.venv/bin/pytest --ff
```

### Test Selection

```bash
# Run only unit tests
.venv/bin/pytest tests/unit

# Run only integration tests
.venv/bin/pytest tests/integration

# Run specific test file
.venv/bin/pytest tests/unit/test_security.py

# Run specific test class
.venv/bin/pytest tests/unit/test_security.py::TestTokenValidation

# Run specific test method
.venv/bin/pytest tests/unit/test_security.py::TestTokenValidation::test_valid_token_passes

# Run tests matching a pattern
.venv/bin/pytest -k "security"
.venv/bin/pytest -k "token or validation"
.venv/bin/pytest -k "not slow"
```

### Test Markers

```bash
# Run only unit tests (if marked)
.venv/bin/pytest -m unit

# Run only integration tests (if marked)
.venv/bin/pytest -m integration

# Skip slow tests
.venv/bin/pytest -m "not slow"

# List all available markers
.venv/bin/pytest --markers
```

---

## Test Organization

### Directory Structure

```
tests/
├── __init__.py
├── conftest.py                    # Shared fixtures
│
├── unit/                          # Unit tests (fast, isolated)
│   ├── test_cache.py             # Cache functionality
│   ├── test_registry.py          # Tool registry
│   ├── test_resilience.py        # Circuit breaker
│   ├── test_schemas.py           # Pydantic models
│   ├── test_security.py          # Security functions
│   └── test_settings.py          # Configuration
│
├── integration/                   # Integration tests (slower, external deps)
│   └── test_caller.py            # HTTP client with mocked endpoints
│
└── fixtures/                      # Test data
    ├── manifests/                # Sample MCP manifests
    └── responses.json            # Mock HTTP responses
```

### Test Categories

**Unit Tests** (`tests/unit/`):
- Test individual functions/classes in isolation
- No external dependencies (HTTP, DB, filesystem)
- Use mocks and fixtures
- Very fast (<100ms per test)

**Integration Tests** (`tests/integration/`):
- Test interactions between components
- May use mocked external services (via `respx`)
- Test real HTTP flows with mock servers
- Slower but still fast (<1s per test)

**Contract Tests** (subset of integration):
- Validate MCP manifest schemas
- Ensure backward compatibility
- Test manifest parsing and validation

**Resilience Tests** (subset of integration):
- Test retry behavior
- Circuit breaker states
- Rate limiting
- Timeout handling

---

## Writing New Tests

### Test File Conventions

```python
"""Test module for security utilities.

This module tests token validation, PII redaction, and error sanitization.
"""
from __future__ import annotations

import pytest
from agent.tool_adapter.security import validate_token, redact_pii

# IMPORTANT: Put ALL imports at the top of the file
# NEVER import inside test functions


class TestTokenValidation:
    """Test token validation functionality.

    Tests cover:
    - Valid tokens
    - Invalid tokens (too short, weak patterns)
    - Custom minimum length
    """

    def test_valid_token_passes(self) -> None:
        """Test that valid tokens are accepted.

        Valid tokens must be:
        - At least 10 characters long
        - Not match weak patterns (test, demo, etc.)
        """
        # Arrange
        token = "sk-prod-1234567890"

        # Act & Assert - should not raise
        validate_token(token)

    def test_empty_token_raises(self) -> None:
        """Test that empty tokens are rejected."""
        # Arrange
        token = ""

        # Act & Assert
        with pytest.raises(ValueError, match="must be at least"):
            validate_token(token)

    @pytest.mark.parametrize("weak_token", [
        "test_token",
        "demo_key",
        "sample123",
        "example_token",
    ])
    def test_weak_patterns_rejected(self, weak_token: str) -> None:
        """Test that weak token patterns are rejected."""
        with pytest.raises(ValueError, match="weak/placeholder"):
            validate_token(weak_token)
```

### Key Testing Standards

**DO:**
- ✅ Put ALL imports at the top of the file
- ✅ Use type annotations on test methods
- ✅ Write descriptive test names (`test_what_when_expected`)
- ✅ Add docstrings explaining what the test validates
- ✅ Use Arrange-Act-Assert pattern
- ✅ Test one thing per test method
- ✅ Use `pytest.mark.parametrize` for similar test cases
- ✅ Use fixtures for shared setup

**DON'T:**
- ❌ Add `@pytest.mark.asyncio` decorator (configured globally)
- ❌ Import inside test functions
- ❌ Test multiple unrelated things in one test
- ❌ Use hardcoded values without explanation
- ❌ Forget to clean up resources (use fixtures with cleanup)

### Async Test Example

```python
# NO @pytest.mark.asyncio decorator needed!
# asyncio_mode = "auto" is configured in pyproject.toml

async def test_async_function(self) -> None:
    """Test async functionality."""
    # Arrange
    tool_caller = ToolCaller(...)

    # Act
    result = await tool_caller.call_tool(...)

    # Assert
    assert result.partial is False

    # Cleanup (or use fixture)
    await tool_caller.close()
```

### Fixture Example

```python
# In tests/conftest.py

import pytest
import pytest_asyncio

@pytest.fixture
def mock_settings() -> AgentSettings:
    """Provide mock settings for testing."""
    return AgentSettings(
        anthropic_api_key="sk-test-key-1234567890123456",
        services=[
            ServiceConfig(
                name="odoo",
                base_url="https://mock-odoo.test",
                token="sk-odoo-token-1234567890",
                enabled=True,
            )
        ],
    )

@pytest_asyncio.fixture
async def tool_caller() -> ToolCaller:
    """Provide ToolCaller instance with cleanup."""
    caller = ToolCaller(
        service_name="test",
        base_url="https://test.example.com",
        token="sk-valid-token-1234567890",
    )
    yield caller
    await caller.close()  # Automatic cleanup


# In test file
def test_with_settings(mock_settings: AgentSettings) -> None:
    """Test using mock settings fixture."""
    assert mock_settings.anthropic_api_key.startswith("sk-")
```

### Mock HTTP Example

```python
import respx
from httpx import Response

async def test_http_call(tool_caller: ToolCaller) -> None:
    """Test HTTP call with mocked response."""
    with respx.mock:
        # Mock the endpoint
        route = respx.get("https://test.example.com/test").mock(
            return_value=Response(200, json={"result": "success"})
        )

        # Make the call
        result = await tool_caller.call_tool(tool_spec, {})

        # Verify
        assert route.called
        assert result.data["result"] == "success"
```

---

## Common Testing Patterns

### Pattern 1: Testing Exceptions

```python
def test_invalid_input_raises_error(self) -> None:
    """Test that invalid input raises appropriate error."""
    with pytest.raises(ValueError) as exc_info:
        validate_token("short")

    # Check error message
    assert "must be at least" in str(exc_info.value)
```

### Pattern 2: Parameterized Tests

```python
@pytest.mark.parametrize("version,expected_valid", [
    ("1.0.0", True),
    ("2.3.4", True),
    ("1.0", False),      # Missing patch
    ("v1.0.0", False),   # Has 'v' prefix
    ("1.0.0-beta", False),  # Has pre-release
])
def test_version_format(self, version: str, expected_valid: bool) -> None:
    """Test version format validation."""
    if expected_valid:
        # Should not raise
        manifest = MCPManifest(
            service="test",
            version=version,
            tools=[]
        )
    else:
        with pytest.raises(ValidationError):
            MCPManifest(
                service="test",
                version=version,
                tools=[]
            )
```

### Pattern 3: Testing Async with Mocks

```python
from unittest.mock import AsyncMock, Mock

async def test_circuit_breaker_opens(self) -> None:
    """Test circuit breaker opens after failures."""
    tool_caller = ToolCaller(...)

    with respx.mock:
        # Mock repeated failures
        respx.get("https://test.example.com/test").mock(
            return_value=Response(500)
        )

        # Make requests until circuit opens
        for i in range(6):
            result = await tool_caller.call_tool(tool_spec, {})

            if i < 5:
                assert result.code == ErrorCode.UPSTREAM_5XX
            else:
                assert result.code == ErrorCode.CIRCUIT_OPEN
```

### Pattern 4: Testing with Fixtures

```python
class TestWithFixtures:
    """Tests using fixtures for setup/teardown."""

    @pytest.fixture
    def sample_data(self) -> dict:
        """Provide sample test data."""
        return {
            "username": "alice",
            "email": "alice@example.com"
        }

    def test_using_fixture(self, sample_data: dict) -> None:
        """Test using the fixture."""
        assert sample_data["username"] == "alice"
```

---

## Debugging Tests

### Running Tests in Debug Mode

```bash
# Show print statements
.venv/bin/pytest -s

# Show local variables on failure
.venv/bin/pytest -l

# Drop into debugger on failure
.venv/bin/pytest --pdb

# Drop into debugger on first failure
.venv/bin/pytest -x --pdb

# Show full diff on assertion failures
.venv/bin/pytest -vv
```

### Using Python Debugger

```python
def test_with_debugger(self) -> None:
    """Test with breakpoint."""
    data = {"key": "value"}

    # Set breakpoint
    breakpoint()  # or import pdb; pdb.set_trace()

    # Test continues after debugger
    assert data["key"] == "value"
```

### Verbose Output

```bash
# Show test names and results
.venv/bin/pytest -v

# Show test names, results, and parameters
.venv/bin/pytest -vv

# Show stdout/stderr
.venv/bin/pytest -s

# Combine for maximum verbosity
.venv/bin/pytest -vvs
```

### Test Timing

```bash
# Show slowest 10 tests
.venv/bin/pytest --durations=10

# Show all test durations
.venv/bin/pytest --durations=0
```

---

## Coverage Reports

### Generating Coverage

```bash
# Run tests with coverage
.venv/bin/pytest --cov=src

# Generate HTML report
.venv/bin/pytest --cov=src --cov-report=html

# Generate terminal report with missing lines
.venv/bin/pytest --cov=src --cov-report=term-missing

# Generate XML report (for CI/CD)
.venv/bin/pytest --cov=src --cov-report=xml

# Use make command
make test-cov
```

### Viewing HTML Coverage Report

```bash
# Generate and open HTML report
make test-cov
open htmlcov/index.html

# Or manually
.venv/bin/pytest --cov=src --cov-report=html
python -m http.server --directory htmlcov 8000
# Visit http://localhost:8000
```

### Understanding Coverage Output

```bash
Name                                    Stmts   Miss  Cover   Missing
---------------------------------------------------------------------
src/agent/tool_adapter/security.py        54      2    96%   191-192
src/agent/tool_adapter/schemas.py         96      1    99%   53
src/agent/tool_adapter/resilience.py      77      1    99%   138
---------------------------------------------------------------------
TOTAL                                    758    189    75%
```

- **Stmts**: Total executable statements
- **Miss**: Statements not covered by tests
- **Cover**: Coverage percentage
- **Missing**: Line numbers not covered

### Coverage Configuration

Coverage settings in `pyproject.toml`:

```toml
[tool.coverage.run]
source = ["src"]
omit = ["*/tests/*", "*/__pycache__/*"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "def __repr__",
    "raise AssertionError",
    "raise NotImplementedError",
    "if __name__ == .__main__.:",
    "if TYPE_CHECKING:",
]
```

---

## CI/CD Testing

### GitHub Actions Workflow

Tests run automatically on:
- Every push to `main` or `develop`
- Every pull request to `main`

**Workflow:** `.github/workflows/ci.yml`

### Matrix Testing

Tests run on multiple Python versions:
- Python 3.11
- Python 3.12
- Python 3.13

### Local CI Simulation

```bash
# Run the exact same checks as CI
make check

# This runs:
# 1. ruff format (auto-fix)
# 2. ruff check --fix
# 3. ruff check (lint)
# 4. mypy (typecheck)
# 5. pytest (test)
```

### Pre-commit Hooks

Pre-commit hooks run automatically before each commit:

```bash
# Install hooks
uv run pre-commit install

# Run hooks manually on all files
uv run pre-commit run --all-files

# Run specific hook
uv run pre-commit run ruff --all-files

# Skip hooks (not recommended)
git commit --no-verify
```

---

## Troubleshooting

### Common Issues

#### Issue: "ModuleNotFoundError: No module named 'agent'"

**Solution:** Ensure you're using the virtual environment:

```bash
# Activate virtual environment (if needed)
source .venv/bin/activate

# Or use uv run
uv run pytest
```

#### Issue: "ImportError: cannot import name 'X' from 'Y'"

**Solution:** Sync dependencies:

```bash
uv sync
```

#### Issue: Tests pass locally but fail in CI

**Solution:** Check for:
- Hardcoded file paths (use `Path(__file__).parent`)
- Timezone assumptions (use UTC)
- Dependency versions (check `uv.lock`)

```bash
# Run tests in CI mode
uv run pytest --strict-markers
```

#### Issue: "FAILED - assert False" with no details

**Solution:** Run with verbose mode:

```bash
.venv/bin/pytest -vvs
```

#### Issue: Test hangs or times out

**Solution:** Add timeout and run with verbose:

```bash
# Set pytest timeout (requires pytest-timeout)
.venv/bin/pytest --timeout=10

# Debug async issues
.venv/bin/pytest -vvs --log-cli-level=DEBUG
```

#### Issue: Coverage report shows incorrect numbers

**Solution:** Clean coverage data and regenerate:

```bash
rm -rf .coverage htmlcov/
.venv/bin/pytest --cov=src --cov-report=html
```

### Debug Checklist

When tests fail:

1. **Read the error message carefully**
   - Full traceback: `.venv/bin/pytest -vvs`
   - Local variables: `.venv/bin/pytest -l`

2. **Run the specific failing test**
   ```bash
   .venv/bin/pytest tests/unit/test_security.py::TestTokenValidation::test_valid_token_passes -vvs
   ```

3. **Check test isolation**
   - Run alone: Does it pass?
   - Run with others: Does it fail?
   - May indicate shared state issues

4. **Use debugger**
   ```bash
   .venv/bin/pytest --pdb
   ```

5. **Check fixtures and mocks**
   - Are fixtures cleaning up properly?
   - Are mocks configured correctly?

6. **Verify dependencies**
   ```bash
   uv sync
   .venv/bin/pytest --version
   ```

---

## Test Performance

### Current Test Metrics

```bash
# Run with timing
.venv/bin/pytest --durations=10

# Example output:
# ========== slowest 10 durations ==========
# 0.45s call     tests/integration/test_caller.py::test_retry_on_5xx
# 0.23s call     tests/unit/test_registry.py::test_initialize_loads_enabled_services
# 0.12s call     tests/unit/test_schemas.py::test_valid_manifest_parses
```

### Target Performance

- **Unit tests**: <100ms each
- **Integration tests**: <1s each
- **Total test suite**: <10s

### Improving Test Performance

1. **Use pytest-xdist for parallel execution:**
   ```bash
   uv add --dev pytest-xdist
   .venv/bin/pytest -n auto
   ```

2. **Reduce fixture overhead:**
   - Use `scope="module"` or `scope="session"` for expensive fixtures
   - Lazy load fixtures

3. **Mock external services:**
   - Use `respx` for HTTP mocking
   - Use `unittest.mock` for internal dependencies

---

## Test Best Practices

### Do's

✅ **Write tests first** (TDD when possible)
✅ **Test edge cases** (empty lists, None values, boundaries)
✅ **Use descriptive names** (`test_token_validation_rejects_weak_patterns`)
✅ **Keep tests simple** (one assertion per test when possible)
✅ **Use fixtures for setup** (avoid duplicated code)
✅ **Clean up resources** (use context managers or fixture cleanup)
✅ **Test error conditions** (not just happy paths)
✅ **Use parameterized tests** (for similar test cases)

### Don'ts

❌ **Don't test external APIs** (mock them instead)
❌ **Don't use sleep()** (use deterministic waits or mocks)
❌ **Don't share state** (tests should be independent)
❌ **Don't hardcode values** (use constants or fixtures)
❌ **Don't test implementation** (test behavior)
❌ **Don't skip cleanup** (leaks can affect other tests)
❌ **Don't test trivial code** (getters/setters without logic)

---

## Manual Testing with Local MCP Services

This section covers how to manually test the AI Agent with real or mock MCP services running locally.

### Setting Up a Mock MCP Service

#### Option 1: Using a Simple HTTP Server

Create a mock MCP service for testing:

```bash
# Create mock service directory
mkdir -p mock-mcp-service
cd mock-mcp-service

# Create manifest file
cat > manifest.json <<'EOF'
{
  "mcp": "fastmcp",
  "service": "test-service",
  "version": "1.0.0",
  "tools": [
    {
      "name": "get_test_data",
      "description": "Retrieve test data from the service",
      "input_schema": {
        "type": "object",
        "properties": {
          "query": {
            "type": "string",
            "description": "Query parameter"
          }
        },
        "required": ["query"]
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "result": {
            "type": "string"
          }
        }
      },
      "endpoint": {
        "method": "GET",
        "path": "/test-data"
      },
      "auth": {
        "type": "bearer"
      },
      "timeout_ms": 5000
    }
  ]
}
EOF

# Create simple Python server
cat > server.py <<'EOF'
#!/usr/bin/env python3
from http.server import HTTPServer, BaseHTTPRequestHandler
import json

class MCPHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/.well-known/mcp.tools.json':
            # Serve manifest
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            with open('manifest.json', 'r') as f:
                self.wfile.write(f.read().encode())

        elif self.path.startswith('/test-data'):
            # Serve test data
            auth = self.headers.get('Authorization')
            if not auth or not auth.startswith('Bearer '):
                self.send_error(401, 'Unauthorized')
                return

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {
                'result': 'Test data retrieved successfully',
                'timestamp': '2025-11-09T10:00:00Z'
            }
            self.wfile.write(json.dumps(response).encode())

        else:
            self.send_error(404, 'Not Found')

if __name__ == '__main__':
    server = HTTPServer(('localhost', 8080), MCPHandler)
    print('Mock MCP service running on http://localhost:8080')
    print('Manifest: http://localhost:8080/.well-known/mcp.tools.json')
    server.serve_forever()
EOF

chmod +x server.py

# Run the mock server
python3 server.py
```

#### Option 2: Using FastAPI (More Realistic)

```bash
# Install FastAPI
uv add --dev fastapi uvicorn

# Create FastAPI mock service
cat > mock_mcp_server.py <<'EOF'
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI()

class TestDataResponse(BaseModel):
    result: str
    timestamp: str

@app.get("/.well-known/mcp.tools.json")
async def get_manifest():
    """Serve MCP manifest."""
    return {
        "mcp": "fastmcp",
        "service": "test-service",
        "version": "1.0.0",
        "tools": [
            {
                "name": "get_test_data",
                "description": "Retrieve test data from the service",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"}
                    },
                    "required": ["query"]
                },
                "output_schema": {
                    "type": "object",
                    "properties": {
                        "result": {"type": "string"},
                        "timestamp": {"type": "string"}
                    }
                },
                "endpoint": {"method": "GET", "path": "/test-data"},
                "auth": {"type": "bearer"},
                "timeout_ms": 5000
            }
        ]
    }

@app.get("/test-data")
async def get_test_data(
    query: str,
    authorization: str = Header(None)
):
    """Mock tool endpoint."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")

    return TestDataResponse(
        result=f"Results for query: {query}",
        timestamp="2025-11-09T10:00:00Z"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="localhost", port=8080)
EOF

# Run the FastAPI server
python mock_mcp_server.py
```

### Configuring the Agent to Use Local MCP Service

#### Step 1: Update Configuration

Edit `src/agent/config/agent.config.yaml`:

```yaml
services:
  - name: test_service
    base_url: http://localhost:8080
    token: sk-test-token-1234567890
    manifest_path: "/.well-known/mcp.tools.json"
    enabled: true

runtime:
  timeout_ms_default: 8000
  retry:
    attempts: 3
  circuit_breaker:
    failure_threshold: 5
  cache:
    enabled: true
    read_ttl_seconds: 15
```

#### Step 2: Set Environment Variables

```bash
# Create .env file for local testing
cat > .env.local <<'EOF'
# Required
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Local MCP Service
TEST_SERVICE_BASE_URL=http://localhost:8080
TEST_SERVICE_TOKEN=sk-test-token-1234567890

# Logging
LOG_LEVEL=DEBUG
LOG_FORMAT=console
EOF

# Load environment
export $(cat .env.local | xargs)
```

### Testing the Agent with Local MCP

#### Option 1: Using the CLI

```bash
# Start the mock MCP service (in terminal 1)
python mock_mcp_server.py

# In another terminal (terminal 2), test the agent
cd /path/to/ai-agent-mcp

# Check if service is healthy
uv run python -m agent.cli check-health

# Expected output:
# Configured services: 1
#   - test_service: enabled (http://localhost:8080)

# List available tools
uv run python -m agent.cli list-tools

# Expected output:
# Available tools:
#   - test_service.get_test_data: Retrieve test data from the service

# Query the agent
uv run python -m agent.cli query "Get test data with query 'hello'"

# Expected: Agent uses the tool and returns results
```

#### Option 2: Using Python Script

Create a test script `test_local_mcp.py`:

```python
"""Test script for local MCP service."""
import asyncio
from pathlib import Path

from agent.config.settings import AgentSettings, ServiceConfig
from agent.tool_adapter.registry import ToolRegistry


async def test_local_mcp():
    """Test local MCP service integration."""
    # Configure settings
    settings = AgentSettings(
        anthropic_api_key="sk-test-key-1234567890123456",
        services=[
            ServiceConfig(
                name="test_service",
                base_url="http://localhost:8080",
                token="sk-test-token-1234567890",
                manifest_path="/.well-known/mcp.tools.json",
                enabled=True,
            )
        ],
    )

    # Initialize registry
    registry = ToolRegistry(settings)
    await registry.initialize()

    # Check loaded tools
    tool_names = registry.get_tool_names()
    print(f"Loaded tools: {tool_names}")

    # Get tool specs
    tool_specs = registry.get_tool_specs()
    for spec in tool_specs:
        print(f"\nTool: {spec.name}")
        print(f"  Description: {spec.description}")
        print(f"  Endpoint: {spec.endpoint.method.value} {spec.endpoint.path}")

    # Call a tool
    if "test_service.get_test_data" in tool_names:
        print("\n--- Calling test_service.get_test_data ---")
        result = await registry.call_tool(
            "test_service.get_test_data",
            {"query": "hello world"}
        )
        print(f"Result: {result}")

    # Cleanup
    await registry.close()


if __name__ == "__main__":
    asyncio.run(test_local_mcp())
```

Run the test script:

```bash
# Make sure mock server is running
python mock_mcp_server.py &

# Run test script
uv run python test_local_mcp.py

# Expected output:
# Loaded tools: ['test_service.get_test_data']
#
# Tool: test_service.get_test_data
#   Description: Retrieve test data from the service
#   Endpoint: GET /test-data
#
# --- Calling test_service.get_test_data ---
# Result: {'partial': False, 'data': {'result': 'Results for query: hello world', ...}}
```

### Testing Resilience Patterns

#### Test 1: Circuit Breaker

Simulate service failures to test circuit breaker:

```python
# Create failing_server.py
from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI()

call_count = 0

@app.get("/test-data")
async def failing_endpoint(query: str):
    """Endpoint that fails multiple times."""
    global call_count
    call_count += 1

    # Fail first 5 calls, succeed after
    if call_count <= 5:
        return JSONResponse(
            status_code=500,
            content={"error": "Internal Server Error"}
        )

    return {"result": f"Success after {call_count} attempts"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="localhost", port=8080)
```

Test circuit breaker opening:

```bash
# Run failing server
python failing_server.py &

# Test with Python script
cat > test_circuit_breaker.py <<'EOF'
import asyncio
from agent.tool_adapter.caller import ToolCaller
from agent.tool_adapter.schemas import ToolSpec, EndpointSpec, HTTPMethod

async def test_circuit_breaker():
    caller = ToolCaller(
        service_name="test",
        base_url="http://localhost:8080",
        token="sk-test-token-1234567890",
    )

    tool_spec = ToolSpec(
        name="test_tool",
        description="Test tool",
        input_schema={"type": "object"},
        output_schema={"type": "object"},
        endpoint=EndpointSpec(method=HTTPMethod.GET, path="/test-data"),
    )

    # Make multiple requests - circuit should open
    for i in range(7):
        result = await caller.call_tool(tool_spec, {"query": "test"})
        print(f"Call {i+1}: {result.code if hasattr(result, 'code') else 'SUCCESS'}")

    await caller.close()

asyncio.run(test_circuit_breaker())
EOF

uv run python test_circuit_breaker.py

# Expected output:
# Call 1: UPSTREAM_5XX
# Call 2: UPSTREAM_5XX
# Call 3: UPSTREAM_5XX
# Call 4: UPSTREAM_5XX
# Call 5: UPSTREAM_5XX
# Call 6: CIRCUIT_OPEN  <-- Circuit opened!
# Call 7: CIRCUIT_OPEN
```

#### Test 2: Rate Limiting

Test rate limiting behavior:

```python
# Create test_rate_limit.py
import asyncio
import time
from agent.tool_adapter.caller import ToolCaller
from agent.tool_adapter.schemas import (
    ToolSpec, EndpointSpec, HTTPMethod, RateLimitSpec
)

async def test_rate_limiting():
    caller = ToolCaller(
        service_name="test",
        base_url="http://localhost:8080",
        token="sk-test-token-1234567890",
    )

    # Tool with rate limit: 2 requests per second
    tool_spec = ToolSpec(
        name="test_tool",
        description="Test tool",
        input_schema={"type": "object"},
        output_schema={"type": "object"},
        endpoint=EndpointSpec(method=HTTPMethod.GET, path="/test-data"),
        rate_limit=RateLimitSpec(rps=2, burst=2),
    )

    # Make 5 rapid requests
    start = time.time()
    for i in range(5):
        result = await caller.call_tool(tool_spec, {"query": f"request-{i}"})
        elapsed = time.time() - start
        print(f"Request {i+1} completed at {elapsed:.2f}s")

    await caller.close()

asyncio.run(test_rate_limiting())

# Expected output:
# Request 1 completed at 0.05s
# Request 2 completed at 0.06s
# Request 3 completed at 0.51s  <-- Rate limited!
# Request 4 completed at 1.01s  <-- Rate limited!
# Request 5 completed at 1.51s  <-- Rate limited!
```

### Testing with Real MCP Services

If you have access to real MCP services (Odoo, Salesforce, etc.):

#### Step 1: Configure Real Service

```yaml
# src/agent/config/agent.config.yaml
services:
  - name: odoo
    base_url: ${ODOO_BASE_URL}
    token: ${ODOO_TOKEN}
    manifest_path: "/.well-known/mcp.tools.json"
    enabled: true
```

#### Step 2: Set Environment Variables

```bash
# .env
ANTHROPIC_API_KEY=your_real_anthropic_key
ODOO_BASE_URL=https://your-odoo-instance.com
ODOO_TOKEN=your_odoo_api_token
```

#### Step 3: Test Integration

```bash
# Check health
uv run python -m agent.cli check-health

# List tools
uv run python -m agent.cli list-tools

# Query agent
uv run python -m agent.cli query "Get purchase orders from last 24 hours"
```

### Debugging Local MCP Calls

Enable debug logging to see HTTP requests:

```bash
# Set debug logging
export LOG_LEVEL=DEBUG
export LOG_FORMAT=console

# Run with debug output
uv run python -m agent.cli query "test query" 2>&1 | grep -A 10 "http"
```

Example debug output:

```
2025-11-09 10:30:15 [debug] fetching_manifest service=test_service url=http://localhost:8080/.well-known/mcp.tools.json
2025-11-09 10:30:15 [debug] manifest_validated service=test_service tool_count=1
2025-11-09 10:30:16 [debug] tool_call_started tool=test_service.get_test_data arguments={'query': 'hello'}
2025-11-09 10:30:16 [debug] http_request method=GET url=http://localhost:8080/test-data
2025-11-09 10:30:16 [debug] http_response status=200 latency_ms=45
2025-11-09 10:30:16 [info ] tool_call_success tool=test_service.get_test_data latency_ms=45
```

### Manual Testing Checklist

Before committing changes:

- [ ] Mock MCP service starts successfully
- [ ] Agent loads manifest correctly
- [ ] Tools are registered with correct schemas
- [ ] Tool calls execute successfully
- [ ] Authentication headers are sent
- [ ] Error responses are handled gracefully
- [ ] Circuit breaker opens after failures
- [ ] Rate limiting is applied
- [ ] Retry logic works for transient failures
- [ ] Logs show correlation IDs
- [ ] No sensitive data in logs

### Common Manual Testing Issues

**Issue: "Connection refused"**
- Check mock server is running: `lsof -i :8080`
- Verify correct port in configuration
- Check firewall settings

**Issue: "401 Unauthorized"**
- Verify token in configuration
- Check Authorization header format
- Ensure mock server validates token correctly

**Issue: "Manifest validation failed"**
- Validate manifest JSON schema
- Check all required fields present
- Verify tool schema format

**Issue: "Tool not found"**
- Verify service is enabled in config
- Check tool name matches manifest
- Reload registry: `await registry.reload()`

---

## Quick Reference

### Essential Commands

```bash
# Setup
uv sync
uv run pre-commit install

# Run tests
make test                    # All tests, verbose
make test-fast              # All tests, quiet
make test-cov               # With coverage report
make check                  # All quality checks

# Specific tests
.venv/bin/pytest tests/unit                              # Unit tests only
.venv/bin/pytest tests/unit/test_security.py            # One file
.venv/bin/pytest -k "security"                          # Match pattern
.venv/bin/pytest -x                                     # Stop on first failure
.venv/bin/pytest --lf                                   # Last failed only

# Debug
.venv/bin/pytest -vvs                                   # Very verbose
.venv/bin/pytest --pdb                                  # Drop to debugger
.venv/bin/pytest -l                                     # Show local vars
.venv/bin/pytest --durations=10                         # Show slow tests

# Coverage
.venv/bin/pytest --cov=src --cov-report=html           # HTML report
open htmlcov/index.html                                # View report
```

### Test File Template

```python
"""Test description here."""
from __future__ import annotations

import pytest
from agent.module import function_to_test


class TestFeatureName:
    """Test feature description."""

    def test_normal_case(self) -> None:
        """Test normal case description."""
        # Arrange
        input_data = "value"

        # Act
        result = function_to_test(input_data)

        # Assert
        assert result == expected

    def test_edge_case(self) -> None:
        """Test edge case description."""
        with pytest.raises(ValueError):
            function_to_test(invalid_input)
```

---

## Additional Resources

- **pytest Documentation**: https://docs.pytest.org/
- **pytest-asyncio Guide**: https://pytest-asyncio.readthedocs.io/
- **respx Documentation**: https://lundberg.github.io/respx/
- **Coverage.py Guide**: https://coverage.readthedocs.io/

---

**Happy Testing! 🧪**
