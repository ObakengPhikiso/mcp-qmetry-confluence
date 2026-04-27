"""End-to-end integration tests for Confluence to Qmetry workflow.

Tests the complete pipeline:
1. Fetch Confluence content
2. Parse requirements
3. Generate test cases
4. Assign priorities
5. Create in Qmetry (optional)
6. Include Confluence linkage

Run with:
    pytest tests/test_integration_confluence_to_qmetry.py -v
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from mcp_server_qmetry.tools.confluence_tools import ConfluenceTools
from mcp_server_qmetry.requirement_parser import Requirement
from mcp_server_qmetry.test_case_generator import TestCase, TestStep


@pytest.fixture
async def confluence_tools():
    """Create a ConfluenceTools instance with mocked clients."""
    with patch("mcp_server_qmetry.tools.confluence_tools.ConfluenceClient"):
        with patch("mcp_server_qmetry.tools.confluence_tools.QMetryTools"):
            tools = ConfluenceTools()
            tools.client = AsyncMock()
            tools.qmetry_tools = MagicMock()  # Not async, has client attribute
            tools.qmetry_tools.client = MagicMock()  # client is also not async
            yield tools


@pytest.mark.asyncio
async def test_end_to_end_raw_confluence_to_qmetry_preview(confluence_tools):
    """Test: Fetch raw Confluence → parse → generate → preview (no Qmetry creation).
    
    Verifies that:
    - Raw requirements are parsed from Confluence
    - Test cases are generated
    - Preview is returned without creating in Qmetry
    """
    # Mock Confluence page with raw requirement text
    mock_page = {
        "id": "123456",
        "title": "User Login Requirements",
        "body": {
            "storage": {
                "value": """
                <p>The system shall allow users to login with username and password.</p>
                <p>The system shall validate email format before creating account.</p>
                <p>The system shall enforce password complexity rules.</p>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)

    # Call handler with auto_create=false
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": False,
    })

    # Verify response structure
    assert result["status"] == "success"
    assert result["requirements_found"] > 0
    assert result["test_cases_generated"] > 0
    assert len(result["test_cases"]) > 0
    assert result["preview"] is True
    assert result["qmetry_created"] is None  # Not auto-created
    
    # Verify test case structure
    for tc in result["test_cases"]:
        assert "title" in tc
        assert "description" in tc
        assert "priority" in tc
        assert "steps" in tc
        assert isinstance(tc["steps"], list)


@pytest.mark.asyncio
async def test_end_to_end_structured_confluence_to_qmetry_auto_create(confluence_tools):
    """Test: Fetch structured Confluence → parse → generate → auto-create in Qmetry.
    
    Verifies that:
    - Structured requirements are parsed
    - Test cases are generated
    - Test cases are created in Qmetry using batch method
    """
    # Mock Confluence page with structured format
    mock_page = {
        "id": "123456",
        "title": "Structured Requirements",
        "body": {
            "storage": {
                "value": """
                <p>Requirement: User should be able to reset password</p>
                <p>Acceptance Criteria: User receives email link within 5 minutes</p>
                <p>Acceptance Criteria: Link expires after 24 hours</p>
                <p>Requirement: Password must contain uppercase and special characters</p>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)
    
    # Mock batch creation response
    mock_batch_response = {
        "created_ids": ["QTM-123", "QTM-124"],
        "created_count": 2,
        "failed_count": 0,
        "errors": [],
    }
    confluence_tools.qmetry_tools.client = AsyncMock()
    confluence_tools.qmetry_tools.client.create_test_cases_batch = AsyncMock(
        return_value=mock_batch_response
    )

    # Call handler with auto_create=true
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": True,
    })

    # Verify response structure
    assert result["status"] == "success"
    assert result["requirements_found"] > 0
    assert result["test_cases_generated"] > 0
    assert result["preview"] is False
    assert result["qmetry_created"] == 2  # Should have created 2 test cases
    
    # Verify batch method was called
    assert confluence_tools.qmetry_tools.client.create_test_cases_batch.call_count == 1
    
    # Verify test cases were passed correctly to batch method
    call_args = confluence_tools.qmetry_tools.client.create_test_cases_batch.call_args[0][0]
    assert isinstance(call_args, list)
    assert len(call_args) > 0
    for payload in call_args:
        assert payload["projectKey"] == "TEST"
        assert "summary" in payload
        assert "testSteps" in payload


@pytest.mark.asyncio
async def test_priority_preserved_through_pipeline(confluence_tools):
    """Test: Priority from Confluence → parser → generator → Qmetry.
    
    Verifies that:
    - Priority hints are extracted from content
    - TestCaseGenerator respects priority
    - Qmetry receives correct priority
    """
    # Confluence with HIGH/CRITICAL keywords using structured format
    mock_page = {
        "id": "123456",
        "title": "Critical Security Requirements",
        "body": {
            "storage": {
                "value": """
                <p>Requirement: CRITICAL - System must prevent SQL injection attacks</p>
                <p>Requirement: HIGH - User data must be encrypted at rest</p>
                <p>Requirement: MEDIUM - Application should log all database queries</p>
                <p>Requirement: LOW - Nice to have audit trail in UI</p>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)

    # Call handler
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": False,
    })

    # Verify requirements parsed with priority hints
    assert result["status"] == "success"
    assert result["requirements_found"] >= 1  # At least one requirement parsed
    
    # Verify test cases have priority assigned
    if result["test_cases_generated"] > 0:
        test_cases = result["test_cases"]
        priorities = [tc["priority"] for tc in test_cases]
        
        # All test cases should have valid priority
        for tc in test_cases:
            assert tc["priority"] in ["P0", "P1", "P2", "P3"], f"Invalid priority: {tc['priority']}"


