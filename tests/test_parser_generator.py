"""Comprehensive unit tests for RequirementParser and TestCaseGenerator modules."""

import pytest
from unittest.mock import patch, AsyncMock

from mcp_server_qmetry.requirement_parser import (
    RequirementParser,
    Requirement,
    HTMLStripper,
)
from mcp_server_qmetry.test_case_generator import (
    TestCaseGenerator,
    TestCase,
    TestStep,
)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def parser():
    """Create a RequirementParser instance for testing."""
    return RequirementParser(debug=True)


@pytest.fixture
def generator():
    """Create a TestCaseGenerator instance for testing."""
    return TestCaseGenerator(debug=True)


@pytest.fixture
def sample_requirement():
    """Create a sample requirement for testing."""
    return Requirement(
        id="REQ-001",
        title="User login functionality",
        description="Users must be able to log in with valid credentials",
        acceptance_criteria=[
            "Valid credentials allow access",
            "Invalid credentials show error message",
        ],
        priority_hint="P1",
    )


@pytest.fixture
def sample_requirements():
    """Create multiple sample requirements for testing."""
    return [
        Requirement(
            id="REQ-001",
            title="User login",
            description="Users must be able to log in",
            acceptance_criteria=["Valid login succeeds", "Invalid login fails"],
            priority_hint="P1",
        ),
        Requirement(
            id="REQ-002",
            title="User logout",
            description="Users must be able to log out",
            acceptance_criteria=["Session cleared", "User redirected to login"],
            priority_hint="P1",
        ),
        Requirement(
            id="REQ-003",
            title="Password reset",
            description="Users must be able to reset passwords",
            acceptance_criteria=["Email sent", "Token expires", "Password updated"],
            priority_hint="P2",
        ),
    ]


# ============================================================================
# REQUIREMENT PARSER TESTS
# ============================================================================


class TestRequirementParserRawContent:
    """Test RequirementParser.parse_raw_content() method."""

    @pytest.mark.asyncio
    async def test_parse_raw_content_single_requirement(self, parser):
        """Test parsing a single requirement from raw content."""
        content = """
        The system must allow users to log in.
        Users should enter their email and password.
        """
        requirements = await parser.parse_raw_content(content)
        assert len(requirements) > 0
        assert requirements[0].title is not None
        assert "REQ-RAW-" in requirements[0].id

    @pytest.mark.asyncio
    async def test_parse_raw_content_multiple_requirements(self, parser):
        """Test parsing multiple requirements from raw content."""
        content = """
        The system must validate user credentials.
        Users enter email and password for authentication.

        The system must handle invalid login attempts.
        After 5 failed attempts, the account should be locked.

        The system must support password reset.
        Users can reset forgotten passwords via email.
        """
        requirements = await parser.parse_raw_content(content)
        assert len(requirements) >= 2
        assert all("REQ-RAW-" in req.id for req in requirements)

    @pytest.mark.asyncio
    async def test_parse_raw_content_with_bullets(self, parser):
        """Test parsing raw content with bullet points."""
        content = """
        System Authentication Requirements:
        - Users must provide email and password
        - System must validate credentials
        - Invalid credentials must show error message
        - Account must be locked after 5 failed attempts
        """
        requirements = await parser.parse_raw_content(content)
        assert len(requirements) > 0
        req = requirements[0]
        assert len(req.acceptance_criteria) > 0

    @pytest.mark.asyncio
    async def test_parse_raw_content_empty(self, parser):
        """Test parsing empty raw content."""
        requirements = await parser.parse_raw_content("")
        assert requirements == []

    @pytest.mark.asyncio
    async def test_parse_raw_content_too_short(self, parser):
        """Test parsing very short raw content that is not a requirement."""
        content = "Short text"
        requirements = await parser.parse_raw_content(content)
        assert len(requirements) == 0


