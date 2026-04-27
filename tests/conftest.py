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


@pytest.fixture
def sample_test_case_payloads():
    """Sample test case payloads for batch creation tests."""
    return [
        {
            "projectKey": "DEMO",
            "summary": "Login Test",
            "description": "Test user login functionality",
            "testSteps": [
                {"step": "Navigate to login page", "expectedResult": "Login form displayed"},
                {"step": "Enter valid credentials", "expectedResult": "User logged in successfully"},
            ],
        },
        {
            "projectKey": "DEMO",
            "summary": "Logout Test",
            "description": "Test user logout functionality",
            "testSteps": [
                {"step": "Click logout button", "expectedResult": "User logged out"},
            ],
        },
        {
            "projectKey": "DEMO",
            "summary": "Profile View Test",
            "description": "Test profile viewing",
            "testSteps": [
                {"step": "Navigate to profile", "expectedResult": "Profile page displayed"},
            ],
        },
    ]


@pytest.fixture
def sample_batch_success_response():
    """Sample successful batch creation response."""
    return [
        {"id": "QTM-T1", "key": "QTM-T1", "summary": "Login Test"},
        {"id": "QTM-T2", "key": "QTM-T2", "summary": "Logout Test"},
        {"id": "QTM-T3", "key": "QTM-T3", "summary": "Profile View Test"},
    ]


@pytest.fixture
def mock_requirements():
    """Mock requirements for confluence tools tests."""
    from mcp_server_qmetry.requirement_parser import Requirement
    
    return [
        Requirement(
            id="REQ-1",
            title="User authentication",
            description="User should be able to login and logout",
            acceptance_criteria=["Credentials validated", "Session managed"],
            priority_hint="P1",
        ),
        Requirement(
            id="REQ-2",
            title="Profile management",
            description="User should be able to view and edit profile",
            acceptance_criteria=["Profile displayed", "Changes saved"],
            priority_hint="P2",
        ),
    ]


@pytest.fixture
def mock_test_cases():
    """Mock test cases for confluence tools tests."""
    from mcp_server_qmetry.test_case_generator import TestCase, TestStep
    
    return [
        TestCase(
            title="Test user login",
            description="Verify user can login with valid credentials",
            priority="P1",
            steps=[
                TestStep(1, "Navigate to login page", "Login form displayed"),
                TestStep(2, "Enter valid credentials", "User logged in"),
            ],
            source_requirement_ids=["REQ-1"],
        ),
        TestCase(
            title="Test user logout",
            description="Verify user can logout",
            priority="P1",
            steps=[
                TestStep(1, "Click logout button", "User logged out"),
            ],
            source_requirement_ids=["REQ-1"],
        ),
    ]
