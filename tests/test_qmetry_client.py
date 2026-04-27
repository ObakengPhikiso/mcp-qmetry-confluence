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
