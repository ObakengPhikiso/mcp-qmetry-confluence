"""Unit tests for tool handlers."""

import pytest

from mcp_server_qmetry.tools.qmetry_tools import QMetryTools
from mcp_server_qmetry.tools.confluence_tools import ConfluenceTools


@pytest.mark.asyncio
async def test_qmetry_tools_create_test_case():
    """Test QMetry create_test_case tool."""
    tools = QMetryTools()

    # Mock the client
    from unittest.mock import AsyncMock

    tools.client.create_test_case = AsyncMock(
        return_value={"id": "QTM-T1", "key": "QTM-T1", "summary": "Login Test"}
    )

    args = {
        "projectKey": "DEMO",
        "summary": "Login Test",
        "description": "Test user login",
        "testSteps": [{"step": "Click login", "expectedResult": "Form displayed"}],
    }

    result = await tools.create_test_case(args)
    assert result["key"] == "QTM-T1"


@pytest.mark.asyncio
async def test_qmetry_tools_missing_required_field():
    """Test that missing required field raises error."""
    tools = QMetryTools()

    with pytest.raises(ValueError, match="projectKey is required"):
        await tools.create_test_case({"summary": "Test"})


@pytest.mark.asyncio
async def test_qmetry_tools_log_execution():
    """Test QMetry log_execution tool."""
    tools = QMetryTools()

    from unittest.mock import AsyncMock

    tools.client.log_execution = AsyncMock(
        return_value={"executionId": "123", "status": "PASS"}
    )

    args = {
        "testCaseKey": "QTM-T1",
        "status": "PASS",
        "executionNotes": "All assertions passed",
    }

    result = await tools.log_execution(args)
    assert result["status"] == "PASS"


@pytest.mark.asyncio
async def test_qmetry_tools_invalid_status():
    """Test that invalid status raises error."""
    tools = QMetryTools()

    with pytest.raises(ValueError, match="status must be PASS, FAIL, or SKIP"):
        await tools.log_execution({"testCaseKey": "QTM-T1", "status": "INVALID"})


@pytest.mark.asyncio
async def test_confluence_tools_create_page():
    """Test Confluence create_page tool."""
    tools = ConfluenceTools()

    from unittest.mock import AsyncMock

    tools.client.create_page = AsyncMock(
        return_value={"id": "12345", "title": "Test Report", "type": "page"}
    )

    args = {
        "title": "Test Report",
        "spaceKey": "QA",
        "content": "<p>Test execution report</p>",
    }

    result = await tools.create_confluence_page(args)
    assert result["id"] == "12345"


@pytest.mark.asyncio
async def test_confluence_tools_missing_required_field():
    """Test that missing required field raises error."""
    tools = ConfluenceTools()

    with pytest.raises(ValueError, match="title is required"):
        await tools.create_confluence_page({"spaceKey": "QA", "content": "text"})


@pytest.mark.asyncio
async def test_generate_tests_from_confluence_missing_required_field():
    """Test that missing confluence_page_id raises error."""
    tools = ConfluenceTools()

    with pytest.raises(ValueError, match="confluence_page_id is required"):
        await tools.generate_tests_from_confluence({"project_key": "DEMO"})


@pytest.mark.asyncio
async def test_generate_tests_from_confluence_missing_project():
    """Test that missing project_key raises error."""
    tools = ConfluenceTools()

    with pytest.raises(ValueError, match="project_key is required"):
        await tools.generate_tests_from_confluence({"confluence_page_id": "12345"})


@pytest.mark.asyncio
async def test_generate_tests_from_confluence_preview_mode():
    """Test generate_tests_from_confluence in preview mode (auto_create=false)."""
    tools = ConfluenceTools()

    from unittest.mock import AsyncMock

    # Mock the page fetch
    tools.client.get_page = AsyncMock(
        return_value={
            "id": "12345",
            "title": "Requirements Page",
            "body": {
                "storage": {
                    "value": "<p>Requirement 1: User should be able to login</p><p>Requirement 2: User should be able to logout</p>"
                }
            },
        }
    )

    # Mock the parser
    from mcp_server_qmetry.requirement_parser import Requirement

    mock_reqs = [
        Requirement(
            id="REQ-1",
            title="User should be able to login",
            description="Login functionality",
            acceptance_criteria=["Form displays", "Credentials validated"],
            priority_hint="P1",
        ),
        Requirement(
            id="REQ-2",
            title="User should be able to logout",
            description="Logout functionality",
            acceptance_criteria=["Logout button visible"],
            priority_hint="P2",
        ),
    ]
    tools.parser.parse_structured_format = AsyncMock(return_value=mock_reqs)

    # Mock the generator
    from mcp_server_qmetry.test_case_generator import TestCase, TestStep

    mock_test_cases = [
        TestCase(
            title="User login test",
            description="Test user login flow",
            priority="P1",
            steps=[
                TestStep(1, "Navigate to login", "Login form displayed"),
                TestStep(2, "Enter credentials", "Form accepts input"),
            ],
            source_requirement_ids=["REQ-1"],
        )
    ]
    tools.generator.generate_test_cases = AsyncMock(return_value=mock_test_cases)
    tools.generator.assign_priority = AsyncMock(return_value="P1")

    args = {
        "confluence_page_id": "12345",
        "project_key": "DEMO",
        "auto_create": False,
        "combine_threshold": 3,
    }

    result = await tools.generate_tests_from_confluence(args)

    assert result["status"] == "success"
    assert result["requirements_found"] == 2
    assert result["test_cases_generated"] == 1
    assert result["preview"] is True
    assert result["qmetry_created"] is None
    assert len(result["test_cases"]) == 1
    assert result["test_cases"][0]["priority"] == "P1"
