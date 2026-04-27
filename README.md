# MCP Server for Jira Qmetry & Confluence

A Model Context Protocol (MCP) server enabling AI assistants (Copilot, Claude) to programmatically manage test cases, log execution results, and generate reports across Jira Qmetry and Confluence.

## Features

- **Test Case Management**: Create, search, and manage test cases in Jira Qmetry
- **Execution Tracking**: Log test results (PASS/FAIL/SKIP) with notes and defect linking
- **Documentation**: Create and search Confluence pages for test documentation
- **Reporting**: Generate automated test execution reports with metrics
- **Local Integration**: Runs via stdio for seamless Copilot/Claude integration
- **Environment-based Configuration**: Secure credential management via environment variables

## Quick Start

### Prerequisites

- Python 3.10+
- Jira Qmetry with API access enabled
- Confluence Cloud with API token
- pip or uv package manager

### Installation

1. Clone the repository:
```bash
git clone https://github.com/yourorg/mcp-server-qmetry-confluence.git
cd mcp-server-qmetry-confluence
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -e .
# Or with dev dependencies: pip install -e ".[dev]"
```

4. Configure credentials:
```bash
cp .env.example .env
# Edit .env with your Jira Qmetry and Confluence credentials
```

### Running the Server

```bash
# Load environment variables
export $(cat .env | xargs)

# Run the MCP server
mcp-server-qmetry
```

The server communicates via stdio and is ready for Copilot/Claude integration.

## Configuration

Set these environment variables in your `.env` file:

| Variable | Description | Example |
|----------|-------------|---------|
| `QMETRY_API_TOKEN` | API token for Jira Qmetry | `abc123xyz...` |
| `QMETRY_BASE_URL` | QMetry API base URL | `https://qtmcloud.qmetry.com/rest/api` |
| `CONFLUENCE_USER_EMAIL` | Email for Confluence auth | `user@example.com` |
| `CONFLUENCE_API_TOKEN` | API token for Confluence | `xyz789...` |
| `CONFLUENCE_BASE_URL` | Confluence wiki base URL | `https://yoursite.atlassian.net/wiki` |
| `MCP_SERVER_DEBUG` | Enable debug logging | `false` or `true` |

## Supported Tools

### create_test_case
Creates a new test case in Jira Qmetry with steps and description.

**Parameters**:
- `projectKey` (required): Jira project key (e.g., "DEMO")
- `summary` (required): Test case title
- `description` (optional): Detailed description
- `testSteps` (optional): Array of `{step, expectedResult}` objects

**Example**:
```
Create a test case for "Login validation" in project "DEMO"
with steps: 1) Navigate to login, 2) Enter credentials, 3) Verify dashboard
```

### log_execution
Logs a test execution result (PASS/FAIL/SKIP).

**Parameters**:
- `testCaseKey` (required): QMetry test case key (e.g., "QTM-T1")
- `status` (required): PASS, FAIL, or SKIP
- `executedBy` (optional): Username or "automated"
- `executionNotes` (optional): Notes about execution
- `defectKey` (optional): Linked Jira defect

**Example**:
```
Log test QTM-T1 as PASS with notes "All assertions passed"
```

### search_tests
Searches for test cases in Jira Qmetry.

**Parameters**:
- `query` (required): Search keyword
- `projectKey` (optional): Filter by project
- `limit` (optional): Max results (default: 10)

**Example**:
```
Find all login tests in project DEMO
```

### search_confluence
Searches for pages in Confluence.

**Parameters**:
- `query` (required): Search keyword
- `spaceKey` (optional): Filter by space
- `limit` (optional): Max results (default: 10)

**Example**:
```
Find test plan documentation pages
```

### generate_test_report
Generates an automated test execution report.

**Parameters**:
- `projectKey` (required): QMetry project key
- `startDate` (optional): Report start date (YYYY-MM-DD)
- `endDate` (optional): Report end date (YYYY-MM-DD)
- `includePassedTests` (optional): Include passing tests (default: true)
- `publishToConfluence` (optional): Publish report as page (default: false)
- `confluenceSpaceKey` (optional): Target space if publishing

**Example**:
```
Generate test report for DEMO project for last 7 days and publish to QA space
```

### generate_tests_from_confluence
Generate test cases from Confluence requirements using template-based generation with flexible scoping and auto-assigned priorities.

**Parameters**:
- `confluence_page_id` (required, string): Confluence page ID or URL to extract requirements from
- `project_key` (required, string): Qmetry project key where test cases will be created
- `auto_create` (optional, boolean, default: false): If true, automatically create test cases in Qmetry. If false, return preview only.
- `combine_threshold` (optional, integer, default: 3): Maximum number of requirements to intelligently combine into one test case

