"""
Integration tests for QMetry and Confluence APIs.

These tests use real APIs and require valid credentials in .env file.
They will create actual test cases, executions, and Confluence pages.

Run with:
    pytest tests/test_integration.py -v -s

DO NOT RUN in production environments.
"""

import os
import pytest
import asyncio
from datetime import datetime, timedelta
from pathlib import Path

from mcp_server_qmetry.config import Settings
from mcp_server_qmetry.qmetry_client import QMetryClient
from mcp_server_qmetry.confluence_client import ConfluenceClient
from mcp_server_qmetry.tools.qmetry_tools import QMetryTools
from mcp_server_qmetry.tools.confluence_tools import ConfluenceTools


# Skip all integration tests if credentials are not configured
pytestmark = pytest.mark.skipif(
    not (os.getenv("QMETRY_API_TOKEN") and os.getenv("CONFLUENCE_API_TOKEN")),
    reason="Integration tests require QMETRY_API_TOKEN and CONFLUENCE_API_TOKEN"
)


@pytest.fixture
async def qmetry_client():
    """Real QMetry client with live credentials."""
    settings = Settings()
    client = QMetryClient(settings.qmetry_api_token, settings.qmetry_base_url)
    yield client
    # Cleanup would go here if needed


@pytest.fixture
async def confluence_client():
    """Real Confluence client with live credentials."""
    settings = Settings()
    client = ConfluenceClient(
        settings.confluence_user_email,
        settings.confluence_api_token,
        settings.confluence_base_url
    )
    yield client


@pytest.fixture
async def qmetry_tools():
    """QMetry tools handler."""
    settings = Settings()
    qmetry_client = QMetryClient(settings.qmetry_api_token, settings.qmetry_base_url)
    tools = QMetryTools(qmetry_client)
    yield tools


@pytest.fixture
async def confluence_tools():
    """Confluence tools handler."""
    settings = Settings()
    confluence_client = ConfluenceClient(
        settings.confluence_user_email,
        settings.confluence_api_token,
        settings.confluence_base_url
    )
    tools = ConfluenceTools(confluence_client)
    yield tools


# ============================================================================
# QMetry Integration Tests
# ============================================================================

@pytest.mark.asyncio
async def test_qmetry_authentication(qmetry_client):
    """Verify QMetry API authentication works."""
    # This is a minimal test - just call an API endpoint
    # If auth fails, an exception will be raised
    try:
        result = await qmetry_client.search_tests("*")  # wildcard search
        assert result is not None, "Search should return results or empty list"
        print(f"✓ QMetry authentication successful. Found {len(result)} tests.")
    except Exception as e:
        pytest.fail(f"QMetry authentication failed: {e}")


@pytest.mark.asyncio
async def test_create_test_case_live(qmetry_tools):
    """Create a test case in QMetry via tools interface."""
    test_case_data = {
        "projectKey": "DEMO",
        "summary": f"Integration Test - {datetime.now().isoformat()}",
        "description": "Automated test case created by MCP server integration test",
        "testSteps": [
            {
                "step": "Step 1: Navigate to application",
                "expectedResult": "Application loads successfully"
            },
            {
                "step": "Step 2: Perform action",
                "expectedResult": "Action completes without error"
            }
        ]
    }
    
    try:
        result = await qmetry_tools.create_test_case(**test_case_data)
        
        assert result is not None, "create_test_case should return result"
        assert "testCaseKey" in result or "id" in result or "key" in result, \
            f"Result should contain test case ID: {result}"
        
        test_case_key = result.get("testCaseKey") or result.get("key") or result.get("id")
        print(f"✓ Created test case: {test_case_key}")
        
        # Store for later tests
        return test_case_key
        
    except ValueError as e:
        pytest.fail(f"Validation error creating test case: {e}")
    except Exception as e:
        pytest.fail(f"Failed to create test case: {e}")


@pytest.mark.asyncio
async def test_log_execution_live(qmetry_client):
    """Log a test execution in QMetry."""
    # First, get a test case to execute
    try:
        tests = await qmetry_client.search_tests("*")
        if not tests:
            pytest.skip("No test cases in QMetry to execute")
        
        test_case_key = tests[0].get("key") or tests[0].get("testCaseKey")
        
        execution_data = {
            "testCaseKey": test_case_key,
            "status": "PASS",
            "executedBy": "integration_test@automated",
            "executionNotes": f"Integration test execution at {datetime.now().isoformat()}"
        }
        
        result = await qmetry_client.log_execution(**execution_data)
        
        assert result is not None, "log_execution should return result"
        print(f"✓ Logged execution for {test_case_key}: PASS")
        
    except Exception as e:
        pytest.fail(f"Failed to log execution: {e}")


@pytest.mark.asyncio
async def test_search_tests_live(qmetry_tools):
    """Search for test cases in QMetry."""
    try:
        result = await qmetry_tools.search_tests(query="test", projectKey="DEMO")
        
        assert isinstance(result, list), f"search_tests should return list, got {type(result)}"
        print(f"✓ Found {len(result)} test cases")
        
    except Exception as e:
        pytest.fail(f"Failed to search tests: {e}")


# ============================================================================
# Confluence Integration Tests
# ============================================================================

@pytest.mark.asyncio
async def test_confluence_authentication(confluence_client):
    """Verify Confluence API authentication works."""
    try:
        result = await confluence_client.search(query="space")
        assert result is not None, "Search should return results"
        print(f"✓ Confluence authentication successful.")
    except Exception as e:
        pytest.fail(f"Confluence authentication failed: {e}")