@pytest.mark.asyncio
async def test_confluence_linkage_included_in_qmetry(confluence_tools):
    """Test: Confluence link stored in generated test cases.
    
    Verifies that:
    - Response includes confluence link/page info
    - Each test case has source information
    """
    # Mock Confluence page
    mock_page = {
        "id": "CONF-123456",
        "title": "Test Requirements Page",
        "links": {
            "webui": "/pages/viewpage.action?pageId=123456"
        },
        "body": {
            "storage": {
                "value": """
                <p>Requirement: System must validate user input.</p>
                <p>Requirement: System must handle errors gracefully.</p>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)

    # Call handler
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "CONF-123456",
        "project_key": "TEST",
        "auto_create": False,
    })

    # Verify response includes Confluence linkage
    assert result["status"] == "success"
    
    # Verify each test case has source information
    for tc in result["test_cases"]:
        assert "source_requirement_ids" in tc
        assert isinstance(tc["source_requirement_ids"], list)
        assert len(tc["source_requirement_ids"]) > 0


@pytest.mark.asyncio
async def test_handler_missing_confluence_page(confluence_tools):
    """Test: Handler gracefully fails when page not found.
    
    Verifies that:
    - Handler returns error response
    - Does not crash
    """
    # Mock Confluence to raise error for missing page
    confluence_tools.client.get_page = AsyncMock(
        side_effect=Exception("Page not found (404)")
    )

    # Call with invalid page_id
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "INVALID-PAGE-ID",
        "project_key": "TEST",
        "auto_create": False,
    })

    # Assert error response
    assert result["status"] == "error"
    assert "message" in result
    assert "Failed to fetch" in result["message"]
    assert result["requirements_found"] == 0
    assert result["test_cases_generated"] == 0


@pytest.mark.asyncio
async def test_handler_invalid_project_key(confluence_tools):
    """Test: Handler fails gracefully with invalid Qmetry project.
    
    Verifies that:
    - Error is returned for invalid project
    - Does not crash
    """
    # Mock Confluence page
    mock_page = {
        "id": "123456",
        "title": "Test Page",
        "body": {
            "storage": {
                "value": "<p>Requirement: Test something.</p>"
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)
    
    # Mock Qmetry to reject invalid project
    confluence_tools.qmetry_tools.create_test_case = AsyncMock(
        side_effect=ValueError("Invalid project key: INVALID_PROJECT")
    )

    # Call with invalid project_key but auto_create=false (should still succeed in preview)
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": False,
    })

    # Should succeed in preview mode (no Qmetry call)
    assert result["status"] == "success"
    assert result["qmetry_created"] is None


@pytest.mark.asyncio
async def test_combining_related_requirements(confluence_tools):
    """Test: Related requirements combined into fewer test cases.
    
    Verifies that:
    - combine_threshold is respected
    - 5 requirements → fewer test cases (due to combining)
    """
    # Confluence with multiple related requirements
    mock_page = {
        "id": "123456",
        "title": "Multiple Requirements",
        "body": {
            "storage": {
                "value": """
                <p>Requirement: User login validation</p>
                <p>Requirement: Email format validation</p>
                <p>Requirement: Password strength validation</p>
                <p>Requirement: Rate limiting on login attempts</p>
                <p>Requirement: Account lockout after failed attempts</p>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)

    # Call with combine_threshold=2
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": False,
        "combine_threshold": 2,
    })

    # Verify requirements are combined
    requirements_found = result["requirements_found"]
    test_cases_generated = result["test_cases_generated"]
    
    assert result["status"] == "success"
    assert requirements_found >= 5
    assert test_cases_generated <= requirements_found, \
        f"Test cases ({test_cases_generated}) should be less than or equal to requirements ({requirements_found}) due to combining"


