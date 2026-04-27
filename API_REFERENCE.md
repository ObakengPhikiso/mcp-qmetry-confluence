# API Reference: MCP Tools for Jira Qmetry & Confluence

Complete reference for all available tools in the MCP server.

## Tool: create_test_case

Create a new test case in QMetry.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "projectKey": {
      "type": "string",
      "description": "QMetry project key (e.g., 'DEMO')",
      "example": "DEMO"
    },
    "summary": {
      "type": "string",
      "description": "Test case title/summary",
      "example": "Test user login with valid credentials"
    },
    "description": {
      "type": "string",
      "description": "Detailed test case description",
      "example": "Verify that users can successfully login with correct email and password"
    },
    "testSteps": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "step": {
            "type": "string",
            "description": "Individual test step"
          },
          "expectedResult": {
            "type": "string",
            "description": "Expected outcome for this step"
          }
        },
        "required": ["step", "expectedResult"]
      },
      "description": "Ordered list of test steps with expected results",
      "example": [
        {
          "step": "Navigate to https://app.example.com/login",
          "expectedResult": "Login page loads successfully"
        },
        {
          "step": "Enter email 'test@example.com' and password 'Test123!@#'",
          "expectedResult": "Credentials are accepted"
        },
        {
          "step": "Click Login button",
          "expectedResult": "Redirected to dashboard, session established"
        }
      ]
    }
  },
  "required": ["projectKey", "summary"]
}
```

### Response

```json
{
  "testCaseKey": "DEMO-T123",
  "id": "uuid-12345",
  "created": "2024-01-15T10:30:00Z",
  "createdBy": "api_token",
  "status": "ACTIVE"
}
```

### Errors

| Code | Reason | Solution |
|------|--------|----------|
| 400 | Invalid projectKey or missing summary | Verify projectKey exists and summary is not empty |
| 401 | Invalid or expired API token | Check QMETRY_API_TOKEN in environment |
| 403 | User lacks permission to create test cases | Contact QMetry admin for project access |
| 429 | Rate limit exceeded | Wait before retrying (exponential backoff applied) |
| 500 | QMetry server error | Try again later; check QMetry status page |

### Example Usage

```
User: @qmetry Create a test case
      projectKey: DEMO
      summary: "Test API authentication"
      description: "Verify API auth works with valid token"
      testSteps: [
        {"step": "Make GET /api/v1/auth with token", "expectedResult": "200 OK response"},
        {"step": "Make GET /api/v1/auth with invalid token", "expectedResult": "401 Unauthorized"}
      ]
```

---

## Tool: log_execution

Record the execution result (PASS/FAIL/SKIP) for a test case.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "testCaseKey": {
      "type": "string",
      "description": "QMetry test case key to execute",
      "example": "DEMO-T123"
    },
    "status": {
      "type": "string",
      "enum": ["PASS", "FAIL", "SKIP"],
      "description": "Execution result status",
      "example": "PASS"
    },
    "executedBy": {
      "type": "string",
      "description": "Who executed the test (name or email)",
      "example": "alice@company.com"
    },
    "executionNotes": {
      "type": "string",
      "description": "Additional notes about execution",
      "example": "Test passed but took longer than expected"
    },
    "defectKey": {
      "type": "string",
      "description": "Optional Jira issue key if test failed",
      "example": "JIRA-456"
    }
  },
  "required": ["testCaseKey", "status"]
}
```

### Response

```json
{
  "executionId": "DEMO-E12345",
  "testCaseKey": "DEMO-T123",
  "status": "PASS",
  "timestamp": "2024-01-15T11:45:30Z",
  "linkedDefect": null
}
```

### Errors

| Code | Reason | Solution |
|------|--------|----------|
| 400 | Invalid status or testCaseKey | Status must be PASS/FAIL/SKIP, testCaseKey must exist |
| 404 | Test case not found | Verify testCaseKey is correct (check with search_tests tool) |
| 429 | Rate limit exceeded | Batch multiple executions; wait before retry |

### Example Usage

```
User: @qmetry Log test execution
      testCaseKey: "DEMO-T123"
      status: "PASS"
      executedBy: "alice@company.com"
      executionNotes: "Test executed on staging environment, all steps passed"
```

---

## Tool: search_tests

