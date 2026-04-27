"""Confluence HTTP client for API interactions."""

import base64
from typing import Any, Optional

import httpx

from mcp_server_qmetry.config import settings


class ConfluenceClient:
    """HTTP client for Confluence API interactions."""

    def __init__(self) -> None:
        """Initialize Confluence client."""
        self.base_url = settings.confluence_base_url.rstrip("/")
        self.user_email = settings.confluence_user_email
        self.api_token = settings.confluence_api_token
        self.timeout = settings.request_timeout

    def _get_auth(self) -> tuple[str, str]:
        """Get basic auth credentials."""
        return (self.user_email, self.api_token)

    def _get_headers(self) -> dict[str, str]:
        """Get request headers."""
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _request(
        self,
        method: str,
        endpoint: str,
        json_data: Optional[dict[str, Any]] = None,
        params: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Make authenticated HTTP request."""
        url = f"{self.base_url}/rest/api/content{endpoint}"
        headers = self._get_headers()
        auth = self._get_auth()

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.request(
                method,
                url,
                json=json_data,
                params=params,
                headers=headers,
                auth=auth,
            )
            response.raise_for_status()
            return response.json() if response.text else {}

    async def search(
        self,
        query: str,
        space_key: Optional[str] = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Search for content in Confluence."""
        cql = query
        if space_key:
            cql = f"space={space_key} AND ({query})"

        params = {"cql": cql, "limit": limit}
        return await self._request("GET", "/search", params=params)

    async def create_page(
        self,
        title: str,
        space_key: str,
        content: str,
        parent_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Create a page in Confluence."""
        payload = {
            "type": "page",
            "title": title,
            "space": {"key": space_key},
            "body": {"storage": {"value": content, "representation": "storage"}},
        }
        if parent_id:
            payload["ancestors"] = [{"id": parent_id}]

        return await self._request("POST", "", payload)

    async def get_page(self, page_id: str) -> dict[str, Any]:
        """Get page details."""
        endpoint = f"/{page_id}"
        params = {"expand": "body.storage,version"}
        return await self._request("GET", endpoint, params=params)

    async def update_page(
        self,
        page_id: str,
        title: str,
        content: str,
        version: int,
    ) -> dict[str, Any]:
        """Update an existing page."""
        endpoint = f"/{page_id}"
        payload = {
            "type": "page",
            "title": title,
            "body": {"storage": {"value": content, "representation": "storage"}},
            "version": {"number": version + 1},
        }
        return await self._request("PUT", endpoint, payload)
