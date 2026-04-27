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


# ==================== Auto-Create Tests ====================


@pytest.mark.asyncio
async def test_generate_tests_auto_create_success():
    """Test generate_tests_from_confluence with auto_create=true, all succeed."""
    tools = ConfluenceTools()
    
    from unittest.mock import AsyncMock
    from mcp_server_qmetry.requirement_parser import Requirement
    from mcp_server_qmetry.test_case_generator import TestCase, TestStep
    
    # Mock the page fetch
    tools.client.get_page = AsyncMock(
        return_value={
            "id": "12345",
            "title": "Requirements Page",
            "body": {
                "storage": {
                    "value": "<p>REQ-1: User login</p><p>REQ-2: User logout</p>"
                }
            },
        }
    )
    
    # Mock parser
    mock_reqs = [
        Requirement(
            id="REQ-1",
            title="User login",
            description="Login functionality",
            acceptance_criteria=["Credentials validated"],
            priority_hint="P1",
        ),
        Requirement(
            id="REQ-2",
            title="User logout",
            description="Logout functionality",
            acceptance_criteria=["Session cleared"],
            priority_hint="P2",
        ),
    ]
    tools.parser.parse_structured_format = AsyncMock(return_value=mock_reqs)
    
    # Mock generator
    mock_test_cases = [
        TestCase(
            title="Test user login",
            description="Verify login flow",
            priority="P1",
            steps=[
                TestStep(1, "Enter credentials", "User logged in"),
            ],
            source_requirement_ids=["REQ-1"],
        ),
        TestCase(
            title="Test user logout",
            description="Verify logout flow",
            priority="P2",
            steps=[
                TestStep(1, "Click logout", "User logged out"),
            ],
            source_requirement_ids=["REQ-2"],
        ),
    ]
    tools.generator.generate_test_cases = AsyncMock(return_value=mock_test_cases)
    tools.generator.assign_priority = AsyncMock(side_effect=["P1", "P2"])
    
    # Mock batch creation - all succeed
    tools.qmetry_tools.client.create_test_cases_batch = AsyncMock(
        return_value={
            "created_ids": ["QTM-T1", "QTM-T2"],
            "created_count": 2,
            "failed_count": 0,
            "errors": [],
        }
    )
    
    args = {
        "confluence_page_id": "12345",
        "project_key": "DEMO",
        "auto_create": True,
        "combine_threshold": 3,
    }
    
    result = await tools.generate_tests_from_confluence(args)
    
    assert result["status"] == "success"
    assert result["requirements_found"] == 2
    assert result["test_cases_generated"] == 2
    assert result["preview"] is False
    assert result["qmetry_created"] == 2
    assert len(result["test_cases"]) == 2
    
    # Verify batch creation was called
    tools.qmetry_tools.client.create_test_cases_batch.assert_called_once()
    call_args = tools.qmetry_tools.client.create_test_cases_batch.call_args[0][0]
    assert len(call_args) == 2  # 2 test cases in batch
    assert call_args[0]["projectKey"] == "DEMO"
    assert call_args[0]["summary"] == "Test user login"


@pytest.mark.asyncio
async def test_generate_tests_auto_create_partial_failure():
    """Test auto_create with some test cases failing to create."""
    tools = ConfluenceTools()
    
    from unittest.mock import AsyncMock
    from mcp_server_qmetry.requirement_parser import Requirement
    from mcp_server_qmetry.test_case_generator import TestCase, TestStep
    
    # Mock page fetch
    tools.client.get_page = AsyncMock(
        return_value={
            "id": "12345",
            "title": "Requirements",
            "body": {"storage": {"value": "<p>REQ-1: Feature A</p>"}},
        }
    )
    
    # Mock parser
    tools.parser.parse_structured_format = AsyncMock(
        return_value=[
            Requirement(
                id="REQ-1",
                title="Feature A",
                description="Test feature A",
                acceptance_criteria=["Works"],
                priority_hint="P1",
            )
        ]
    )
    
    # Mock generator - returns 3 test cases
    mock_test_cases = [
        TestCase(
            title=f"Test case {i}",
            description=f"Description {i}",
            priority="P1",
            steps=[TestStep(1, "Step", "Result")],
            source_requirement_ids=["REQ-1"],
        )
        for i in range(1, 4)
    ]
    tools.generator.generate_test_cases = AsyncMock(return_value=mock_test_cases)
    tools.generator.assign_priority = AsyncMock(return_value="P1")
    
    # Mock batch creation - 2 succeed, 1 fails
    tools.qmetry_tools.client.create_test_cases_batch = AsyncMock(
        return_value={
            "created_ids": ["QTM-T1", "QTM-T2"],
            "created_count": 2,
            "failed_count": 1,
            "errors": [
                {
                    "index": 2,
                    "summary": "Test case 3",
                    "error": "HTTP 400: Validation failed",
                }
            ],
        }
    )
    
    args = {
        "confluence_page_id": "12345",
        "project_key": "DEMO",
        "auto_create": True,
    }
    
    result = await tools.generate_tests_from_confluence(args)
    
    assert result["status"] == "success"
    assert result["test_cases_generated"] == 3
    assert result["qmetry_created"] == 2  # Only 2 succeeded
    assert result["preview"] is False