Find test cases by keyword, project, or other criteria.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "Search keyword or phrase",
      "example": "login"
    },
    "projectKey": {
      "type": "string",
      "description": "Optional filter by project key",
      "example": "DEMO"
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100,
      "default": 10,
      "description": "Maximum number of results to return",
      "example": 20
    }
  },
  "required": ["query"]
}
```

### Response

```json
{
  "total": 5,
  "limit": 10,
  "results": [
    {
      "testCaseKey": "DEMO-T1",
      "summary": "Test user login",
      "projectKey": "DEMO",
      "status": "ACTIVE",
      "createdDate": "2024-01-01T00:00:00Z",
      "lastExecutedDate": "2024-01-15T10:30:00Z"
    },
    {
      "testCaseKey": "DEMO-T2",
      "summary": "Test admin login",
      "projectKey": "DEMO",
      "status": "ACTIVE",
      "createdDate": "2024-01-02T00:00:00Z",
      "lastExecutedDate": "2024-01-14T15:20:00Z"
    }
  ]
}
```

### Errors

| Code | Reason | Solution |
|------|--------|----------|
| 400 | Query is too short or empty | Provide a search query with at least 1 character |
| 429 | Too many search requests | Batch searches or wait before next request |

### Example Usage

```
User: @qmetry Search for test cases
      query: "login validation"
      projectKey: "DEMO"
      limit: 25
```

---

## Tool: search_confluence

Find documentation pages in Confluence.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "Search keyword or CQL query",
      "example": "testing guidelines"
    },
    "spaceKey": {
      "type": "string",
      "description": "Optional filter by space key",
      "example": "QA"
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100,
      "default": 10,
      "description": "Maximum results to return"
    }
  },
  "required": ["query"]
}
```

### Response

```json
{
  "total": 3,
  "results": [
    {
      "id": "123456",
      "title": "Testing Guidelines for QA Team",
      "spaceKey": "QA",
      "url": "https://company.atlassian.net/wiki/spaces/QA/pages/123456",
      "lastModified": "2024-01-10T14:20:00Z",
      "lastModifiedBy": "alice@company.com"
    },
    {
      "id": "123457",
      "title": "Manual Testing Best Practices",
      "spaceKey": "QA",
      "url": "https://company.atlassian.net/wiki/spaces/QA/pages/123457",
      "lastModified": "2024-01-12T09:15:00Z",
      "lastModifiedBy": "bob@company.com"
    }
  ]
}
```

### Errors

| Code | Reason | Solution |
|------|--------|----------|
| 400 | Invalid query or spaceKey | Query must not be empty; verify spaceKey is valid |
| 401 | Invalid Confluence credentials | Check CONFLUENCE_API_TOKEN and CONFLUENCE_USER_EMAIL |
| 429 | Rate limit from Confluence | Default: 300 requests/hour per user |

### Example Usage

```
User: @qmetry Search Confluence
      query: "automated test execution"
      spaceKey: "QA"
      limit: 15
```

---

## Tool: create_confluence_page

Create a new page in Confluence.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "title": {
      "type": "string",
      "description": "Page title",
      "example": "Test Execution Report - Sprint 23"
    },
    "spaceKey": {
      "type": "string",
      "description": "Confluence space where page will be created",
      "example": "QA"
    },
    "body": {
      "type": "string",
      "description": "Page content in HTML storage format",
      "example": "<h1>Report</h1><p>Content here</p>"
    },
    "parentPageId": {
      "type": "string",
      "description": "Optional parent page ID for hierarchy",
      "example": "12345"
    }
  },
  "required": ["title", "spaceKey", "body"]
}
```

### Response

```json
{
  "id": "987654",
  "title": "Test Execution Report - Sprint 23",
  "spaceKey": "QA",
  "url": "https://company.atlassian.net/wiki/spaces/QA/pages/987654",
  "created": "2024-01-15T12:00:00Z",
  "status": "current"
}
```

### HTML Storage Format Examples

```html
<!-- Heading and paragraph -->
<h1>Test Report</h1>
<p>This is a test report.</p>

<!-- Table -->
<table>
  <tr><th>Test Case</th><th>Status</th><th>Time</th></tr>
  <tr><td>Test 1</td><td>PASS</td><td>2.5s</td></tr>
  <tr><td>Test 2</td><td>FAIL</td><td>3.1s</td></tr>
</table>

<!-- Bulleted list -->
<ul>
  <li>Item 1</li>
  <li>Item 2</li>
</ul>

<!-- Code block -->
<pre><code>function test() { return true; }</code></pre>
```

### Errors

| Code | Reason | Solution |
|------|--------|----------|
| 400 | Invalid spaceKey or missing title | Verify space exists; title must not be empty |
| 403 | User lacks space edit permission | Contact Confluence admin |
| 404 | Parent page not found | Verify parentPageId exists in target space |
| 409 | Title already exists in space | Use unique title or update existing page |

### Example Usage

```
User: @qmetry Create a Confluence page
      title: "Automated Test Report - 2024-01-15"
      spaceKey: "QA"
      body: "<h2>Summary</h2><p>150 tests executed, 145 passed, 5 failed.</p>"
      parentPageId: "12345"
