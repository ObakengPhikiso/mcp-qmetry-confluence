"""Pytest configuration and fixtures."""

import pytest
import os
from unittest.mock import AsyncMock, MagicMock, patch

import httpx


@pytest.fixture
def mock_qmetry_client():
    """Create a mock QMetry client."""
    from mcp_server_qmetry.qmetry_client import QMetryClient

    with patch.object(QMetryClient, "_request", new_callable=AsyncMock):
        client = QMetryClient()
        yield client


@pytest.fixture
def mock_confluence_client():
    """Create a mock Confluence client."""
    from mcp_server_qmetry.confluence_client import ConfluenceClient

    with patch.object(ConfluenceClient, "_request", new_callable=AsyncMock):
        client = ConfluenceClient()
        yield client


@pytest.fixture
def settings_env(monkeypatch):
    """Set up test environment variables."""
    test_env = {
        "QMETRY_API_TOKEN": "test-qmetry-token",
        "QMETRY_BASE_URL": "https://test-qmetry.example.com/rest/api",
        "CONFLUENCE_USER_EMAIL": "test@example.com",
        "CONFLUENCE_API_TOKEN": "test-confluence-token",
        "CONFLUENCE_BASE_URL": "https://test-confluence.example.com/wiki",
        "MCP_SERVER_DEBUG": "false",
    }
    for key, value in test_env.items():
        monkeypatch.setenv(key, value)
    return test_env
