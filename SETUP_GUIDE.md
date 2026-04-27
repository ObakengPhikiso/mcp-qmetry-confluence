# MCP Server for Jira Qmetry & Confluence - Setup Guide

Complete step-by-step guide for setting up and deploying the MCP server for manual testing teams.

## Prerequisites

- **Python 3.10+** (required by MCP SDK)
- **Jira Qmetry** instance with API access
- **Confluence Cloud** workspace with API token
- **Copilot CLI** or compatible MCP client

## Installation

### 1. System Setup

#### macOS / Linux
```bash
# Install Python 3.10+ (using Homebrew on macOS)
brew install python@3.10

# Create virtual environment
python3.10 -m venv venv
source venv/bin/activate
```

#### Windows (PowerShell)
```powershell
# Install Python 3.10+ from python.org or:
choco install python@3.10  # using Chocolatey

# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Clone and Install

```bash
cd mcp-qmetry-confluence
pip install -e ".[dev]"  # installs with test dependencies
# OR for production:
pip install -e .
```

### 3. Configure Credentials

#### a) Get QMetry API Token

1. Log in to your QMetry instance
2. Go to **Settings → API Tokens** (or **Admin → API Tokens**)
3. Click **Generate Token**
4. Copy the token (you won't see it again)

#### b) Get Confluence API Token

1. Log in to Confluence Cloud with your account
2. Go to https://id.atlassian.com/manage-profile/security/api-tokens
3. Click **Create API token**
4. Copy the token
5. Also note your email address (required for auth)

#### c) Set Environment Variables

Create a `.env` file in the project root (or set in your shell):

```bash
# QMetry Configuration
QMETRY_API_TOKEN="your_qmetry_api_token_here"
QMETRY_BASE_URL="https://your-instance.qmetry.com"

# Confluence Configuration (Atlassian Cloud)
CONFLUENCE_USER_EMAIL="your-email@company.com"
CONFLUENCE_API_TOKEN="your_confluence_api_token_here"
CONFLUENCE_BASE_URL="https://your-workspace.atlassian.net"

# Optional: Enable debug logging
DEBUG=true

# Optional: Adjust timeouts (seconds)
API_TIMEOUT=30
```

**Security Note**: Never commit `.env` to version control. Use `.env.example` as template.

## Testing

### Run Unit Tests (Mocked APIs)

```bash
# All tests
pytest tests/ -v

# Specific test file
pytest tests/test_qmetry_client.py -v

# With coverage report
pytest tests/ --cov=src/mcp_server_qmetry --cov-report=html
```

### Run Integration Tests (Requires Real Credentials)

```bash
# Create and populate integration test database
pytest tests/test_integration.py -v -s

# Run specific integration test
pytest tests/test_integration.py::test_create_test_case_live -v -s
```

**Note**: Integration tests require valid credentials in `.env` and will create real objects in your QMetry/Confluence instances.

## Running the Server

### Start the MCP Server

```bash
# Option 1: Direct command
mcp-server-qmetry

# Option 2: Python module
python -m mcp_server_qmetry

# Option 3: With debug logging
DEBUG=true mcp-server-qmetry
```

The server will start listening on stdin/stdout (stdio transport).

### Connect with Copilot CLI

In your Copilot CLI config (`~/.config/copilot/config.json` or equivalent):

```json
{
  "mcpServers": {
    "qmetry": {
      "command": "python",
      "args": ["-m", "mcp_server_qmetry"],
      "env": {
        "QMETRY_API_TOKEN": "${QMETRY_API_TOKEN}",
        "QMETRY_BASE_URL": "${QMETRY_BASE_URL}",
        "CONFLUENCE_USER_EMAIL": "${CONFLUENCE_USER_EMAIL}",
        "CONFLUENCE_API_TOKEN": "${CONFLUENCE_API_TOKEN}",
        "CONFLUENCE_BASE_URL": "${CONFLUENCE_BASE_URL}"
      }
    }
  }
}
```

Then in Copilot:
```
@qmetry

# Available tools will be auto-discovered:
# - create_test_case
# - log_execution
# - search_tests
# - search_confluence
# - create_confluence_page
# - generate_test_report
```

## Tool Usage Examples

### 1. Create Test Case

```
User: @qmetry Create a test case for login validation
      projectKey: DEMO
      summary: "Test user login with valid credentials"
      description: "Verify login works with correct username/password"
      testSteps: [
        {"step": "Navigate to login page", "expectedResult": "Login page loads"},
        {"step": "Enter valid credentials", "expectedResult": "Credentials accepted"},
        {"step": "Click Login button", "expectedResult": "Redirected to dashboard"}
      ]
```

### 2. Log Test Execution

```
User: @qmetry Log test execution for QTM-T123
      testCaseKey: "QTM-T123"
      status: "PASS"
      executedBy: "alice@company.com"
      executionNotes: "Test completed successfully in staging environment"
```

### 3. Search Test Cases

```
User: @qmetry Search for test cases in DEMO project
      query: "login"
      projectKey: "DEMO"
      limit: 20
```

### 4. Search Confluence

```
User: @qmetry Search Confluence for testing documentation
      query: "manual testing guidelines"
      spaceKey: "QA"
      limit: 10
```

### 5. Create Confluence Page

```
User: @qmetry Create a Confluence page with test report
      title: "Test Execution Report - Sprint 23"
      spaceKey: "QA"
      body: "<h2>Test Results</h2><p>Total: 150, Passed: 145, Failed: 5</p>"
      parentPageId: "12345"  # optional, for hierarchy