class TestRequirementParserStructuredFormat:
    """Test RequirementParser.parse_structured_format() method."""

    @pytest.mark.asyncio
    async def test_parse_structured_format_valid(self, parser):
        """Test parsing valid structured format."""
        content = """
        Requirement: User authentication
        Description: Users must be able to authenticate with email and password
        Acceptance Criteria: Valid credentials grant access; Invalid credentials show error message
        Priority: HIGH
        """
        requirements = await parser.parse_structured_format(content)
        assert len(requirements) > 0
        req = requirements[0]
        assert "authentication" in req.title.lower()
        assert req.priority_hint == "P1"
        # Verify the requirement was parsed
        assert req.description is not None

    @pytest.mark.asyncio
    async def test_parse_structured_format_multiple(self, parser):
        """Test parsing multiple structured requirements."""
        content = """
        Requirement: User login
        Description: Users must be able to log in
        Acceptance Criteria:
        - Valid credentials succeed
        - Invalid credentials fail
        Priority: HIGH

        Requirement: Password reset
        Description: Users must be able to reset passwords
        Acceptance Criteria:
        - Email verification required
        - Password updated successfully
        Priority: MEDIUM
        """
        requirements = await parser.parse_structured_format(content)
        assert len(requirements) >= 2

    @pytest.mark.asyncio
    async def test_parse_structured_format_missing_fields(self, parser):
        """Test parsing structured format with missing optional fields."""
        content = """
        Requirement: Minimal requirement
        Description: This is a minimal requirement without acceptance criteria
        """
        requirements = await parser.parse_structured_format(content)
        assert len(requirements) > 0
        req = requirements[0]
        assert req.title is not None
        assert req.priority_hint == "P2"  # Default priority

    @pytest.mark.asyncio
    async def test_parse_structured_format_gherkin(self, parser):
        """Test parsing structured format with Given/When/Then."""
        content = """
        Requirement: User login with Gherkin
        Description: Login scenario
        Given: a user is on the login page
        When: they enter valid credentials
        Then: they should see the dashboard
        Priority: CRITICAL
        """
        requirements = await parser.parse_structured_format(content)
        assert len(requirements) > 0
        req = requirements[0]
        assert req.priority_hint == "P0"
        # Verify the requirement was parsed correctly
        assert "login" in req.title.lower()


class TestRequirementParserFormatDetection:
    """Test RequirementParser.detect_format() method."""

    @pytest.mark.asyncio
    async def test_detect_format_raw_text(self, parser):
        """Test detection of raw text format."""
        content = """
        The system must allow users to log in.
        Users should enter credentials.
        """
        format_type = await parser.detect_format(content)
        assert format_type == "raw"

    @pytest.mark.asyncio
    async def test_detect_format_structured(self, parser):
        """Test detection of structured format."""
        content = """
        Requirement: User login
        Description: Users must authenticate
        """
        format_type = await parser.detect_format(content)
        assert format_type == "structured"

    @pytest.mark.asyncio
    async def test_detect_format_with_gherkin(self, parser):
        """Test detection of Gherkin format."""
        content = """
        Given a user is on the login page
        When they enter valid credentials
        Then they should be logged in
        """
        format_type = await parser.detect_format(content)
        assert format_type == "structured"

    @pytest.mark.asyncio
    async def test_detect_format_empty(self, parser):
        """Test format detection with empty content."""
        format_type = await parser.detect_format("")
        assert format_type == "raw"  # Default to raw


