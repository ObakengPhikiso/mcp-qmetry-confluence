"""Tests for the RequirementParser module."""

import pytest

from mcp_server_qmetry.requirement_parser import Requirement, RequirementParser


@pytest.fixture
def parser():
    """Create a parser instance for testing."""
    return RequirementParser(debug=True)


class TestRequirementDataclass:
    """Test the Requirement dataclass."""

    def test_requirement_creation(self):
        """Test basic Requirement object creation."""
        req = Requirement(
            id="REQ-001",
            title="User login",
            description="System must validate credentials",
            acceptance_criteria=["Valid user logs in", "Invalid user sees error"],
            priority_hint="P1",
        )
        assert req.id == "REQ-001"
        assert req.title == "User login"
        assert len(req.acceptance_criteria) == 2
        assert req.priority_hint == "P1"

    def test_requirement_defaults(self):
        """Test Requirement object with default values."""
        req = Requirement(
            id="REQ-002",
            title="Test requirement",
            description="Test description",
        )
        assert req.acceptance_criteria == []
        assert req.priority_hint == "P2"
        assert req.raw_text == ""


class TestPriorityExtraction:
    """Test priority hint extraction."""

    @pytest.mark.asyncio
    async def test_priority_p0_keywords(self, parser):
        """Test P0 priority keywords."""
        p0_text = "CRITICAL: System must prevent data loss"
        priority = await parser.extract_priority_hint(p0_text)
        assert priority == "P0"

        blocker_text = "BLOCKER: API endpoint not responding"
        priority = await parser.extract_priority_hint(blocker_text)
        assert priority == "P0"

    @pytest.mark.asyncio
    async def test_priority_p1_keywords(self, parser):
        """Test P1 priority keywords."""
        high_text = "HIGH: User authentication is broken"
        priority = await parser.extract_priority_hint(high_text)
        assert priority == "P1"

        important_text = "IMPORTANT: Fix regression in checkout flow"
        priority = await parser.extract_priority_hint(important_text)
        assert priority == "P1"

    @pytest.mark.asyncio
    async def test_priority_p2_keywords(self, parser):
        """Test P2 priority keywords."""
        medium_text = "MEDIUM: Improve performance on dashboard"
        priority = await parser.extract_priority_hint(medium_text)
        assert priority == "P2"

    @pytest.mark.asyncio
    async def test_priority_p3_keywords(self, parser):
        """Test P3 priority keywords."""
        low_text = "LOW: Add nice-to-have feature"
        priority = await parser.extract_priority_hint(low_text)
        assert priority == "P3"

    @pytest.mark.asyncio
    async def test_priority_default(self, parser):
        """Test default priority when no keywords found."""
        plain_text = "A requirement without any priority indicators"
        priority = await parser.extract_priority_hint(plain_text)
        assert priority == "P2"

    @pytest.mark.asyncio
    async def test_priority_empty_text(self, parser):
        """Test priority extraction with empty text."""
        priority = await parser.extract_priority_hint("")
        assert priority == "P2"


class TestFormatDetection:
    """Test format detection (raw vs structured)."""

    @pytest.mark.asyncio
    async def test_detect_structured_format(self, parser):
        """Test detection of structured format."""
        structured_content = """
        Requirement: User login functionality
        Description: System must validate user credentials
        Acceptance Criteria: 
        - Valid credentials should log user in
        - Invalid credentials should show error
        Priority: HIGH
        """
        format_type = await parser.detect_format(structured_content)
        assert format_type == "structured"

    @pytest.mark.asyncio
    async def test_detect_raw_format(self, parser):
        """Test detection of raw format."""
        raw_content = """
        This is a requirement that users must be able to log in.
        The system should validate their credentials.
        They should see an error if credentials are wrong.
        """
        format_type = await parser.detect_format(raw_content)
        assert format_type == "raw"

    @pytest.mark.asyncio
    async def test_detect_given_when_then(self, parser):
        """Test detection of Given/When/Then format."""
        gwt_content = """
        Given a user is on the login page
        When they enter valid credentials
        Then they should be logged in successfully
        """
        format_type = await parser.detect_format(gwt_content)
        assert format_type == "structured"


class TestStructuredFormatParsing:
    """Test parsing of structured format requirements."""

    @pytest.mark.asyncio
    async def test_parse_structured_single_requirement(self, parser):
        """Test parsing single structured requirement."""
        content = """
        Requirement: User login validation
        Description: System must validate login credentials against database
        Acceptance Criteria:
        - Valid credentials grant access
        - Invalid credentials show error message
        - Failed attempts are logged
        Priority: HIGH
        """
        requirements = await parser.parse_structured_format(content)
        assert len(requirements) > 0
        req = requirements[0]
        assert "login" in req.title.lower()
        assert req.priority_hint == "P1"

    @pytest.mark.asyncio
    async def test_parse_structured_multiple_requirements(self, parser):
        """Test parsing multiple structured requirements."""
        content = """
        Requirement: User login validation
        Description: System must validate credentials
        Acceptance Criteria:
        - Valid credentials grant access
        - Invalid credentials show error
        Priority: HIGH

        Requirement: Password reset functionality
        Description: Users must be able to reset forgotten passwords
        Acceptance Criteria:
        - Email verification required
        - Temporary password sent
        Priority: MEDIUM
        """
        requirements = await parser.parse_structured_format(content)
        assert len(requirements) >= 2

    @pytest.mark.asyncio
    async def test_parse_structured_with_given_when_then(self, parser):
        """Test parsing structured format with Given/When/Then."""
        content = """
        Requirement: User authentication
        Description: User must be able to authenticate
        Given a user is on the login page
        When they enter valid credentials and click login
        Then they should see the dashboard
        Priority: CRITICAL
        """
        requirements = await parser.parse_structured_format(content)
        assert len(requirements) > 0
        req = requirements[0]
        assert req.priority_hint == "P0"