**Returns**:
- `status`: "success" or "error"
- `requirements_found`: Number of requirements extracted
- `test_cases_generated`: Number of test cases generated
- `test_cases`: Array of generated test case objects
- `qmetry_created`: Number of test cases created in Qmetry (if auto_create=true)
- `confluence_link`: Link to source Confluence page for traceability
- `preview`: Boolean indicating if results are preview only

**Example**:
```
Tool: generate_tests_from_confluence
Input: {
  "confluence_page_id": "12345",
  "project_key": "DEMO",
  "auto_create": false,
  "combine_threshold": 3
}

Output: {
  "status": "success",
  "requirements_found": 8,
  "test_cases_generated": 5,
  "preview": true,
  "test_cases": [
    {
      "title": "User login validation",
      "priority": "P0",
      "steps": 3,
      "source_requirements": ["req-1", "req-2"]
    }
  ],
  "confluence_link": "https://confluence.example.com/wiki/spaces/DEMO/pages/12345"
}
```

**Priority Assignment**:
- P0: CRITICAL, URGENT, MUST, BLOCKER keywords
- P1: HIGH, IMPORTANT, SHOULD, REGRESSION keywords
- P2: MEDIUM, NICE_TO_HAVE, CAN keywords
- P3: LOW, OPTIONAL keywords or default

**Supported Requirement Formats**:
- Raw/unstructured: Plain text requirements (auto-detected)
- Structured: "Requirement: ...", "Description: ...", "Acceptance Criteria: ...", "Priority: ..."

**Test Case Generation**:
- Template-based (deterministic, not AI)
- Flexible scoping: intelligently combines related requirements
- Traceability: stores Confluence page link for source tracking

## Client Integration

### GitHub Copilot

Add to your Copilot configuration:

```json
{
  "mcpServers": {
    "qmetry-confluence": {
      "command": "python",
      "args": ["-m", "mcp_server_qmetry"],
      "env": {
        "QMETRY_API_TOKEN": "${QMETRY_API_TOKEN}",
        "CONFLUENCE_API_TOKEN": "${CONFLUENCE_API_TOKEN}",
        "CONFLUENCE_USER_EMAIL": "${CONFLUENCE_USER_EMAIL}"
      }
    }
  }
}
```

### Claude / Anthropic

Similar configuration with appropriate client setup.

## Development

### Running Tests

```bash
# Run all tests with coverage
pytest

# Run specific test file
pytest tests/test_qmetry_client.py

# Run with verbose output
pytest -v
```

### Code Quality

```bash
# Format and lint
ruff check --fix src/

# Type checking
mypy src/
```

## Architecture

```
┌─────────────────────────────────┐
│   LLM / Copilot Client          │
└──────────────┬──────────────────┘
               │
        ┌──────▼──────┐
        │ MCP Server  │
        ├─────────────┤
        │ Tool Mgmt   │
        │ QMetry      │
        │ Confluence  │
        │ Logging     │
        └──────┬──────┘
               │
        ┌──────┴─────────────┬─────────────┐
        ▼                    ▼             ▼
   ┌─────────┐         ┌──────────┐   ┌────────┐
   │ QMetry  │         │Confluence│   │Logging │
   │  API    │         │   API    │   │ Files  │
   └─────────┘         └──────────┘   └────────┘
```

## Error Handling

The server gracefully handles:
- Authentication failures (401/403)
- Rate limiting (429) with exponential backoff
- Network timeouts
- Invalid input schemas
- API version mismatches

All errors are logged and returned with helpful messages to the client.

## Security

- Credentials are never logged or exposed in error messages
- All API communication is HTTPS only
- Input validation via Pydantic schemas
- Rate limiting prevents API abuse
- Credentials managed via environment variables (not hardcoded)

## Troubleshooting

**"Connection refused" errors**:
- Verify QMetry and Confluence URLs are correct
- Check firewall/proxy settings
- Ensure API tokens are valid

**"Invalid API token" errors**:
- Regenerate tokens in QMetry/Confluence settings
- Verify email/token pairs match your account

**"Rate limit exceeded" errors**:
- Server retries automatically
- Reduce concurrent requests if persistent
- Contact QMetry/Confluence support for quota increases

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## License

MIT License - see LICENSE file for details

## Support

- Issues: GitHub Issues
- Documentation: See `/docs` directory
- API Reference: QMetry Swagger Portal, Confluence REST API docs

## Roadmap

- [ ] Bulk test case import
- [ ] Test cycle management
- [ ] Advanced filtering and sorting
- [ ] Custom report templates
- [ ] Test execution dashboards
- [ ] Jira issue auto-creation from failures