```

### 6. Generate Test Report

```
User: @qmetry Generate test report for Q4 execution
      projectKey: "DEMO"
      startDate: "2024-01-01"
      endDate: "2024-03-31"
      includePassedTests: true
      publishToConfluence: true
      confluenceSpaceKey: "QA"
```

## Troubleshooting

### "ModuleNotFoundError: No module named 'mcp'"

**Cause**: MCP SDK requires Python 3.10+

**Solution**:
```bash
python3.10 --version  # verify you have 3.10+
python3.10 -m venv venv
source venv/bin/activate
pip install -e .
```

### "ConnectionError: Failed to reach QMetry API"

**Cause**: Invalid base URL or network issue

**Solution**:
```bash
# Test connectivity
curl -H "Authorization: Bearer ${QMETRY_API_TOKEN}" \
  "${QMETRY_BASE_URL}/api/v2/projects"

# Verify credentials in .env
echo $QMETRY_BASE_URL
echo $QMETRY_API_TOKEN | head -c 10  # show first 10 chars only
```

### "401 Unauthorized from Confluence"

**Cause**: Invalid email or API token

**Solution**:
```bash
# Test Confluence auth
curl -u "${CONFLUENCE_USER_EMAIL}:${CONFLUENCE_API_TOKEN}" \
  "${CONFLUENCE_BASE_URL}/rest/api/3/myself"

# Verify API token is current (they expire)
# Re-generate at: https://id.atlassian.com/manage-profile/security/api-tokens
```

### "429 Too Many Requests"

**Cause**: Rate limiting from QMetry or Confluence

**Solution**:
- The server automatically retries with exponential backoff
- Confluence: 300 requests/hour per user
- QMetry: Depends on instance, check admin panel
- Monitor logs with `DEBUG=true` to see retry attempts

### "Tool not discovered by Copilot"

**Cause**: Server not started or MCP client not configured

**Solution**:
```bash
# 1. Verify server starts without error
DEBUG=true mcp-server-qmetry

# 2. Check Copilot config has correct command and env vars
cat ~/.config/copilot/config.json | grep -A 10 qmetry

# 3. Restart Copilot CLI
copilot restart  # or restart your terminal
```

## Performance Tuning

### Increase Timeout for Slow Networks

```bash
export API_TIMEOUT=60  # default is 30
mcp-server-qmetry
```

### Enable Connection Pooling (for multiple requests)

The server uses `httpx.AsyncClient` with connection pooling enabled by default. Reuse the same server instance across multiple tool calls for best performance.

### Rate Limit Handling

The server implements exponential backoff:
- Retry 1: 2 seconds
- Retry 2: 4 seconds
- Retry 3: 8 seconds
- Max: 3 retries

Configure in `.env`:
```bash
MAX_RETRIES=5  # increase retry attempts
```

## Production Deployment

### Using with GitHub Actions

Create `.github/workflows/test-execution.yml`:

```yaml
name: QMetry Test Execution
on: [workflow_dispatch]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.10'
      
      - name: Install MCP Server
        run: pip install git+https://github.com/your-org/mcp-qmetry-confluence.git
      
      - name: Run Tests
        env:
          QMETRY_API_TOKEN: ${{ secrets.QMETRY_API_TOKEN }}
          CONFLUENCE_API_TOKEN: ${{ secrets.CONFLUENCE_API_TOKEN }}
        run: mcp-server-qmetry < test-commands.txt > results.json
```

### Docker Deployment

```dockerfile
FROM python:3.10-slim

WORKDIR /app
COPY . .

RUN pip install -e .

ENTRYPOINT ["mcp-server-qmetry"]
```

Build and run:
```bash
docker build -t qmetry-mcp .
docker run -e QMETRY_API_TOKEN=... -e CONFLUENCE_API_TOKEN=... qmetry-mcp
```

## Support & Documentation

- **Architecture**: See `docs/architecture.md`
- **API Reference**: See `docs/api-reference.md`
- **Troubleshooting**: This file, section "Troubleshooting"
- **Contributing**: See `CONTRIBUTING.md`

## FAQ

**Q: Can I use this with Jira Server (self-hosted)?**
A: Currently supports QMetry Cloud and Confluence Cloud. Self-hosted requires URL changes in config.py.

**Q: How do I update a test case that's already created?**
A: Phase 3 will add `update_test_case` tool. Currently, delete and recreate.

**Q: Can I export test results to Excel?**
A: The `generate_test_report` tool returns JSON, which can be imported to Excel. Phase 5 will add Excel format.

**Q: What if QMetry/Confluence are down?**
A: The server will return error messages. No automatic queuing yet (Phase 5).

**Q: Can I run multiple servers?**
A: Yes, each can use different credentials. Configure separately in Copilot config.

## Changelog

### v0.1.0 (Current)
- ✅ Core MCP framework with stdio transport
- ✅ 6 priority tools (create_test_case, log_execution, search_tests, search_confluence, create_confluence_page, generate_test_report)
- ✅ QMetry and Confluence HTTP clients with auth
- ✅ Input validation and error handling
- ✅ Unit tests with mocked APIs
- ⏳ Integration tests (requires credentials)
- ⏳ Advanced tools (update_test_case, bulk operations)
- ⏳ Report publishing to Confluence

See `ROADMAP.md` for planned features.
