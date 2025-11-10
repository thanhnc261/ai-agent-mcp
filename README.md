# AI Agent with MCP Integration

Production-ready AI Agent that dynamically integrates with multiple HTTP-based MCP servers.

## Quick Start

```bash
# Install dependencies
python3 -m uv sync

# Install pre-commit hooks
python3 -m uv run pre-commit install

# Run tests
python3 -m uv run pytest

# Run all checks
make check
```

## Features

- Dynamic tool discovery from MCP manifests
- Production resilience (retry, circuit breaker, rate limiting)
- Type-safe configuration with Pydantic Settings
- Structured logging with correlation IDs
- Modern Python tooling (UV, Ruff, mypy)

## Testing

### Quick Test Commands

```bash
# Run all tests
make test

# Run with coverage
make test-cov

# Run specific test
.venv/bin/pytest tests/unit/test_security.py -v
```

**For detailed testing documentation, see [Testing Guide](docs/TESTING_GUIDE.md)**

The Testing Guide covers:
- Testing environment setup
- Running and debugging tests
- Writing new tests with examples
- Common testing patterns
- Coverage reports
- CI/CD integration
- Troubleshooting common issues

## Documentation

- **[Testing Guide](docs/TESTING_GUIDE.md)** - Comprehensive local testing guide
- **[Implementation Plan](../AI-AGENT-MCP-FINAL-IMPLEMENTATION-PLAN.md)** - Complete implementation guide
- **[Session Summary](SESSION_SUMMARY.md)** - Latest session summary (Phase 8)
- **[Next Steps](NEXT_STEPS.md)** - Recommended next actions
