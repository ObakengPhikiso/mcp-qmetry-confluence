"""QMetry-specific HTTP client and utilities."""

import asyncio
from typing import Any, Optional

import httpx

from mcp_server_qmetry.config import settings


class QMetryClient:
    """HTTP client for Jira Qmetry API interactions."""

    def __init__(self) -> None:
        """Initialize QMetry client."""
        self.base_url = settings.qmetry_base_url.rstrip("/")
        self.api_token = settings.qmetry_api_token
        self.timeout = settings.request_timeout
        self.max_retries = settings.max_retries

    def _get_headers(self) -> dict[str, str]:
        """Get request headers with authentication."""
        return {
            "apiKey": self.api_token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _request(
        self,
        method: str,
        endpoint: str,
        json_data: Optional[dict[str, Any]] = None,
        retries: int = 0,
    ) -> dict[str, Any]:
        """Make authenticated HTTP request with retry logic."""
        url = f"{self.base_url}{endpoint}"
        headers = self._get_headers()

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.request(
                    method,
                    url,
                    json=json_data,
                    headers=headers,
                )
                response.raise_for_status()
                return response.json() if response.text else {}
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429 and retries < self.max_retries:
                    # Rate limited - retry with exponential backoff
                    wait_time = 2 ** retries
                    await asyncio.sleep(wait_time)
                    return await self._request(
                        method, endpoint, json_data, retries + 1
                    )
                raise

    async def create_test_case(
        self,
        project_key: str,
        summary: str,
        description: str = "",
        test_steps: Optional[list[dict[str, str]]] = None,
    ) -> dict[str, Any]:
        """Create a test case in QMetry."""
        payload = {
            "projectKey": project_key,
            "summary": summary,
            "description": description,
            "testSteps": test_steps or [],
        }
        return await self._request("POST", "/v2/testcases", payload)

    async def create_test_cases_batch(
        self,
        test_cases: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Create multiple test cases in QMetry.
        
        Args:
            test_cases: List of test case payloads, each containing:
                - projectKey: Project key
                - summary: Test case title
                - description: Test case description
                - testSteps: List of test steps
                - (optional) confluence_link, source_requirements, source_page_id
        
        Returns:
            {
                "created_ids": [...],  # List of successfully created test case IDs
                "created_count": int,  # Number of successfully created test cases
                "failed_count": int,   # Number of failed test cases
                "errors": [...]        # List of error details for failed cases
            }
        """
        created_ids = []
        errors = []
        
        for idx, test_case in enumerate(test_cases):
            try:
                result = await self._request("POST", "/v2/testcases", test_case)
                
                # Extract test case ID from response
                test_case_id = result.get("id") or result.get("key")
                if test_case_id:
                    created_ids.append(test_case_id)
                else:
                    errors.append({
                        "index": idx,
                        "summary": test_case.get("summary", "Unknown"),
                        "error": "No ID returned in response",
                        "response": result
                    })
            except httpx.HTTPStatusError as e:
                # Per-test-case HTTP errors (e.g., validation errors)
                errors.append({
                    "index": idx,
                    "summary": test_case.get("summary", "Unknown"),
                    "error": f"HTTP {e.response.status_code}: {e.response.text}",
                })
            except Exception as e:
                # Other per-test-case errors
                errors.append({
                    "index": idx,
                    "summary": test_case.get("summary", "Unknown"),
                    "error": str(e),
                })
        
        return {
            "created_ids": created_ids,
            "created_count": len(created_ids),
            "failed_count": len(errors),
            "errors": errors,
        }

    async def log_execution(
        self,
        test_case_key: str,
        status: str,
        executed_by: str = "automated",
        execution_notes: str = "",
        defect_key: Optional[str] = None,
    ) -> dict[str, Any]:
        """Log test execution result."""
        payload = {
            "testCaseKey": test_case_key,
            "status": status,
            "executedBy": executed_by,
            "executionNotes": execution_notes,
        }
        if defect_key:
            payload["issueKey"] = defect_key
        return await self._request("POST", "/v2/testexecutions", payload)

    async def search_tests(
        self,
        query: str,
        project_key: Optional[str] = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Search for test cases."""
        # QMetry uses CQL-like search syntax
        filters = [f'summary~"{query}"']
        if project_key:
            filters.append(f'project="{project_key}"')

        cql = " AND ".join(filters)
        params = {"query": cql, "maxResults": limit}

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                f"{self.base_url}/v2/search",
                params=params,
                headers=self._get_headers(),
            )
            response.raise_for_status()
            return response.json()