@pytest.mark.asyncio
async def test_generate_tests_auto_create_network_error():
    """Test auto_create with network error during batch creation."""
    tools = ConfluenceTools()
    
    from unittest.mock import AsyncMock
    from mcp_server_qmetry.requirement_parser import Requirement
    from mcp_server_qmetry.test_case_generator import TestCase, TestStep
    
    # Mock page fetch
    tools.client.get_page = AsyncMock(
        return_value={
            "id": "12345",
            "title": "Requirements",
            "body": {"storage": {"value": "<p>REQ-1: Feature</p>"}},
        }
    )
    
    # Mock parser
    tools.parser.parse_structured_format = AsyncMock(
        return_value=[
            Requirement(
                id="REQ-1",
                title="Feature",
                description="Test",
                acceptance_criteria=["Works"],
                priority_hint="P1",
            )
        ]
    )
    
    # Mock generator
    tools.generator.generate_test_cases = AsyncMock(
        return_value=[
            TestCase(
                title="Test case",
                description="Description",
                priority="P1",
                steps=[TestStep(1, "Step", "Result")],
                source_requirement_ids=["REQ-1"],
            )
        ]
    )
    tools.generator.assign_priority = AsyncMock(return_value="P1")
    
    # Mock batch creation - network error
    tools.qmetry_tools.client.create_test_cases_batch = AsyncMock(
        side_effect=Exception("Connection timeout")
    )
    
    args = {
        "confluence_page_id": "12345",
        "project_key": "DEMO",
        "auto_create": True,
    }
    
    # Network error should be raised (not caught)
    with pytest.raises(Exception, match="Connection timeout"):
        await tools.generate_tests_from_confluence(args)


@pytest.mark.asyncio
async def test_generate_tests_auto_create_false_default():
    """Test that auto_create defaults to false (preview mode)."""
    tools = ConfluenceTools()
    
    from unittest.mock import AsyncMock
    from mcp_server_qmetry.requirement_parser import Requirement
    from mcp_server_qmetry.test_case_generator import TestCase, TestStep
    
    # Mock page fetch
    tools.client.get_page = AsyncMock(
        return_value={
            "id": "12345",
            "title": "Requirements",
            "body": {"storage": {"value": "<p>REQ-1: Feature</p>"}},
        }
    )
    
    # Mock parser
    tools.parser.parse_structured_format = AsyncMock(
        return_value=[
            Requirement(
                id="REQ-1",
                title="Feature",
                description="Test",
                acceptance_criteria=["Works"],
                priority_hint="P1",
            )
        ]
    )
    
    # Mock generator
    tools.generator.generate_test_cases = AsyncMock(
        return_value=[
            TestCase(
                title="Test case",
                description="Description",
                priority="P1",
                steps=[TestStep(1, "Step", "Result")],
                source_requirement_ids=["REQ-1"],
            )
        ]
    )
    tools.generator.assign_priority = AsyncMock(return_value="P1")
    
    # Mock batch creation - should NOT be called
    tools.qmetry_tools.client.create_test_cases_batch = AsyncMock()
    
    # Don't specify auto_create - should default to False
    args = {
        "confluence_page_id": "12345",
        "project_key": "DEMO",
    }
    
    result = await tools.generate_tests_from_confluence(args)
    
    assert result["status"] == "success"
    assert result["preview"] is True
    assert result["qmetry_created"] is None  # Not created
    
    # Batch creation should NOT have been called
    tools.qmetry_tools.client.create_test_cases_batch.assert_not_called()


@pytest.mark.asyncio
async def test_generate_tests_auto_create_with_confluence_link():
    """Test that auto_create includes confluence_link in payloads."""
    tools = ConfluenceTools()
    
    from unittest.mock import AsyncMock
    from mcp_server_qmetry.requirement_parser import Requirement
    from mcp_server_qmetry.test_case_generator import TestCase, TestStep
    
    # Mock page fetch with confluence URL construction
    tools.client.get_page = AsyncMock(
        return_value={
            "id": "12345",
            "title": "Requirements",
            "body": {"storage": {"value": "<p>REQ-1: Feature</p>"}},
        }
    )
    
    # Mock parser
    tools.parser.parse_structured_format = AsyncMock(
        return_value=[
            Requirement(
                id="REQ-1",
                title="Feature",
                description="Test",
                acceptance_criteria=["Works"],
                priority_hint="P1",
            )
        ]
    )
    
    # Mock generator
    tools.generator.generate_test_cases = AsyncMock(
        return_value=[
            TestCase(
                title="Test case",
                description="Description",
                priority="P1",
                steps=[TestStep(1, "Step", "Result")],
                source_requirement_ids=["REQ-1"],
            )
        ]
    )
    tools.generator.assign_priority = AsyncMock(return_value="P1")
    
    # Mock batch creation
    tools.qmetry_tools.client.create_test_cases_batch = AsyncMock(
        return_value={
            "created_ids": ["QTM-T1"],
            "created_count": 1,
            "failed_count": 0,
            "errors": [],
        }
    )
    
    args = {
        "confluence_page_id": "12345",
        "project_key": "DEMO",
        "auto_create": True,
    }
    
    result = await tools.generate_tests_from_confluence(args)
    
    assert result["status"] == "success"
    assert result["qmetry_created"] == 1
    
    # Verify confluence_link is in the payload
    call_args = tools.qmetry_tools.client.create_test_cases_batch.call_args[0][0]
    assert len(call_args) == 1
    payload = call_args[0]
    assert "confluence_link" in payload
    assert "12345" in payload["confluence_link"]
    assert "source_page_id" in payload
    assert payload["source_page_id"] == "12345"