class TestRawFormatParsing:
    """Test parsing of raw format requirements."""

    @pytest.mark.asyncio
    async def test_parse_raw_single_requirement(self, parser):
        """Test parsing single raw requirement."""
        content = """
        The system must validate user login credentials.
        Users should enter email and password.
        Invalid credentials must show an error message.
        Priority: HIGH
        """
        requirements = await parser.parse_raw_content(content)
        assert len(requirements) > 0

    @pytest.mark.asyncio
    async def test_parse_raw_with_bullet_points(self, parser):
        """Test parsing raw content with bullet points."""
        content = """
        System Requirements:
        - Must handle user authentication
        - Should prevent brute force attacks
        - Must validate email format
        - Can use OAuth2 for social login
        Priority: HIGH
        """
        requirements = await parser.parse_raw_content(content)
        assert len(requirements) > 0

    @pytest.mark.asyncio
    async def test_parse_raw_multiple_paragraphs(self, parser):
        """Test parsing raw content with multiple paragraphs."""
        content = """
        The system must provide a login interface.
        Users should be able to enter credentials.

        The system must validate credentials against the database.
        Invalid credentials should display an error message.

        The system must track failed login attempts.
        After 5 failed attempts, the account should be locked.
        """
        requirements = await parser.parse_raw_content(content)
        assert len(requirements) > 0


class TestAutoDetectionAndParsing:
    """Test the auto-detection and parsing."""

    @pytest.mark.asyncio
    async def test_parse_auto_detect_structured(self, parser):
        """Test auto-detection and parsing of structured format."""
        content = """
        Requirement: Dashboard display
        Description: Show user analytics dashboard
        Acceptance Criteria:
        - Display user metrics
        - Update in real-time
        Priority: HIGH
        """
        requirements = await parser.parse(content)
        assert len(requirements) > 0

    @pytest.mark.asyncio
    async def test_parse_auto_detect_raw(self, parser):
        """Test auto-detection and parsing of raw format."""
        content = """
        The system must display a dashboard to users.
        The dashboard should show important metrics.
        Data should update in real-time.
        Priority: MEDIUM
        """
        requirements = await parser.parse(content)
        assert len(requirements) > 0

    @pytest.mark.asyncio
    async def test_parse_empty_content(self, parser):
        """Test parsing empty content."""
        requirements = await parser.parse("")
        assert requirements == []

    @pytest.mark.asyncio
    async def test_parse_html_content(self, parser):
        """Test parsing HTML-encoded content."""
        html_content = """
        <p>Requirement: Test Feature</p>
        <p>Description: This is a test requirement</p>
        <p>Acceptance Criteria:</p>
        <ul><li>Criterion 1</li><li>Criterion 2</li></ul>
        """
        requirements = await parser.parse(html_content)
        assert len(requirements) > 0


class TestEdgeCases:
    """Test edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_parse_malformed_html(self, parser):
        """Test parsing malformed HTML."""
        malformed = "<p>Requirement: <b>Test<p>No closing tag"
        requirements = await parser.parse(malformed)
        # Should not crash
        assert isinstance(requirements, list)

    @pytest.mark.asyncio
    async def test_parse_very_short_content(self, parser):
        """Test parsing very short content."""
        short = "Test"
        requirements = await parser.parse(short)
        assert isinstance(requirements, list)

    @pytest.mark.asyncio
    async def test_parse_with_special_characters(self, parser):
        """Test parsing content with special characters."""
        special = """
        Requirement: User Management™
        Description: Handle users & roles © 2024
        Acceptance Criteria:
        - Create users (admin)
        - Delete users (dangerous!)
        """
        requirements = await parser.parse(special)
        assert isinstance(requirements, list)

    @pytest.mark.asyncio
    async def test_parse_very_long_content(self, parser):
        """Test parsing very long content."""
        long_content = "Requirement: " + ("A" * 10000)
        requirements = await parser.parse(long_content)
        assert isinstance(requirements, list)


class TestIntegration:
    """Integration tests for the parser."""

    @pytest.mark.asyncio
    async def test_parse_complex_mixed_content(self, parser):
        """Test parsing complex content with mixed structure."""
        complex_content = """
        <h1>Requirements Document</h1>
        <p>Requirement: User Profile Management</p>
        <p>Description: Users must be able to view and edit their profile</p>
        
        <h2>Acceptance Criteria</h2>
        <ul>
        <li>Users can view profile information</li>
        <li>Users can edit profile fields</li>
        <li>Changes are persisted to database</li>
        </ul>
        
        <p>Priority: HIGH - CRITICAL for user experience</p>
        """
        requirements = await parser.parse(complex_content)
        assert len(requirements) > 0
        if requirements:
            assert requirements[0].priority_hint in ["P0", "P1", "P2", "P3"]

    @pytest.mark.asyncio
    async def test_full_workflow(self, parser):
        """Test complete workflow from raw content to parsed requirements."""
        raw_content = """
        Requirement: User Authentication
        Description: System must authenticate users securely
        Acceptance Criteria:
        - Users provide credentials
        - System validates against database
        - Authentication tokens issued
        - Failed attempts logged
        Priority: CRITICAL

        Requirement: Session Management
        Description: Maintain user sessions
        Acceptance Criteria:
        - Session created on login
        - Session expires after 24 hours
        - Logout clears session
        Priority: HIGH
        """

        # Auto-detect and parse
        requirements = await parser.parse(raw_content)

        # Verify results
        assert len(requirements) >= 2
        for req in requirements:
            assert req.id, "Requirement must have ID"
            assert req.title, "Requirement must have title"
            assert req.priority_hint in ["P0", "P1", "P2", "P3"]
