# Contributing to MCP Qmetry Confluence Server

Thank you for your interest in contributing! This guide explains how to set up your development environment, run tests, and submit changes.

## Getting Started

### Prerequisites

- Python 3.10+
- Git
- QMetry and Confluence Cloud accounts (for integration testing)

### 1. Clone and Setup

```bash
git clone https://github.com/your-org/mcp-qmetry-confluence.git
cd mcp-qmetry-confluence

python3.10 -m venv venv
source venv/bin/activate  # or .\venv\Scripts\Activate.ps1 on Windows
pip install -e ".[dev]"
```

### 2. Verify Setup

```bash
pytest tests/ -v
# All 12 unit tests should pass
```

## Development Workflow

### Before You Start

1. Create an issue on GitHub describing the feature/bug
2. Assign it to yourself
3. Create a feature branch: `git checkout -b feature/your-feature-name`

### Making Changes

#### Code Style

- Follow **PEP 8** (enforced via `black` in CI)
- Use type hints for all functions
- Max line length: 100 characters
- Use f-strings for string formatting

Example:
```python
async def create_test_case(
    self,
    project_key: str,
    summary: str,
    description: str | None = None,
) -> dict[str, Any]:
    """Create a test case in QMetry.
    
    Args:
        project_key: QMetry project key
        summary: Test case title
        description: Optional description
        
    Returns:
        Dictionary with testCaseKey and metadata
        
    Raises:
        ValueError: If validation fails
        ConnectionError: If API unreachable
    """
    # Implementation
```

#### Commit Messages

Follow conventional commits:
- `feat: Add bulk import tool`
- `fix: Handle Confluence 429 rate limit`
- `docs: Update API reference`
- `test: Add integration tests for QMetry`
- `refactor: Extract HTTP client retry logic`

Example:
```bash
git commit -m "feat: Add update_test_case tool

- Implements PATCH /v2/testcases/{id}
- Validates input schema before API call
- Adds 2 unit tests
- Fixes #123"
```

### Testing

#### Running Tests

```bash
# Unit tests (mocked, fast)
pytest tests/ -v

# Specific test file
pytest tests/test_qmetry_client.py -v

# With coverage
pytest tests/ --cov=src/mcp_server_qmetry --cov-report=html
# Open htmlcov/index.html in browser
```

#### Writing Tests

1. **Unit tests** go in `tests/test_*.py`
2. Use `conftest.py` fixtures for mocking
3. Use `AsyncMock` from `unittest.mock` for async functions
4. Always test both success and error cases

Example:
```python
@pytest.mark.asyncio
async def test_create_test_case_success(qmetry_tools):
    """Test successful test case creation."""
    result = await qmetry_tools.create_test_case(
        projectKey="DEMO",
        summary="Test case"
    )
    
    assert result["testCaseKey"] == "DEMO-T123"
    qmetry_client.create_test_case.assert_called_once()


@pytest.mark.asyncio
async def test_create_test_case_missing_summary(qmetry_tools):
    """Test validation error for missing summary."""
    with pytest.raises(ValueError, match="summary"):
        await qmetry_tools.create_test_case(projectKey="DEMO")
```

#### Integration Testing

1. Set up `.env` with real credentials
2. Run: `pytest tests/test_integration.py -v -s`
3. **WARNING**: Creates real objects in QMetry/Confluence
4. Run only on non-production instances

### Adding a New Tool

#### 1. Update HTTP Client

```python
# src/mcp_server_qmetry/qmetry_client.py

async def update_test_case(
    self,
    test_case_key: str,
    **fields: Any
) -> dict[str, Any]:
    """Update an existing test case."""
    url = f"{self.base_url}/api/v2/testcases/{test_case_key}"
    payload = {k: v for k, v in fields.items() if v is not None}
    
    return await self._request(
        method="PATCH",
        url=url,
        json=payload
    )
```

#### 2. Add Tool Handler

```python
# src/mcp_server_qmetry/tools/qmetry_tools.py

async def update_test_case(
    self,
    testCaseKey: str,
    summary: str | None = None,
    description: str | None = None,
    **kwargs: Any
) -> dict[str, Any]:
    """Update test case with validation."""
    if not testCaseKey:
        raise ValueError("testCaseKey is required")
    
    return await self.client.update_test_case(
        testCaseKey,
        summary=summary,
        description=description,
        **kwargs
    )
```

#### 3. Register in MCP Server

```python
# src/mcp_server_qmetry/server.py in _handle_list_tools()

tools.append(Tool(
    name="update_test_case",
    description="Update an existing test case in QMetry",
    inputSchema={
        "type": "object",
        "properties": {
            "testCaseKey": {
                "type": "string",
                "description": "QMetry test case key"
            },
            "summary": {"type": "string", "description": "New summary"},
            "description": {"type": "string", "description": "New description"},
        },
        "required": ["testCaseKey"]
    }
))
```

