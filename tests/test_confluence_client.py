"""Unit tests for Confluence client."""

import pytest
from unittest.mock import AsyncMock, patch

from mcp_server_qmetry.confluence_client import ConfluenceClient


@pytest.mark.asyncio
async def test_confluence_client_create_page():
    """Test creating a Confluence page."""
    client = ConfluenceClient()

    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        return_value={"id": "12345", "title": "Test Report", "type": "page"},
    ) as mock_request:
        result = await client.create_page(
            title="Test Report",
            space_key="QA",
            content="<p>Test execution report</p>",
        )

        assert result["id"] == "12345"
        mock_request.assert_called_once()


@pytest.mark.asyncio
async def test_confluence_client_search():
    """Test searching Confluence."""
    client = ConfluenceClient()

    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        return_value={
            "results": [
                {"id": "1", "title": "Test Plan", "type": "page"},
                {"id": "2", "title": "Test Results", "type": "page"},
            ]
        },
    ) as mock_request:
        result = await client.search(query="test", space_key="QA")

        assert len(result["results"]) == 2
        mock_request.assert_called_once()


@pytest.mark.asyncio
async def test_confluence_client_get_page():
    """Test retrieving a Confluence page."""
    client = ConfluenceClient()

    with patch.object(
        client,
        "_request",
        new_callable=AsyncMock,
        return_value={
            "id": "12345",
            "title": "Test Plan",
            "body": {"storage": {"value": "<p>Content</p>"}},
            "version": {"number": 1},
        },
    ) as mock_request:
        result = await client.get_page(page_id="12345")

        assert result["id"] == "12345"
        assert result["version"]["number"] == 1