```

---

## Tool: generate_test_report

Generate a test execution report (MVP version - structure only).

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "projectKey": {
      "type": "string",
      "description": "QMetry project to report on",
      "example": "DEMO"
    },
    "startDate": {
      "type": "string",
      "format": "date",
      "description": "Optional start date (YYYY-MM-DD)",
      "example": "2024-01-01"
    },
    "endDate": {
      "type": "string",
      "format": "date",
      "description": "Optional end date (YYYY-MM-DD)",
      "example": "2024-01-31"
    },
    "includePassedTests": {
      "type": "boolean",
      "default": true,
      "description": "Whether to include passed tests in report"
    },
    "publishToConfluence": {
      "type": "boolean",
      "default": false,
      "description": "Auto-publish report to Confluence"
    },
    "confluenceSpaceKey": {
      "type": "string",
      "description": "Required if publishToConfluence is true",
      "example": "QA"
    }
  },
  "required": ["projectKey"]
}
```

### Response (MVP - Structure Template)

```json
{
  "reportId": "report-12345",
  "projectKey": "DEMO",
  "generatedAt": "2024-01-15T13:45:00Z",
  "period": {
    "startDate": "2024-01-01",
    "endDate": "2024-01-31"
  },
  "metrics": {
    "totalExecutions": 0,
    "passed": 0,
    "failed": 0,
    "skipped": 0,
    "passRate": 0.0
  },
  "executionDetails": [],
  "confluencePage": null,
  "notes": "MVP version - metrics populated in Phase 5"
}
```

### Full Response (Post-Phase 5)

```json
{
  "reportId": "report-12345",
  "projectKey": "DEMO",
  "generatedAt": "2024-01-15T13:45:00Z",
  "period": {
    "startDate": "2024-01-01",
    "endDate": "2024-01-31"
  },
  "metrics": {
    "totalExecutions": 342,
    "passed": 321,
    "failed": 15,
    "skipped": 6,
    "passRate": 0.938,
    "avgExecutionTime": 4.2,
    "maxExecutionTime": 12.5,
    "minExecutionTime": 0.3
  },
  "executionDetails": [
    {
      "testCaseKey": "DEMO-T1",
      "summary": "Test login",
      "executions": 23,
      "passCount": 21,
      "failCount": 2,
      "passRate": 0.913,
      "avgTime": 3.2
    }
  ],
  "defectCorrelation": [
    {
      "testCaseKey": "DEMO-T5",
      "failureRate": 0.5,
      "linkedDefects": ["BUG-123", "BUG-124"]
    }
  ],
  "confluencePage": {
    "id": "98765",
    "url": "https://company.atlassian.net/wiki/spaces/QA/pages/98765",
    "created": "2024-01-15T13:45:30Z"
  }
}
```

### Errors

| Code | Reason | Solution |
|------|--------|----------|
| 400 | Invalid projectKey or date range | Verify project exists; ensure startDate < endDate |
| 404 | Project not found | Check projectKey is correct |
| 409 | confluenceSpaceKey required but not provided | Add confluenceSpaceKey if publishToConfluence is true |

### Example Usage

```
User: @qmetry Generate a test report
      projectKey: "DEMO"
      startDate: "2024-01-01"
      endDate: "2024-01-31"
      includePassedTests: true
      publishToConfluence: true
      confluenceSpaceKey: "QA"
```

---

## Tool: generate_tests_from_confluence

Extract requirements from Confluence and generate test cases in Qmetry using template-based generation.

### Input Schema

```json
{
  "type": "object",
  "properties": {
    "confluence_page_id": {
      "type": "string",
      "description": "Confluence page ID or URL to extract requirements from",
      "example": "12345"
    },
    "project_key": {
      "type": "string",
      "description": "Qmetry project key where test cases will be created",
      "example": "DEMO"
    },
    "auto_create": {
      "type": "boolean",
      "default": false,
      "description": "If true, automatically create test cases in Qmetry. If false, return preview only."
    },
    "combine_threshold": {
      "type": "integer",
      "default": 3,
      "minimum": 1,
      "maximum": 10,
      "description": "Maximum number of requirements to intelligently combine into one test case"
    }
  },
  "required": ["confluence_page_id", "project_key"]
}
```

### Response

