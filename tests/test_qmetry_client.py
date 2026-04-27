"""Unit tests for QMetry client."""

import pytest
from unittest.mock import AsyncMock, Mock, patch

from mcp_server_qmetry.qmetry_client import QMetryClient


@pytest.mark.asyncio
async def test_qmetry_client_create_test_case():
    """Test creating a test case."""
    client = QMetryClient()

    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        return_value={"id": "QTM-T1", "key": "QTM-T1", "summary": "Login Test"},
    ) as mock_request:
        result = await client.create_test_case(
            project_key="DEMO",
            summary="Login Test",
            description="Test user login",
        )

        assert result["key"] == "QTM-T1"
        mock_request.assert_called_once()
        call_args = mock_request.call_args
        assert call_args[0][0] == "POST"
        assert "/v2/testcases" in call_args[0][1]


@pytest.mark.asyncio
async def test_qmetry_client_log_execution():
    """Test logging test execution."""
    client = QMetryClient()

    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        return_value={"executionId": "123", "status": "PASS"},
    ) as mock_request:
        result = await client.log_execution(
            test_case_key="QTM-T1",
            status="PASS",
            execution_notes="All assertions passed",
        )

        assert result["status"] == "PASS"
        mock_request.assert_called_once()


@pytest.mark.asyncio
async def test_qmetry_client_search_tests():
    """Test searching for tests."""
    client = QMetryClient()

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_response = Mock()
        mock_response.json.return_value = {
            "results": [
                {"id": "1", "summary": "Login Test"},
                {"id": "2", "summary": "Logout Test"},
            ]
        }
        mock_response.raise_for_status = Mock()
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_class.return_value = mock_client

        result = await client.search_tests(query="login")

        assert len(result["results"]) == 2


# ==================== Batch Creation Tests ====================


@pytest.mark.asyncio
async def test_batch_creation_all_succeed():
    """Test batch creation with all test cases succeeding."""
    client = QMetryClient()
    
    # Mock _request to return successful responses
    mock_responses = [
        {"id": "QTM-T1", "key": "QTM-T1", "summary": "Login Test"},
        {"id": "QTM-T2", "key": "QTM-T2", "summary": "Logout Test"},
        {"id": "QTM-T3", "key": "QTM-T3", "summary": "Profile Test"},
    ]
    
    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        side_effect=mock_responses,
    ) as mock_request:
        test_cases = [
            {
                "projectKey": "DEMO",
                "summary": "Login Test",
                "description": "Test login functionality",
                "testSteps": [{"step": "Enter credentials", "expectedResult": "User logged in"}],
            },
            {
                "projectKey": "DEMO",
                "summary": "Logout Test",
                "description": "Test logout functionality",
                "testSteps": [{"step": "Click logout", "expectedResult": "User logged out"}],
            },
            {
                "projectKey": "DEMO",
                "summary": "Profile Test",
                "description": "Test profile view",
                "testSteps": [{"step": "View profile", "expectedResult": "Profile displayed"}],
            },
        ]
        
        result = await client.create_test_cases_batch(test_cases)
        
        assert result["created_count"] == 3
        assert result["failed_count"] == 0
        assert len(result["created_ids"]) == 3
        assert "QTM-T1" in result["created_ids"]
        assert "QTM-T2" in result["created_ids"]
        assert "QTM-T3" in result["created_ids"]
        assert len(result["errors"]) == 0
        assert mock_request.call_count == 3


@pytest.mark.asyncio
async def test_batch_creation_partial_failure():
    """Test batch creation with some test cases failing."""
    import httpx
    
    client = QMetryClient()
    
    # Create mock responses with varying success/failure
    def request_side_effect(method, endpoint, payload):
        summary = payload.get("summary", "")
        if "Invalid" in summary:
            # Simulate validation error
            mock_response = Mock()
            mock_response.status_code = 400
            mock_response.text = "Invalid project key"
            raise httpx.HTTPStatusError(
                "Bad Request",
                request=Mock(),
                response=mock_response,
            )
        elif "Network" in summary:
            # Simulate network error
            raise Exception("Connection timeout")
        else:
            # Successful creation
            return {"id": f"QTM-T{summary[0]}", "key": f"QTM-T{summary[0]}", "summary": summary}
    
    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        side_effect=request_side_effect,
    ) as mock_request:
        test_cases = [
            {
                "projectKey": "DEMO",
                "summary": "Login Test",
                "description": "Test login",
                "testSteps": [],
            },
            {
                "projectKey": "INVALID",
                "summary": "Invalid Project Test",
                "description": "This should fail",
                "testSteps": [],
            },
            {
                "projectKey": "DEMO",
                "summary": "Logout Test",
                "description": "Test logout",
                "testSteps": [],
            },
            {
                "projectKey": "DEMO",
                "summary": "Network Error Test",
                "description": "This should fail with network error",
                "testSteps": [],
            },
            {
                "projectKey": "DEMO",
                "summary": "Profile Test",
                "description": "Test profile",
                "testSteps": [],
            },
        ]
        
        result = await client.create_test_cases_batch(test_cases)
        
        # 3 succeeded, 2 failed
        assert result["created_count"] == 3
        assert result["failed_count"] == 2
        assert len(result["created_ids"]) == 3
        assert len(result["errors"]) == 2
        
        # Check error details
        error_summaries = [e["summary"] for e in result["errors"]]
        assert "Invalid Project Test" in error_summaries
        assert "Network Error Test" in error_summaries
        
        # Verify error contains HTTP status
        http_error = next(e for e in result["errors"] if "Invalid" in e["summary"])
        assert "HTTP 400" in http_error["error"]
        
        # Verify error contains exception message
        network_error = next(e for e in result["errors"] if "Network" in e["summary"])
        assert "Connection timeout" in network_error["error"]