@pytest.mark.asyncio
async def test_create_confluence_page_live(confluence_tools):
    """Create a page in Confluence via tools interface."""
    page_data = {
        "title": f"MCP Test Page - {datetime.now().isoformat()}",
        "spaceKey": "QA",
        "body": f"<h1>Test Page</h1><p>Created by MCP integration test at {datetime.now().isoformat()}</p>"
    }
    
    try:
        result = await confluence_tools.create_confluence_page(**page_data)
        
        assert result is not None, "create_confluence_page should return result"
        assert "id" in result or "key" in result, f"Result should contain page ID: {result}"
        
        page_id = result.get("id") or result.get("key")
        print(f"✓ Created Confluence page: {page_id}")
        
        return page_id
        
    except ValueError as e:
        pytest.fail(f"Validation error creating page: {e}")
    except Exception as e:
        pytest.fail(f"Failed to create Confluence page: {e}")


@pytest.mark.asyncio
async def test_search_confluence_live(confluence_tools):
    """Search for pages in Confluence."""
    try:
        result = await confluence_tools.search_confluence(query="test", limit=5)
        
        assert isinstance(result, list), f"search_confluence should return list, got {type(result)}"
        print(f"✓ Found {len(result)} Confluence pages")
        
    except Exception as e:
        pytest.fail(f"Failed to search Confluence: {e}")


# ============================================================================
# End-to-End Workflow Tests
# ============================================================================

@pytest.mark.asyncio
async def test_workflow_create_execute_report(qmetry_tools, confluence_tools):
    """
    Complete workflow:
    1. Create test case in QMetry
    2. Log execution
    3. Generate report
    4. Publish to Confluence
    """
    try:
        # Step 1: Create test case
        print("\n[Step 1] Creating test case...")
        test_case_data = {
            "projectKey": "DEMO",
            "summary": f"E2E Workflow Test - {datetime.now().isoformat()}",
            "description": "End-to-end test created by integration test",
        }
        test_result = await qmetry_tools.create_test_case(**test_case_data)
        test_case_key = test_result.get("testCaseKey") or test_result.get("key")
        print(f"  ✓ Created: {test_case_key}")
        
        # Step 2: Generate report (MVP - just returns structure)
        print("[Step 2] Generating test report...")
        report = await qmetry_tools.generate_test_report(
            projectKey="DEMO",
            includePassedTests=True
        )
        print(f"  ✓ Generated report with {len(report.get('metrics', {}))} metrics")
        
        # Step 3: Create Confluence page with report
        print("[Step 3] Publishing report to Confluence...")
        page_data = {
            "title": f"Test Execution Report - {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "spaceKey": "QA",
            "body": f"<h1>Test Report</h1><p>Test case: {test_case_key}</p><pre>{str(report)}</pre>"
        }
        page_result = await confluence_tools.create_confluence_page(**page_data)
        page_id = page_result.get("id")
        print(f"  ✓ Published to page: {page_id}")
        
        print("\n✓ Complete workflow executed successfully")
        
    except Exception as e:
        pytest.fail(f"Workflow failed: {e}")


@pytest.mark.asyncio
async def test_error_handling_invalid_project(qmetry_tools):
    """Test error handling with invalid project key."""
    try:
        await qmetry_tools.create_test_case(
            projectKey="INVALID_PROJECT_KEY_XYZ",
            summary="This should fail"
        )
        pytest.fail("Should have raised an exception for invalid project")
    except Exception as e:
        print(f"✓ Correctly handled error: {e}")


@pytest.mark.asyncio
async def test_error_handling_invalid_status(qmetry_tools):
    """Test error handling with invalid execution status."""
    try:
        await qmetry_tools.log_execution(
            testCaseKey="TEST-1",
            status="INVALID_STATUS"
        )
        pytest.fail("Should have raised validation error")
    except ValueError as e:
        print(f"✓ Correctly handled validation error: {e}")


# ============================================================================
# Performance & Stress Tests
# ============================================================================

@pytest.mark.asyncio
async def test_bulk_search_performance(qmetry_client):
    """Test search performance with multiple queries."""
    import time
    
    queries = ["login", "user", "test", "validation", "error"]
    
    try:
        start = time.time()
        
        tasks = [qmetry_client.search_tests(q) for q in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        elapsed = time.time() - start
        
        # Check for errors
        errors = [r for r in results if isinstance(r, Exception)]
        if errors:
            print(f"⚠ {len(errors)} requests failed:")
            for e in errors:
                print(f"  - {e}")
        
        print(f"✓ Completed {len(queries)} searches in {elapsed:.2f}s")
        
    except Exception as e:
        pytest.fail(f"Bulk search failed: {e}")


# ============================================================================
# Test Markers
# ============================================================================

# Use these markers to run subsets of tests:
# pytest -m "integration and qmetry" tests/test_integration.py
# pytest -m "integration and workflow" tests/test_integration.py

def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test (requires real APIs)"
    )
    config.addinivalue_line(
        "markers", "qmetry: QMetry-specific integration tests"
    )
    config.addinivalue_line(
        "markers", "confluence: Confluence-specific integration tests"
    )
    config.addinivalue_line(
        "markers", "workflow: End-to-end workflow tests"
    )
