"""Tool handlers for QMetry operations."""

from typing import Any, Optional

from mcp_server_qmetry.qmetry_client import QMetryClient


class QMetryTools:
    """Handler class for QMetry-related MCP tools."""

    def __init__(self) -> None:
        """Initialize QMetry tools."""
        self.client = QMetryClient()

    async def create_test_case(self, args: dict[str, Any]) -> dict[str, Any]:
        """Create a test case in QMetry."""
        # Validate required arguments
        project_key = args.get("projectKey")
        summary = args.get("summary")

        if not project_key:
            raise ValueError("projectKey is required")
        if not summary:
            raise ValueError("summary is required")

        description = args.get("description", "")
        test_steps = args.get("testSteps", [])

        # Call QMetry API
        result = await self.client.create_test_case(
            project_key=project_key,
            summary=summary,
            description=description,
            test_steps=test_steps,
        )
        return result

    async def log_execution(self, args: dict[str, Any]) -> dict[str, Any]:
        """Log test execution result."""
        test_case_key = args.get("testCaseKey")
        status = args.get("status")

        if not test_case_key:
            raise ValueError("testCaseKey is required")
        if not status:
            raise ValueError("status is required")
        if status not in ["PASS", "FAIL", "SKIP"]:
            raise ValueError("status must be PASS, FAIL, or SKIP")

        executed_by = args.get("executedBy", "automated")
        execution_notes = args.get("executionNotes", "")
        defect_key = args.get("defectKey")

        result = await self.client.log_execution(
            test_case_key=test_case_key,
            status=status,
            executed_by=executed_by,
            execution_notes=execution_notes,
            defect_key=defect_key,
        )
        return result

    async def search_tests(self, args: dict[str, Any]) -> dict[str, Any]:
        """Search for test cases."""
        query = args.get("query")
        if not query:
            raise ValueError("query is required")

        project_key = args.get("projectKey")
        limit = args.get("limit", 10)

        result = await self.client.search_tests(
            query=query,
            project_key=project_key,
            limit=limit,
        )
        return result

    async def generate_test_report(self, args: dict[str, Any]) -> dict[str, Any]:
        """Generate test execution report."""
        project_key = args.get("projectKey")
        if not project_key:
            raise ValueError("projectKey is required")

        # For MVP, return a structured report object
        start_date = args.get("startDate")
        end_date = args.get("endDate")
        include_passed = args.get("includePassedTests", True)
        publish_to_confluence = args.get("publishToConfluence", False)
        confluence_space_key = args.get("confluenceSpaceKey")

        if publish_to_confluence and not confluence_space_key:
            raise ValueError(
                "confluenceSpaceKey is required when publishToConfluence is true"
            )

        # Build report
        report = {
            "projectKey": project_key,
            "startDate": start_date,
            "endDate": end_date,
            "includePassedTests": include_passed,
            "generatedAt": "2024-04-27T21:30:00Z",
            "summary": {
                "totalTests": 0,
                "passedTests": 0,
                "failedTests": 0,
                "skippedTests": 0,
                "passRate": 0.0,
            },
            "testCases": [],
        }

        if publish_to_confluence:
            report["confluencePageId"] = None  # Would be set after creating page

        return report
