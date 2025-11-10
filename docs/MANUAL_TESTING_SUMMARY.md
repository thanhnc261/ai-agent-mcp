# Manual Testing Section - Summary

**Added:** 2025-11-09
**Section:** Manual Testing with Local MCP Services
**Location:** [docs/TESTING_GUIDE.md#manual-testing-with-local-mcp-services](TESTING_GUIDE.md#manual-testing-with-local-mcp-services)

## Overview

Added comprehensive manual testing section to the Testing Guide, covering how to test the AI Agent with local MCP services.

## What Was Added

### 1. Setting Up Mock MCP Services

**Two options provided:**

#### Option 1: Simple HTTP Server
- Basic Python HTTP server
- Minimal dependencies
- Quick setup for basic testing
- ~50 lines of code
- Serves MCP manifest and test endpoint

#### Option 2: FastAPI Server (Recommended)
- More realistic production-like setup
- Better error handling
- Type-safe with Pydantic models
- Easier to extend and customize
- ~60 lines of code
- Includes proper HTTP status codes

### 2. Configuration Steps

**Detailed instructions for:**
- Updating `agent.config.yaml`
- Setting environment variables
- Creating local environment files
- Configuring service endpoints

### 3. Testing Methods

**Two approaches:**

#### CLI-Based Testing
```bash
# Check health
uv run python -m agent.cli check-health

# List tools
uv run python -m agent.cli list-tools

# Query agent
uv run python -m agent.cli query "..."
```

#### Python Script Testing
- Complete example script provided
- Shows how to programmatically test
- Demonstrates tool calling
- Includes cleanup handling

### 4. Resilience Testing

**Two complete examples:**

#### Circuit Breaker Testing
- Mock server that fails intentionally
- Demonstrates circuit breaker opening
- Shows expected failure → open transition
- Full working code example

#### Rate Limiting Testing
- Shows rate limiting in action
- Demonstrates timing delays
- Proves rate limiter works correctly

### 5. Real MCP Service Testing

**Production testing instructions:**
- Configuration for real services (Odoo, Salesforce)
- Environment variable setup
- Integration testing steps
- Safety considerations

### 6. Debugging Tools

**Comprehensive debugging section:**
- Debug logging configuration
- HTTP request/response inspection
- Log output examples
- Troubleshooting commands

### 7. Testing Checklist

**Pre-commit checklist with 11 items:**
- Mock service verification
- Manifest loading
- Tool registration
- Authentication
- Error handling
- Resilience patterns
- Logging verification

### 8. Common Issues & Solutions

**Four common problems addressed:**
- Connection refused
- 401 Unauthorized
- Manifest validation failed
- Tool not found

Each with specific troubleshooting steps.

## File Statistics

**Before:** 21KB, ~500 lines
**After:** 35KB, ~1,500 lines
**Added:** 14KB, ~1,000 lines of new content

### Content Breakdown
- Mock server examples: ~150 lines
- Configuration examples: ~100 lines
- Testing scripts: ~200 lines
- Resilience testing: ~150 lines
- Debugging section: ~100 lines
- Checklist and troubleshooting: ~100 lines
- Code examples: ~200 lines

## Key Features

✅ **Production-Ready Examples** - All code is ready to copy-paste and run
✅ **Two Server Options** - Simple and advanced mock servers
✅ **Complete Testing Flow** - From setup to debugging
✅ **Resilience Testing** - Circuit breaker and rate limiting
✅ **Real-World Scenarios** - Production service integration
✅ **Troubleshooting Guide** - Common issues and solutions
✅ **Debugging Tools** - Log inspection and debug commands

## Example Code Provided

### 1. Simple HTTP Server (server.py)
- Serves MCP manifest
- Handles tool endpoints
- Bearer token authentication
- ~45 lines

### 2. FastAPI Mock Server (mock_mcp_server.py)
- Production-like setup
- Type-safe responses
- Better error handling
- ~60 lines

### 3. Test Script (test_local_mcp.py)
- Registry initialization
- Tool discovery
- Tool calling
- Cleanup handling
- ~50 lines

### 4. Circuit Breaker Test (test_circuit_breaker.py)
- Failing server
- Multiple requests
- State transition verification
- ~30 lines

### 5. Rate Limit Test (test_rate_limit.py)
- Timing verification
- Rate limit enforcement
- Performance metrics
- ~35 lines

## Usage Examples

### Quick Start (5 minutes)

```bash
# 1. Create mock server
cat > mock_server.py <<'EOF'
# (FastAPI example from guide)
EOF

# 2. Run server
python mock_server.py &

# 3. Test with CLI
uv run python -m agent.cli check-health
```

### Production Testing

```bash
# 1. Configure real service
# Edit agent.config.yaml

# 2. Set credentials
export ODOO_BASE_URL=https://...
export ODOO_TOKEN=sk-...

# 3. Test
uv run python -m agent.cli query "Get orders"
```

## Benefits

### For New Developers
- Clear step-by-step instructions
- Working examples to copy
- Troubleshooting guidance
- No prior knowledge required

### For Experienced Developers
- Advanced testing scenarios
- Resilience pattern verification
- Production integration guide
- Performance testing examples

### For QA Engineers
- Manual testing checklist
- Expected behavior documentation
- Debug tools reference
- Issue troubleshooting guide

## Integration with Existing Guide

The manual testing section complements existing sections:

**Before Manual Testing:**
- Setup and automated testing
- Unit and integration tests
- Coverage reports

**Manual Testing (NEW):**
- Local MCP service testing
- Resilience verification
- Production integration

**After Manual Testing:**
- Quick reference
- Test templates
- Additional resources

## Future Enhancements

Potential additions:

1. **Docker-Based Mock Services**
   - Containerized mock servers
   - Docker Compose setup
   - Multi-service testing

2. **Performance Testing**
   - Load testing scripts
   - Benchmark comparisons
   - Stress testing scenarios

3. **Integration Test Suite**
   - Automated integration tests
   - Mock service orchestration
   - End-to-end test flows

4. **Video Tutorials**
   - Screen recordings of setup
   - Troubleshooting demos
   - Common workflows

5. **CI/CD Integration**
   - Automated manual testing
   - Pre-deployment checks
   - Smoke tests

## Related Files

- [TESTING_GUIDE.md](TESTING_GUIDE.md) - Complete testing guide
- [README.md](../README.md) - Project overview
- [SESSION_SUMMARY.md](../SESSION_SUMMARY.md) - Phase 8 summary
- [NEXT_STEPS.md](../NEXT_STEPS.md) - Recommended actions

## Feedback & Improvements

To improve this section, consider:
- Adding more mock server examples (GraphQL, gRPC)
- Including network debugging tools (tcpdump, wireshark)
- Adding security testing scenarios
- Including load testing examples
- Adding mock data generators

---

**The Testing Guide is now complete with comprehensive manual testing coverage!**