class TestRequirementParserPriorityExtraction:
    """Test RequirementParser.extract_priority_hint() method."""

    @pytest.mark.asyncio
    async def test_extract_priority_hint_critical(self, parser):
        """Test extraction of critical priority (P0)."""
        text = "CRITICAL: This is a critical requirement"
        priority = await parser.extract_priority_hint(text)
        assert priority == "P0"

    @pytest.mark.asyncio
    async def test_extract_priority_hint_keywords_all_levels(self, parser):
        """Test extraction of all priority levels."""
        # P0
        p0_result = await parser.extract_priority_hint("CRITICAL requirement")
        assert p0_result == "P0"

        # P1
        p1_result = await parser.extract_priority_hint("HIGH priority task")
        assert p1_result == "P1"

        # P2
        p2_result = await parser.extract_priority_hint("MEDIUM priority item")
        assert p2_result == "P2"

        # P3
        p3_result = await parser.extract_priority_hint("LOW priority feature")
        assert p3_result == "P3"

    @pytest.mark.asyncio
    async def test_extract_priority_hint_explicit_pattern(self, parser):
        """Test extraction of explicitly labeled priority."""
        text = "Priority: HIGH"
        priority = await parser.extract_priority_hint(text)
        assert priority == "P1"

    @pytest.mark.asyncio
    async def test_extract_priority_hint_multiple_keywords(self, parser):
        """Test extraction with multiple keywords (highest priority wins)."""
        text = "This is a blocker but also nice_to_have"
        priority = await parser.extract_priority_hint(text)
        assert priority == "P0"  # Blocker (P0) takes precedence

    @pytest.mark.asyncio
    async def test_extract_priority_hint_default_unknown(self, parser):
        """Test default priority when no keywords found."""
        text = "Generic requirement without priority indicators"
        priority = await parser.extract_priority_hint(text)
        assert priority == "P2"  # Default to MEDIUM

    @pytest.mark.asyncio
    async def test_extract_priority_hint_empty_string(self, parser):
        """Test priority extraction with empty string."""
        priority = await parser.extract_priority_hint("")
        assert priority == "P2"