@pytest.mark.asyncio
async def test_batch_creation_rate_limiting_with_retry():
    """Test batch creation with rate limiting that eventually succeeds."""
    import httpx
    
    client = QMetryClient()
    
    # Track call count to simulate retry logic
    call_count = {"count": 0}
    
    async def request_with_rate_limit(method, endpoint, payload, retries=0):
        call_count["count"] += 1
        
        # First call to second test case hits rate limit, then succeeds
        if payload.get("summary") == "Retry Test" and call_count["count"] == 2:
            # Simulate rate limit (note: _request handles retry internally)
            mock_response = Mock()
            mock_response.status_code = 429
            mock_response.text = "Rate limit exceeded"
            raise httpx.HTTPStatusError(
                "Too Many Requests",
                request=Mock(),
                response=mock_response,
            )
        
        # All others succeed
        return {"id": f"QTM-T{call_count['count']}", "key": f"QTM-T{call_count['count']}", "summary": payload.get("summary")}
    
    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        side_effect=request_with_rate_limit,
    ) as mock_request:
        test_cases = [
            {
                "projectKey": "DEMO",
                "summary": "First Test",
                "description": "This succeeds immediately",
                "testSteps": [],
            },
            {
                "projectKey": "DEMO",
                "summary": "Retry Test",
                "description": "This hits rate limit then fails",
                "testSteps": [],
            },
            {
                "projectKey": "DEMO",
                "summary": "Third Test",
                "description": "This succeeds",
                "testSteps": [],
            },
        ]
        
        result = await client.create_test_cases_batch(test_cases)
        
        # One failed due to rate limit (batch doesn't retry automatically)
        assert result["created_count"] == 2
        assert result["failed_count"] == 1
        
        # Check that the rate limit error is captured
        rate_limit_error = next(e for e in result["errors"] if "Retry" in e["summary"])
        assert "429" in rate_limit_error["error"]


@pytest.mark.asyncio
async def test_batch_creation_empty_batch():
    """Test batch creation with empty list of test cases."""
    client = QMetryClient()
    
    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
    ) as mock_request:
        test_cases = []
        
        result = await client.create_test_cases_batch(test_cases)
        
        assert result["created_count"] == 0
        assert result["failed_count"] == 0
        assert len(result["created_ids"]) == 0
        assert len(result["errors"]) == 0
        assert mock_request.call_count == 0


@pytest.mark.asyncio
async def test_batch_creation_invalid_project_key_all_fail():
    """Test batch creation where all test cases fail due to invalid project key."""
    import httpx
    
    client = QMetryClient()
    
    def request_fail_all(method, endpoint, payload):
        # All fail with invalid project key
        mock_response = Mock()
        mock_response.status_code = 400
        mock_response.text = "Project INVALID does not exist"
        raise httpx.HTTPStatusError(
            "Bad Request",
            request=Mock(),
            response=mock_response,
        )
    
    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        side_effect=request_fail_all,
    ) as mock_request:
        test_cases = [
            {
                "projectKey": "INVALID",
                "summary": "Test 1",
                "description": "Should fail",
                "testSteps": [],
            },
            {
                "projectKey": "INVALID",
                "summary": "Test 2",
                "description": "Should fail",
                "testSteps": [],
            },
        ]
        
        result = await client.create_test_cases_batch(test_cases)
        
        assert result["created_count"] == 0
        assert result["failed_count"] == 2
        assert len(result["created_ids"]) == 0
        assert len(result["errors"]) == 2
        
        # All errors should mention invalid project
        for error in result["errors"]:
            assert "400" in error["error"] or "does not exist" in error["error"]


@pytest.mark.asyncio
async def test_batch_creation_no_id_in_response():
    """Test batch creation where API response doesn't contain ID."""
    client = QMetryClient()
    
    # Mock response without id or key field
    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        return_value={"status": "created", "summary": "Some Test"},  # No id/key
    ) as mock_request:
        test_cases = [
            {
                "projectKey": "DEMO",
                "summary": "Test Case",
                "description": "Test",
                "testSteps": [],
            },
        ]
        
        result = await client.create_test_cases_batch(test_cases)
        
        # Should be treated as failure
        assert result["created_count"] == 0
        assert result["failed_count"] == 1
        assert len(result["errors"]) == 1
        assert "No ID returned" in result["errors"][0]["error"]