```json
{
  "status": "success",
  "requirements_found": 8,
  "test_cases_generated": 5,
  "preview": true,
  "test_cases": [
    {
      "title": "User login validation",
      "description": "Verify user login with valid credentials",
      "priority": "P0",
      "steps": 3,
      "source_requirements": ["req-1", "req-2"]
    },
    {
      "title": "Invalid credentials handling",
      "description": "Verify proper error handling for invalid login",
      "priority": "P1",
      "steps": 2,
      "source_requirements": ["req-3"]
    }
  ],
  "qmetry_created": 0,
  "confluence_link": "https://confluence.example.com/wiki/spaces/DEMO/pages/12345"
}
```

### Implementation Details

- **RequirementParser**: Extracts requirements from Confluence HTML with dual-format support (raw text + structured blocks)
- **TestCaseGenerator**: Converts requirements to test case structures using template-based generation
- **Priority Assignment**: Keyword + complexity-based priority bumping:
  - P0: CRITICAL, URGENT, MUST, BLOCKER keywords
  - P1: HIGH, IMPORTANT, SHOULD, REGRESSION keywords
  - P2: MEDIUM, NICE_TO_HAVE, CAN keywords
  - P3: LOW, OPTIONAL keywords or default
- **Flexible Scoping**: Analyzes requirement relatedness (keyword overlap, sequential flow) to decide combining
- **Traceability**: Stores Confluence page URL for requirement source tracking
- **Preview Mode**: Test generation without creating in Qmetry

### Supported Requirement Formats

**Raw/Unstructured** (auto-detected):
```
Users must be able to login with their email and password.
The system should validate email format and password strength.
When login fails, display an error message.
```

**Structured Requirement Blocks**:
```
Requirement: User account creation
Description: Allow new users to create accounts
Acceptance Criteria:
- Email validation
- Password strength rules
- Confirmation email sent
Priority: P1
```

### Error Handling

| Code | Reason | Solution |
|------|--------|----------|
| 400 | Invalid confluence_page_id or missing project_key | Verify page ID exists and project_key is correct |
| 404 | Page not found in Confluence | Check confluence_page_id, verify page still exists |
| 401 | Invalid Confluence credentials | Check CONFLUENCE_API_TOKEN in environment |
| 400 | Empty page (no requirements) | Page must contain at least one requirement |
| 400 | Invalid project_key in Qmetry | Verify project_key exists if auto_create is true |

### Example Usage

```
User: @qmetry Generate tests from Confluence requirements
      confluence_page_id: "12345"
      project_key: "DEMO"
      auto_create: false
      combine_threshold: 3
```

**Response** (preview mode):
```
✅ 8 requirements extracted from page
📋 5 test cases generated (preview mode - not created in Qmetry)

Generated Test Cases:
1. [P0] User login validation (2 requirements combined)
2. [P1] Invalid credentials error handling (1 requirement)
3. [P2] Session timeout behavior (2 requirements combined)
4. [P1] Password reset flow (2 requirements combined)
5. [P3] UI accessibility checks (1 requirement)

Source: https://confluence.example.com/wiki/spaces/DEMO/pages/12345
```

### Design Decisions

- **Template-based generation**: Ensures predictable, maintainable test case structure without AI unpredictability
- **Flexible scoping**: Balances detail with manageability - intelligently combines related requirements up to threshold
- **Dual-format parsing**: Supports both raw text (quick, informal) and structured blocks (formal, documented)
- **Confluence traceability**: Links generated test cases back to source page for full requirement audit trail
- **Preview mode**: Allows users to validate test generation before committing to Qmetry

---

## Error Responses

### Standard Error Format

All tools return errors in this format:

```json
{
  "error": {
    "code": 400,
    "message": "Validation error",
    "details": "Field 'projectKey' is required"
  }
}
```

### Common HTTP Codes

| Code | Meaning | Retry |
|------|---------|-------|
| 400 | Bad request (invalid input) | No - fix input |
| 401 | Unauthorized (invalid credentials) | No - check tokens |
| 403 | Forbidden (permission denied) | No - contact admin |
| 404 | Not found (resource doesn't exist) | No - verify resource ID |
| 429 | Too many requests (rate limited) | Yes - exponential backoff |
| 500+ | Server error | Yes - try again later |

---

## Rate Limits

### QMetry

- Default: No published limit, but recommended max 100 requests/minute
- Retry strategy: Exponential backoff (2^n seconds up to 8 seconds)
- Check `Retry-After` header in 429 responses

### Confluence Cloud

- Default: 300 requests/hour per user
- Retry strategy: Respect `Retry-After` header
- Batch operations recommended for bulk updates

---

## Examples

See `SETUP_GUIDE.md` for complete usage examples with tool calls.