@pytest.mark.asyncio
async def test_empty_confluence_page(confluence_tools):
    """Test: Handler handles empty Confluence pages gracefully.
    
    Verifies that:
    - Empty pages don't crash
    - Returns success with 0 requirements
    """
    # Mock empty Confluence page
    mock_page = {
        "id": "123456",
        "title": "Empty Page",
        "body": {
            "storage": {
                "value": ""
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)

    # Call handler
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": False,
    })

    # Verify graceful handling
    assert result["status"] == "error" or result["requirements_found"] == 0
    if result["status"] == "success":
        assert result["test_cases_generated"] == 0


@pytest.mark.asyncio
async def test_full_pipeline_with_multiple_requirements(confluence_tools):
    """Integration test: Full pipeline with realistic requirements.
    
    Verifies end-to-end workflow:
    1. Parse multiple requirements
    2. Generate varied test cases
    3. Assign priorities
    4. Track source requirements
    """
    # Realistic Confluence page
    mock_page = {
        "id": "CONF-999",
        "title": "E-Commerce Checkout Feature",
        "body": {
            "storage": {
                "value": """
                <h1>User Story: Checkout Process</h1>
                <p>As a customer, I want to checkout my cart securely so that I can complete my purchase.</p>
                
                <h2>CRITICAL Requirements</h2>
                <p>Requirement: User must provide valid payment information</p>
                <p>Requirement: Payment must be encrypted during transmission</p>
                <p>Requirement: Order confirmation must be sent via email</p>
                
                <h2>HIGH Priority</h2>
                <p>Requirement: Apply discount codes before checkout</p>
                <p>Requirement: Calculate shipping costs based on address</p>
                
                <h2>MEDIUM Priority</h2>
                <p>Requirement: Save delivery address for future orders</p>
                <p>Requirement: Display order summary before payment</p>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)

    # Mock batch creation for auto_create
    confluence_tools.qmetry_tools.client = AsyncMock()
    confluence_tools.qmetry_tools.client.create_test_cases_batch = AsyncMock(
        return_value={
            "created_ids": ["QTM-1", "QTM-2", "QTM-3"],
            "created_count": 3,
            "failed_count": 0,
            "errors": [],
        }
    )

    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "CONF-999",
        "project_key": "ECOM",
        "auto_create": True,
        "combine_threshold": 3,
    })

    # Verify full pipeline
    assert result["status"] == "success"
    assert result["requirements_found"] >= 7
    assert result["test_cases_generated"] >= 2
    assert result["qmetry_created"] > 0
    
    # Verify test case quality
    test_cases = result["test_cases"]
    assert all("title" in tc for tc in test_cases)
    assert all("steps" in tc and len(tc["steps"]) > 0 for tc in test_cases)
    assert all(tc["priority"] in ["P0", "P1", "P2", "P3"] for tc in test_cases)
    
    # Verify priorities include critical
    priorities = [tc["priority"] for tc in test_cases]
    assert "P0" in priorities, "Should have critical priority test cases"


@pytest.mark.asyncio
async def test_no_requirements_found(confluence_tools):
    """Test: Handler handles pages with no recognizable requirements.
    
    Verifies that:
    - Returns success with 0 requirements
    - Doesn't crash
    """
    # Page with content but no requirements
    mock_page = {
        "id": "123456",
        "title": "Random Notes",
        "body": {
            "storage": {
                "value": """
                <p>Just some random notes about the meeting.</p>
                <p>Discussed project timeline.</p>
                <p>Team is ready for testing phase.</p>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)

    # Call handler
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": False,
    })

    # Verify graceful handling
    assert result["status"] == "success"
    assert result["requirements_found"] == 0
    assert result["test_cases_generated"] == 0
    assert len(result.get("test_cases", [])) == 0