#### 4. Add Dispatcher

```python
# src/mcp_server_qmetry/server.py in _handle_call_tool()

elif tool_name == "update_test_case":
    result = await self.qmetry_tools.update_test_case(
        testCaseKey=arguments.get("testCaseKey"),
        summary=arguments.get("summary"),
        description=arguments.get("description"),
    )
```

#### 5. Write Tests

```python
# tests/test_tools.py

@pytest.mark.asyncio
async def test_update_test_case_success(qmetry_tools):
    """Test successful test case update."""
    result = await qmetry_tools.update_test_case(
        testCaseKey="DEMO-T123",
        summary="Updated summary"
    )
    
    assert result["testCaseKey"] == "DEMO-T123"


@pytest.mark.asyncio
async def test_update_test_case_integration(qmetry_client):
    """Integration test with real API."""
    # First create a case
    created = await qmetry_client.create_test_case(
        project_key="DEMO",
        summary="Original summary"
    )
    
    # Update it
    updated = await qmetry_client.update_test_case(
        test_case_key=created["testCaseKey"],
        summary="Updated summary"
    )
    
    assert updated["summary"] == "Updated summary"
```

## Code Review Checklist

Before submitting a pull request, ensure:

- [ ] Code follows PEP 8 style
- [ ] All tests pass: `pytest tests/ -v`
- [ ] Coverage maintained >85%: `pytest --cov`
- [ ] Type hints on all functions
- [ ] Docstrings on public methods
- [ ] Error handling for edge cases
- [ ] Commit messages follow conventional commits
- [ ] Updated `ROADMAP.md` or `PROJECT_SUMMARY.md` if needed
- [ ] No hardcoded credentials or secrets

## Pull Request Process

1. **Push your branch**
   ```bash
   git push origin feature/your-feature-name
   ```

2. **Open a PR on GitHub**
   - Title: `feat: Add update_test_case tool`
   - Description:
     ```markdown
     ## What
     Implements the update_test_case tool for QMetry
     
     ## Why
     Allows testers to modify test cases without recreation
     
     ## How
     - Added method to QMetryClient
     - Added tool handler with validation
     - Registered in MCP server
     - Added 3 unit + 1 integration test
     
     Closes #123
     ```

3. **Address code review feedback**
   - Make requested changes
   - Re-run tests
   - Force push: `git push -f origin feature/...`
   - Request re-review

4. **Merge**
   - Maintainer squashes and merges
   - PR automatically closes related issues

## Common Tasks

### Running with Debug Logging

```bash
DEBUG=true mcp-server-qmetry
```

Logs include:
- HTTP requests and responses
- Retry attempts
- Validation errors
- Credential checks (sanitized)

### Debugging a Test

```bash
pytest tests/test_qmetry_client.py::test_create_test_case_success -v -s
# -s: Show print() statements
# -v: Verbose output
```

### Testing Against Real APIs

```bash
# 1. Set up .env with credentials
cat > .env << EOF
QMETRY_API_TOKEN=...
CONFLUENCE_API_TOKEN=...
EOF

# 2. Run integration tests
pytest tests/test_integration.py::test_create_test_case_live -v -s

# 3. Check results in QMetry/Confluence UI
```

### Updating Dependencies

```bash
# Add new dependency
pip install new-package
pip freeze | grep new-package > /tmp/version.txt
# Add to pyproject.toml

# Test installation
pip install -e .
pytest tests/ -v

# Commit
git add pyproject.toml
git commit -m "chore: Add new-package 1.2.3"
```

## Project Structure Conventions

```
src/mcp_server_qmetry/
├── __init__.py              # Export main()
├── __main__.py              # CLI entry
├── config.py                # Settings only
├── server.py                # MCP protocol only
├── qmetry_client.py         # API communication only
├── confluence_client.py
└── tools/
    └── qmetry_tools.py      # Business logic + validation

tests/
├── conftest.py              # Fixtures
├── test_*.py                # One per module
└── test_integration.py      # Real APIs
```

**Rule**: Each file has a single responsibility. No cross-imports except server.py.

## Documentation Guidelines

- Update `README.md` for user-facing changes
- Update `API_REFERENCE.md` for new tools
- Update `ROADMAP.md` for project status
- Add docstrings to all public functions
- Include examples in docstrings

## Release Process

1. Update version in `pyproject.toml`
2. Update `ROADMAP.md` with release notes
3. Commit: `git commit -m "chore: Release v0.2.0"`
4. Tag: `git tag v0.2.0`
5. Push: `git push origin && git push origin v0.2.0`
6. GitHub Actions publishes to PyPI

## Questions?

- Check existing issues/PRs on GitHub
- Open a discussion on GitHub
- Email maintainers

## License

By contributing, you agree that your contributions will be licensed under the same license as the project.

Thank you for contributing! 🎉