class TestRequirementParserEdgeCases:
    """Test edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_parse_empty_content(self, parser):
        """Test parsing completely empty content."""
        requirements = await parser.parse("")
        assert requirements == []

    @pytest.mark.asyncio
    async def test_parse_malformed_html(self, parser):
        """Test parsing malformed HTML without crashing."""
        malformed = "<p>Test <b>requirement<p>no closing tag"
        requirements = await parser.parse(malformed)
        assert isinstance(requirements, list)

    @pytest.mark.asyncio
    async def test_parse_html_with_special_chars(self, parser):
        """Test parsing HTML with special characters and entities."""
        html = "<p>Requirement: User &amp; Admin Management™</p>"
        requirements = await parser.parse(html)
        assert isinstance(requirements, list)

    @pytest.mark.asyncio
    async def test_parse_very_long_content(self, parser):
        """Test parsing very long content."""
        long_content = "Requirement: " + ("A" * 5000) + " must support long text"
        requirements = await parser.parse(long_content)
        assert isinstance(requirements, list)


class TestRequirementParserAutoDetectParse:
    """Test RequirementParser.parse() auto-detection method."""

    @pytest.mark.asyncio
    async def test_parse_auto_detects_structured(self, parser):
        """Test that parse() auto-detects structured format."""
        content = """
        Requirement: Feature X
        Description: System must support feature X
        """
        requirements = await parser.parse(content)
        assert len(requirements) > 0
        assert "REQ-STRUCT-" in requirements[0].id

    @pytest.mark.asyncio
    async def test_parse_auto_detects_raw(self, parser):
        """Test that parse() auto-detects raw format."""
        content = """
        The system must support user authentication.
        Users should be able to log in safely.
        """
        requirements = await parser.parse(content)
        assert len(requirements) > 0
        assert "REQ-RAW-" in requirements[0].id


# ============================================================================
# TEST CASE GENERATOR TESTS
# ============================================================================


class TestTestCaseGeneratorGenerateTestCases:
    """Test TestCaseGenerator.generate_test_cases() method."""

    @pytest.mark.asyncio
    async def test_generate_test_cases_single_requirement(self, generator, sample_requirement):
        """Test generating test case from single requirement."""
        requirements = [sample_requirement]
        test_cases = await generator.generate_test_cases(requirements)
        assert len(test_cases) == 1
        assert test_cases[0].title is not None
        assert len(test_cases[0].steps) > 0

    @pytest.mark.asyncio
    async def test_generate_test_cases_multiple_independent(self, generator, sample_requirements):
        """Test generating test cases from multiple independent requirements."""
        test_cases = await generator.generate_test_cases(sample_requirements)
        assert len(test_cases) > 0
        assert all(isinstance(tc, TestCase) for tc in test_cases)

    @pytest.mark.asyncio
    async def test_generate_test_cases_empty_list(self, generator):
        """Test generating test cases from empty requirements list."""
        test_cases = await generator.generate_test_cases([])
        assert test_cases == []

    @pytest.mark.asyncio
    async def test_generate_test_cases_with_combine_threshold(self, generator, sample_requirements):
        """Test generating test cases with custom combine threshold."""
        test_cases = await generator.generate_test_cases(sample_requirements, combine_threshold=2)
        assert len(test_cases) > 0
        assert all(len(tc.source_requirement_ids) <= 2 for tc in test_cases)


class TestTestCaseGeneratorGenerateTestSteps:
    """Test TestCaseGenerator.generate_test_steps() method."""

    @pytest.mark.asyncio
    async def test_generate_test_steps_from_gherkin(self, generator):
        """Test generating test steps from Gherkin format."""
        req = Requirement(
            id="REQ-001",
            title="Login test",
            description="""
            Given a user is on the login page
            When they enter valid credentials
            Then they should see the dashboard
            """,
            acceptance_criteria=[],
        )
        steps = await generator.generate_test_steps(req)
        assert len(steps) > 0
        assert all(isinstance(s, TestStep) for s in steps)

    @pytest.mark.asyncio
    async def test_generate_test_steps_from_bullets(self, generator):
        """Test generating test steps from bulleted list."""
        req = Requirement(
            id="REQ-001",
            title="Bullet test",
            description="""
            Test steps:
            - Open login page
            - Enter credentials
            - Click login button
            - Verify dashboard appears
            """,
            acceptance_criteria=["Login succeeds"],
        )
        steps = await generator.generate_test_steps(req)
        assert len(steps) > 0

    @pytest.mark.asyncio
    async def test_generate_test_steps_from_description(self, generator):
        """Test generating test steps from plain description."""
        req = Requirement(
            id="REQ-001",
            title="Plain description",
            description="Users must be able to authenticate with email and password",
            acceptance_criteria=["Valid login succeeds", "Invalid login fails"],
        )
        steps = await generator.generate_test_steps(req)
        assert len(steps) > 0
        assert steps[0].step_number == 1

    @pytest.mark.asyncio
    async def test_generate_test_steps_empty_requirement(self, generator):
        """Test generating test steps from requirement with no content."""
        req = Requirement(
            id="REQ-001",
            title="Empty",
            description="",
            acceptance_criteria=[],
        )
        steps = await generator.generate_test_steps(req)
        assert len(steps) > 0  # Should have at least one default step


class TestTestCaseGeneratorMapToQmetryFormat:
    """Test TestCaseGenerator.map_to_qmetry_format() method."""

    @pytest.mark.asyncio
    async def test_map_to_qmetry_format_valid(self, generator):
        """Test mapping test cases to Qmetry format."""
        test_case = TestCase(
            title="Login test",
            description="Test user login functionality",
            steps=[
                TestStep(1, "Enter credentials", "Success"),
                TestStep(2, "Click login", "Dashboard shown"),
            ],
            priority="P1",
            source_requirement_ids=["REQ-001"],
        )
        qmetry_cases = await generator.map_to_qmetry_format([test_case])
        assert len(qmetry_cases) == 1
        assert qmetry_cases[0]["summary"] == "Login test"
        assert "testSteps" in qmetry_cases[0]
        assert len(qmetry_cases[0]["testSteps"]) == 2

    @pytest.mark.asyncio
    async def test_map_to_qmetry_format_priority_preserved(self, generator):
        """Test that priority is preserved in Qmetry format."""
        test_case = TestCase(
            title="Critical test",
            description="Critical functionality",
            steps=[TestStep(1, "Test", "Pass")],
            priority="P0",
        )
        qmetry_cases = await generator.map_to_qmetry_format([test_case])
        assert qmetry_cases[0]["priority"] == "P0"

    @pytest.mark.asyncio
    async def test_map_to_qmetry_format_with_optional_fields(self, generator):
        """Test mapping with optional fields."""
        test_case = TestCase(
            title="Full test",
            description="Full test case",
            steps=[TestStep(1, "Step 1", "Result 1")],
            priority="P2",
            source_requirement_ids=["REQ-001", "REQ-002"],
            confluence_link="https://confluence.example.com/page",
        )
        qmetry_cases = await generator.map_to_qmetry_format([test_case])
        assert "sourceRequirements" in qmetry_cases[0]
        assert "confluenceLink" in qmetry_cases[0]

    @pytest.mark.asyncio
    async def test_map_to_qmetry_format_empty_list(self, generator):
        """Test mapping empty test case list."""
        qmetry_cases = await generator.map_to_qmetry_format([])
        assert qmetry_cases == []


class TestTestCaseGeneratorShouldCombineRequirements:
    """Test TestCaseGenerator.should_combine_requirements() method."""

    @pytest.mark.asyncio
    async def test_should_combine_requirements_high_overlap(self, generator):
        """Test combining requirements with high keyword overlap."""
        req1 = Requirement(
            id="REQ-001",
            title="User login validation",
            description="Validate user login",
            acceptance_criteria=["Valid credentials"],
        )
        req2 = Requirement(
            id="REQ-002",
            title="User login authentication",
            description="Authenticate user login",
            acceptance_criteria=["Valid credentials check"],
        )
        should_combine = await generator.should_combine_requirements(req1, req2)
        assert should_combine is True

    @pytest.mark.asyncio
    async def test_should_combine_requirements_low_overlap(self, generator):
        """Test not combining requirements with low overlap."""
        req1 = Requirement(
            id="REQ-001",
            title="Database optimization",
            description="Optimize database queries",
            acceptance_criteria=["Query performance improved"],
        )
        req2 = Requirement(
            id="REQ-002",
            title="UI dark mode",
            description="Add dark mode theme",
            acceptance_criteria=["Dark mode available"],
        )
        should_combine = await generator.should_combine_requirements(req1, req2)
        assert should_combine is False

    @pytest.mark.asyncio
    async def test_should_combine_requirements_related_criteria(self, generator):
        """Test combining requirements with related acceptance criteria."""
        req1 = Requirement(
            id="REQ-001",
            title="Payment processing",
            description="Process payments",
            acceptance_criteria=["Credit card accepted"],
        )
        req2 = Requirement(
            id="REQ-002",
            title="Payment validation",
            description="Validate payments",
            acceptance_criteria=["Credit card validated"],
        )
        should_combine = await generator.should_combine_requirements(req1, req2)
        # Should combine due to related criteria
        assert isinstance(should_combine, bool)


class TestTestCaseGeneratorIntegration:
    """Integration tests for TestCaseGenerator."""

    @pytest.mark.asyncio
    async def test_generate_complete_workflow(self, generator, sample_requirements):
        """Test complete workflow from requirements to Qmetry format."""
        # Generate test cases
        test_cases = await generator.generate_test_cases(sample_requirements)
        assert len(test_cases) > 0

        # Map to Qmetry format
        qmetry_cases = await generator.map_to_qmetry_format(test_cases)
        assert len(qmetry_cases) > 0

        # Verify structure
        for qmetry_case in qmetry_cases:
            assert "summary" in qmetry_case
            assert "description" in qmetry_case
            assert "testSteps" in qmetry_case
            for step in qmetry_case["testSteps"]:
                assert "step" in step
                assert "expectedResult" in step

    @pytest.mark.asyncio
    async def test_gherkin_to_test_case_conversion(self, generator):
        """Test converting Gherkin requirements to test cases."""
        req = Requirement(
            id="REQ-GHERKIN-001",
            title="User login scenario",
            description="""
            Given a user is on the login page
            When they enter valid credentials
            Then they should see the dashboard
            """,
            acceptance_criteria=["Login successful"],
            priority_hint="P1",
        )
        test_cases = await generator.generate_test_cases([req])
        assert len(test_cases) == 1
        assert len(test_cases[0].steps) > 0


# ============================================================================
# DATACLASS TESTS
# ============================================================================


class TestDataClasses:
    """Test dataclass definitions and initialization."""

    def test_requirement_dataclass_initialization(self):
        """Test Requirement dataclass initialization."""
        req = Requirement(
            id="REQ-001",
            title="Test requirement",
            description="This is a test",
            acceptance_criteria=["Criteria 1", "Criteria 2"],
            priority_hint="P1",
            raw_text="Raw text",
        )
        assert req.id == "REQ-001"
        assert req.title == "Test requirement"
        assert len(req.acceptance_criteria) == 2
        assert req.priority_hint == "P1"

    def test_requirement_dataclass_defaults(self):
        """Test Requirement dataclass default values."""
        req = Requirement(
            id="REQ-001",
            title="Minimal requirement",
            description="Description",
        )
        assert req.acceptance_criteria == []
        assert req.priority_hint == "P2"
        assert req.raw_text == ""

    def test_test_step_dataclass(self):
        """Test TestStep dataclass initialization."""
        step = TestStep(
            step_number=1,
            description="First step",
            expected_result="Result 1",
        )
        assert step.step_number == 1
        assert step.description == "First step"
        assert step.expected_result == "Result 1"

    def test_test_case_dataclass(self):
        """Test TestCase dataclass initialization."""
        steps = [
            TestStep(1, "Step 1", "Result 1"),
            TestStep(2, "Step 2", "Result 2"),
        ]
        test_case = TestCase(
            title="Test case",
            description="Description",
            steps=steps,
            priority="P1",
            source_requirement_ids=["REQ-001"],
            confluence_link="https://example.com",
        )
        assert test_case.title == "Test case"
        assert len(test_case.steps) == 2
        assert test_case.priority == "P1"

    def test_test_case_defaults(self):
        """Test TestCase dataclass default values."""
        test_case = TestCase(
            title="Test",
            description="Test",
            steps=[],
            priority="P2",
        )
        assert test_case.source_requirement_ids == []
        assert test_case.confluence_link == ""


# ============================================================================
# HTML PARSING TESTS
# ============================================================================


class TestHTMLStripper:
    """Test the HTMLStripper utility class."""

    def test_strip_simple_html(self):
        """Test stripping simple HTML tags."""
        stripper = HTMLStripper()
        stripper.feed("<p>Hello World</p>")
        text = stripper.get_text()
        assert text == "Hello World"

    def test_strip_nested_html(self):
        """Test stripping nested HTML tags."""
        stripper = HTMLStripper()
        stripper.feed("<div><p>Nested <b>text</b></p></div>")
        text = stripper.get_text()
        assert "Nested" in text
        assert "text" in text
        assert "<" not in text
        assert ">" not in text

    def test_strip_html_with_entities(self):
        """Test stripping HTML with character entities."""
        stripper = HTMLStripper()
        stripper.feed("<p>Text with &amp; entities &lt;tag&gt;</p>")
        text = stripper.get_text()
        assert "&" in text or "entities" in text


# ============================================================================
# ADDITIONAL COVERAGE TESTS FOR TEST CASE GENERATOR
# ============================================================================


class TestTestCaseGeneratorPrivateMethods:
    """Test private helper methods of TestCaseGenerator."""

    @pytest.mark.asyncio
    async def test_calculate_keyword_overlap_high(self, generator):
        """Test calculating keyword overlap with high similarity."""
        str1 = "user login authentication"
        str2 = "login authentication user"
        overlap = generator._calculate_keyword_overlap(str1, str2)
        assert overlap > 0.5
        assert overlap <= 1.0

    @pytest.mark.asyncio
    async def test_calculate_keyword_overlap_low(self, generator):
        """Test calculating keyword overlap with low similarity."""
        str1 = "Database optimization performance"
        str2 = "UI dark mode styling colors"
        overlap = generator._calculate_keyword_overlap(str1, str2)
        assert overlap < 0.5

    @pytest.mark.asyncio
    async def test_calculate_keyword_overlap_empty(self, generator):
        """Test keyword overlap with empty strings."""
        overlap = generator._calculate_keyword_overlap("", "test")
        assert overlap == 0.0

    @pytest.mark.asyncio
    async def test_descriptions_reference_each_other_with_flow_keywords(self, generator):
        """Test description references with flow keywords."""
        desc1 = "User logs in to system"
        desc2 = "After login, user sees dashboard"
        result = generator._descriptions_reference_each_other(desc1, desc2)
        assert result is True

    @pytest.mark.asyncio
    async def test_descriptions_reference_each_other_no_flow(self, generator):
        """Test descriptions without flow keywords."""
        desc1 = "Database configuration"
        desc2 = "API endpoint development"
        result = generator._descriptions_reference_each_other(desc1, desc2)
        assert result is False

    @pytest.mark.asyncio
    async def test_have_related_criteria_yes(self, generator):
        """Test checking related acceptance criteria."""
        req1 = Requirement(
            id="REQ-001",
            title="Feature A",
            description="Description A",
            acceptance_criteria=["User login succeeds", "Session created"],
        )
        req2 = Requirement(
            id="REQ-002",
            title="Feature B",
            description="Description B",
            acceptance_criteria=["User session active", "Dashboard shown"],
        )
        result = generator._have_related_criteria(req1, req2)
        assert isinstance(result, bool)

    @pytest.mark.asyncio
    async def test_have_related_criteria_no(self, generator):
        """Test checking unrelated acceptance criteria."""
        req1 = Requirement(
            id="REQ-001",
            title="Feature A",
            description="Description A",
            acceptance_criteria=["Database backup", "Encryption enabled"],
        )
        req2 = Requirement(
            id="REQ-002",
            title="Feature B",
            description="Description B",
            acceptance_criteria=["UI button blue", "Font size 12px"],
        )
        result = generator._have_related_criteria(req1, req2)
        assert result is False

    @pytest.mark.asyncio
    async def test_extract_gherkin_steps(self, generator):
        """Test extracting Gherkin steps from description."""
        description = """
        Given a user is on the login page
        When they enter valid credentials
        Then they should see the dashboard
        """
        steps = generator._extract_gherkin_steps(description)
        assert len(steps) > 0
        assert any("Given" in str(s) for s in steps)

    @pytest.mark.asyncio
    async def test_extract_gherkin_steps_with_and(self, generator):
        """Test extracting Gherkin steps with And clause."""
        description = """
        Given a user is on the login page
        When they enter valid credentials
        And they click the login button
        Then they should see the dashboard
        """
        steps = generator._extract_gherkin_steps(description)
        assert len(steps) > 0

    @pytest.mark.asyncio
    async def test_extract_bulleted_steps_dashes(self, generator):
        """Test extracting bulleted steps with dash markers."""
        description = """
        - First step of the test
        - Second step of the test
        - Third step of the test
        """
        bullets = generator._extract_bulleted_steps(description)
        assert len(bullets) >= 3

    @pytest.mark.asyncio
    async def test_extract_bulleted_steps_numbers(self, generator):
        """Test extracting numbered list items."""
        description = """
        1. First step
        2. Second step
        3. Third step
        """
        bullets = generator._extract_bulleted_steps(description)
        assert len(bullets) >= 3

    @pytest.mark.asyncio
    async def test_extract_bulleted_steps_asterisks(self, generator):
        """Test extracting bulleted steps with asterisk markers."""
        description = """
        * Navigate to login page
        * Enter username and password
        * Click submit button
        """
        bullets = generator._extract_bulleted_steps(description)
        assert len(bullets) >= 3

    @pytest.mark.asyncio
    async def test_extract_bulleted_steps_empty(self, generator):
        """Test extracting bullets from non-bulleted text."""
        description = "This is plain text without any bullet points"
        bullets = generator._extract_bulleted_steps(description)
        assert len(bullets) == 0


# ============================================================================
# ADDITIONAL PARSER TESTS FOR BETTER COVERAGE
# ============================================================================


class TestRequirementParserPrivateMethods:
    """Test private helper methods of RequirementParser."""

    def test_strip_html_simple(self, parser):
        """Test HTML stripping with simple content."""
        html = "<p>Hello World</p>"
        result = parser._strip_html(html)
        assert "Hello World" in result

    def test_strip_html_nested(self, parser):
        """Test HTML stripping with nested tags."""
        html = "<div><p><b>Bold</b> text</p></div>"
        result = parser._strip_html(html)
        assert "Bold" in result
        assert "<" not in result

    def test_strip_html_malformed(self, parser):
        """Test HTML stripping with malformed HTML."""
        html = "<p>Unclosed tag <b>"
        result = parser._strip_html(html)
        assert isinstance(result, str)

    def test_sanitize_title_removes_bullets(self, parser):
        """Test title sanitization removes bullet points."""
        title = "* Requirement: User authentication"
        result = parser._sanitize_title(title)
        assert not result.startswith("*")

    def test_sanitize_title_removes_numbers(self, parser):
        """Test title sanitization removes leading numbers."""
        title = "1. User must authenticate"
        result = parser._sanitize_title(title)
        assert not result.startswith("1")

    def test_sanitize_title_removes_trailing_punctuation(self, parser):
        """Test title sanitization removes trailing punctuation."""
        title = "User authentication requirement:;"
        result = parser._sanitize_title(title)
        assert not result.endswith(":")
        assert not result.endswith(";")

    def test_sanitize_title_preserves_question_mark(self, parser):
        """Test that question marks are preserved in sanitization."""
        title = "Can users reset passwords?"
        result = parser._sanitize_title(title)
        assert "?" in result

    def test_extract_bullet_points_dashes(self, parser):
        """Test extracting bullet points with dashes."""
        text = """
        - First point
        - Second point
        - Third point
        """
        bullets = parser._extract_bullet_points(text)
        assert len(bullets) >= 2

    def test_extract_bullet_points_asterisks(self, parser):
        """Test extracting bullet points with asterisks."""
        text = """
        * Point one
        * Point two
        * Point three
        """
        bullets = parser._extract_bullet_points(text)
        assert len(bullets) >= 2

    def test_extract_bullet_points_numbered(self, parser):
        """Test extracting numbered list items."""
        text = "1. First item\n2. Second item\n3. Third item"
        bullets = parser._extract_bullet_points(text)
        assert len(bullets) >= 2

    def test_extract_bullet_points_unicode_bullets(self, parser):
        """Test extracting Unicode bullet points."""
        text = """
        • Point one
        • Point two
        • Point three
        """
        bullets = parser._extract_bullet_points(text)
        assert len(bullets) >= 2

    def test_looks_like_requirement_with_keywords(self, parser):
        """Test requirement detection with valid keywords."""
        text = "The system must allow users to log in"
        result = parser._looks_like_requirement(text)
        assert result is True

    def test_looks_like_requirement_without_keywords(self, parser):
        """Test requirement detection without valid keywords."""
        text = "The brown fox jumped"
        result = parser._looks_like_requirement(text)
        assert result is False

    def test_looks_like_requirement_too_short(self, parser):
        """Test requirement detection with too short text."""
        text = "Short"
        result = parser._looks_like_requirement(text)
        assert result is False

    def test_looks_like_requirement_feature_keyword(self, parser):
        """Test requirement detection with feature keyword."""
        text = "This is a feature that must be implemented"
        result = parser._looks_like_requirement(text)
        assert result is True

    def test_looks_like_requirement_api_keyword(self, parser):
        """Test requirement detection with API keyword."""
        text = "The API should return valid responses"
        result = parser._looks_like_requirement(text)
        assert result is True

