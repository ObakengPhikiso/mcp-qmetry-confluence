"""Tool handlers for Confluence operations."""

import logging
from typing import Any

from mcp_server_qmetry.confluence_client import ConfluenceClient
from mcp_server_qmetry.requirement_parser import RequirementParser
from mcp_server_qmetry.test_case_generator import TestCaseGenerator
from mcp_server_qmetry.tools.qmetry_tools import QMetryTools
from mcp_server_qmetry.config import settings

logger = logging.getLogger(__name__)


class ConfluenceTools:
    """Handler class for Confluence-related MCP tools."""

    def __init__(self) -> None:
        """Initialize Confluence tools."""
        self.client = ConfluenceClient()
        self.parser = RequirementParser(debug=settings.debug)
        self.generator = TestCaseGenerator(debug=settings.debug)
        self.qmetry_tools = QMetryTools()

    async def search_confluence(self, args: dict[str, Any]) -> dict[str, Any]:
        """Search for content in Confluence."""
        query = args.get("query")
        if not query:
            raise ValueError("query is required")

        space_key = args.get("spaceKey")
        limit = args.get("limit", 10)

        result = await self.client.search(
            query=query,
            space_key=space_key,
            limit=limit,
        )
        return result

    async def create_confluence_page(
        self, args: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a page in Confluence."""
        title = args.get("title")
        space_key = args.get("spaceKey")
        content = args.get("content")

        if not title:
            raise ValueError("title is required")
        if not space_key:
            raise ValueError("spaceKey is required")
        if not content:
            raise ValueError("content is required")

        parent_id = args.get("parentId")

        result = await self.client.create_page(
            title=title,
            space_key=space_key,
            content=content,
            parent_id=parent_id,
        )
        return result

    async def generate_tests_from_confluence(
        self, args: dict[str, Any]
    ) -> dict[str, Any]:
        """Generate test cases from Confluence requirements.

        Args:
            confluence_page_id: Confluence page ID or URL to extract requirements from
            project_key: Qmetry project key where test cases will be created
            auto_create: If true, automatically create test cases in Qmetry (default: false)
            combine_threshold: Max requirements to combine into one test case (default: 3)

        Returns:
            {
                "status": "success",
                "requirements_found": int,
                "test_cases_generated": int,
                "test_cases": [...],  # List of test cases
                "qmetry_created": int,  # If auto_create=true
                "qmetry_failed": int,  # If auto_create=true
                "created_ids": [...],  # If auto_create=true
                "errors": [...],  # If auto_create=true and failures occurred
                "preview": bool,
                "message": str
            }
        """
        confluence_page_id = args.get("confluence_page_id")
        project_key = args.get("project_key")
        auto_create = args.get("auto_create", False)
        combine_threshold = args.get("combine_threshold", 3)

        if not confluence_page_id:
            raise ValueError("confluence_page_id is required")
        if not project_key:
            raise ValueError("project_key is required")

        if settings.debug:
            logger.debug(
                f"Starting test generation: page={confluence_page_id}, "
                f"project={project_key}, auto_create={auto_create}"
            )

        # Fetch Confluence page
        page_data = None
        confluence_page_id_extracted = None
        confluence_link = None
        try:
            page_data = await self.client.get_page(confluence_page_id)
            if settings.debug:
                logger.debug(f"Fetched page: {page_data.get('title', 'Unknown')}")

            # Extract page ID and construct confluence link
            confluence_page_id_extracted = page_data.get("id")
            if confluence_page_id_extracted:
                # Construct link from base URL and page ID
                confluence_base = settings.confluence_base_url.rstrip("/")
                confluence_link = f"{confluence_base}/pages/{confluence_page_id_extracted}"
                if settings.debug:
                    logger.debug(f"Confluence link: {confluence_link}")
        except Exception as e:
            error_msg = f"Failed to fetch Confluence page: {e}"
            logger.error(error_msg)
            return {
                "status": "error",
                "message": error_msg,
                "requirements_found": 0,
                "test_cases_generated": 0,
            }

        # Extract page content
        page_content = ""
        try:
            body = page_data.get("body", {})
            storage = body.get("storage", {})
            page_content = storage.get("value", "")
        except (KeyError, TypeError):
            logger.warning("Could not extract page content from response")

        if not page_content:
            return {
                "status": "error",
                "message": "Confluence page has no content",
                "requirements_found": 0,
                "test_cases_generated": 0,
            }

        # Parse requirements
        requirements = []
        try:
            # Try structured format first
            structured_reqs = await self.parser.parse_structured_format(page_content)
            if structured_reqs:
                requirements = structured_reqs
                if settings.debug:
                    logger.debug(f"Parsed {len(requirements)} structured requirements")
            else:
                # Fall back to raw format
                raw_reqs = await self.parser.parse_raw_content(page_content)
                requirements = raw_reqs
                if settings.debug:
                    logger.debug(f"Parsed {len(requirements)} raw requirements")
        except Exception as e:
            error_msg = f"Failed to parse requirements: {e}"
            logger.error(error_msg)
            return {
                "status": "error",
                "message": error_msg,
                "requirements_found": 0,
                "test_cases_generated": 0,
            }

        if not requirements:
            return {
                "status": "success",
                "message": "No requirements found in Confluence page",
                "requirements_found": 0,
                "test_cases_generated": 0,
                "test_cases": [],
                "preview": not auto_create,
                "qmetry_created": 0 if auto_create else None,
            }

        # Generate test cases
        try:
            test_cases = await self.generator.generate_test_cases(
                requirements=requirements,
                combine_threshold=combine_threshold,
            )
            if settings.debug:
                logger.debug(f"Generated {len(test_cases)} test cases")
        except Exception as e:
            error_msg = f"Failed to generate test cases: {e}"
            logger.error(error_msg)
            return {
                "status": "error",
                "message": error_msg,
                "requirements_found": len(requirements),
                "test_cases_generated": 0,
            }

        # Assign priorities and add confluence link
        for test_case in test_cases:
            try:
                test_case.priority = await self.generator.assign_priority(test_case)
                if settings.debug:
                    logger.debug(
                        f"Assigned priority {test_case.priority} to: {test_case.title}"
                    )
            except Exception as e:
                logger.warning(f"Failed to assign priority: {e}")
                test_case.priority = "P2"

            # Add confluence link for traceability
            if confluence_link:
                test_case.confluence_link = confluence_link

        # Build response with test cases
        test_cases_response = []
        for tc in test_cases:
            steps = []
            for step in tc.steps:
                steps.append(
                    {
                        "step_number": step.step_number,
                        "description": step.description,
                        "expected_result": step.expected_result,
                    }
                )

            test_case_entry = {
                "title": tc.title,
                "description": tc.description,
                "priority": tc.priority,
                "steps": steps,
                "source_requirement_ids": tc.source_requirement_ids,
            }

            # Include confluence link if available
            if tc.confluence_link:
                test_case_entry["confluence_link"] = tc.confluence_link

            test_cases_response.append(test_case_entry)

        # Create in Qmetry if auto_create is true
        qmetry_created = 0
        qmetry_failed = 0
        created_ids = []
        creation_errors = []
        
        if auto_create:
            # Build batch payload
            batch_payloads = []
            for tc in test_cases:
                steps = []
                for step in tc.steps:
                    steps.append(
                        {
                            "step": step.description,
                            "expectedResult": step.expected_result,
                        }
                    )

                # Build test case payload with confluence linkage
                payload = {
                    "projectKey": project_key,
                    "summary": tc.title,
                    "description": tc.description,
                    "testSteps": steps,
                }

                # Add confluence link and source requirements for traceability
                if tc.confluence_link:
                    payload["confluence_link"] = tc.confluence_link
                if tc.source_requirement_ids:
                    payload["source_requirements"] = tc.source_requirement_ids
                if confluence_page_id_extracted:
                    payload["source_page_id"] = confluence_page_id_extracted

                batch_payloads.append(payload)

            # Create test cases in batch
            try:
                batch_result = await self.qmetry_tools.client.create_test_cases_batch(
                    batch_payloads
                )
                
                qmetry_created = batch_result.get("created_count", 0)
                qmetry_failed = batch_result.get("failed_count", 0)
                created_ids = batch_result.get("created_ids", [])
                creation_errors = batch_result.get("errors", [])
                
                if settings.debug:
                    logger.debug(
                        f"Batch creation complete: {qmetry_created} created, "
                        f"{qmetry_failed} failed"
                    )
                    
                # Log individual failures
                for error in creation_errors:
                    logger.warning(
                        f"Failed to create test case '{error.get('summary')}': "
                        f"{error.get('error')}"
                    )
                    
            except Exception as e:
                # Network errors or other critical failures
                logger.error(f"Error creating test cases in Qmetry: {e}")
                raise

        result = {
            "status": "success",
            "message": f"Generated {len(test_cases)} test cases from {len(requirements)} requirements",
            "requirements_found": len(requirements),
            "test_cases_generated": len(test_cases),
            "test_cases": test_cases_response,
            "preview": not auto_create,
            "confluence_link": confluence_link,
            "traceability": "Test cases linked to Confluence page for requirement tracking" if confluence_link else None,
        }
        
        # Add QMetry creation results if auto_create was used
        if auto_create:
            result["qmetry_created"] = qmetry_created
            result["qmetry_failed"] = qmetry_failed
            result["created_ids"] = created_ids
            if creation_errors:
                result["errors"] = creation_errors
        else:
            result["qmetry_created"] = None
            
        return result