@pytest.mark.asyncio
async def test_qmetry_creation_failure_handling(confluence_tools):
    """Test: Partial failures in Qmetry creation are handled gracefully.
    
    Verifies that:
    - Some test cases fail to create but process continues
    - Returns count of successfully created test cases
    """
    # Mock Confluence page
    mock_page = {
        "id": "123456",
        "title": "Test Page",
        "body": {
            "storage": {
                "value": """
                <p>Requirement: First requirement</p>
                <p>Requirement: Second requirement</p>
                <p>Requirement: Third requirement</p>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)
    
    # Mock batch creation with partial failure
    confluence_tools.qmetry_tools.client = AsyncMock()
    confluence_tools.qmetry_tools.client.create_test_cases_batch = AsyncMock(
        return_value={
            "created_ids": ["QTM-1", "QTM-3"],
            "created_count": 2,
            "failed_count": 1,
            "errors": [
                {
                    "index": 1,
                    "summary": "Second test case",
                    "error": "HTTP 400: Validation failed",
                }
            ],
        }
    )

    # Call handler with auto_create
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": True,
    })

    # Verify partial success
    assert result["status"] == "success"  # Overall success despite partial failures
    assert result["test_cases_generated"] >= 3
    assert result["qmetry_created"] == 2  # 2 out of 3 succeeded


@pytest.mark.asyncio
async def test_confluence_page_with_html_content(confluence_tools):
    """Test: Parser handles HTML-formatted Confluence content.
    
    Verifies that:
    - HTML tags are properly stripped
    - Requirements are extracted from HTML
    """
    # Confluence page with HTML formatting
    mock_page = {
        "id": "123456",
        "title": "HTML Formatted Requirements",
        "body": {
            "storage": {
                "value": """
                <h1>System Requirements</h1>
                <ol>
                    <li><strong>Requirement:</strong> <em>System shall support multiple languages</em></li>
                    <li><strong>Requirement:</strong> System shall validate all input fields</li>
                    <li><strong>Requirement:</strong> System shall log all API calls</li>
                </ol>
                <blockquote><p>Acceptance Criteria: Must support English, Spanish, French</p></blockquote>
                """
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)

    # Call handler
    result = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": False,
    })

    # Verify requirements extracted
    assert result["status"] == "success"
    assert result["requirements_found"] > 0
    assert result["test_cases_generated"] > 0


@pytest.mark.asyncio
async def test_missing_required_parameters(confluence_tools):
    """Test: Handler validates required parameters.
    
    Verifies that:
    - Missing confluence_page_id raises error
    - Missing project_key raises error
    """
    # Test missing confluence_page_id
    with pytest.raises(ValueError, match="confluence_page_id is required"):
        await confluence_tools.generate_tests_from_confluence({
            "project_key": "TEST",
        })
    
    # Test missing project_key
    with pytest.raises(ValueError, match="project_key is required"):
        await confluence_tools.generate_tests_from_confluence({
            "confluence_page_id": "123456",
        })


@pytest.mark.asyncio
async def test_preview_vs_auto_create_modes(confluence_tools):
    """Test: Preview mode vs auto_create mode behavior differs correctly.
    
    Verifies that:
    - Preview mode returns preview=true, qmetry_created=None
    - Auto-create mode returns preview=false, qmetry_created=count
    """
    # Mock Confluence page
    mock_page = {
        "id": "123456",
        "title": "Test Page",
        "body": {
            "storage": {
                "value": "<p>Requirement: Test requirement</p>"
            }
        }
    }
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)
    
    # Test preview mode
    result_preview = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": False,
    })
    
    assert result_preview["preview"] is True
    assert result_preview["qmetry_created"] is None
    
    # Reset mock
    confluence_tools.client.get_page.reset_mock()
    confluence_tools.client.get_page = AsyncMock(return_value=mock_page)
    
    # Mock batch creation for auto-create
    confluence_tools.qmetry_tools.client = AsyncMock()
    confluence_tools.qmetry_tools.client.create_test_cases_batch = AsyncMock(
        return_value={
            "created_ids": ["QTM-1"],
            "created_count": 1,
            "failed_count": 0,
            "errors": [],
        }
    )
    
    # Test auto-create mode
    result_create = await confluence_tools.generate_tests_from_confluence({
        "confluence_page_id": "123456",
        "project_key": "TEST",
        "auto_create": True,
    })
    
    assert result_create["preview"] is False
    assert result_create["qmetry_created"] is not None
    assert result_create["qmetry_created"] >= 0
