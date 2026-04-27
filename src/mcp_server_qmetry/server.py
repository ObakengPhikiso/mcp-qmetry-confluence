"""Core MCP server framework and tool management."""

import asyncio
import json
import sys
from typing import Any

import anyio
from mcp import types
from mcp.server import Server, ServerRequestContext

from mcp_server_qmetry.config import settings
from mcp_server_qmetry.tools.qmetry_tools import QMetryTools
from mcp_server_qmetry.tools.confluence_tools import ConfluenceTools


class QMetryConfluenceServer:
    """Main MCP server for QMetry and Confluence integration."""

    def __init__(self) -> None:
        """Initialize the MCP server."""
        self.server = Server("mcp-qmetry-confluence")
        self.qmetry_tools = QMetryTools()
        self.confluence_tools = ConfluenceTools()

        # Register handlers
        self.server.set_request_handler(types.Initialize, self._handle_initialize)
        self.server.set_request_handler(types.ListTools, self._handle_list_tools)
        self.server.set_request_handler(types.CallTool, self._handle_call_tool)

    async def _handle_initialize(
        self, request: types.Initialize
    ) -> types.InitializeResult:
        """Handle client initialization."""
        return types.InitializeResult(
            protocolVersion="2024-11-05",
            capabilities=types.ServerCapabilities(tools=types.ToolsCapability()),
            serverInfo=types.Implementation(
                name="mcp-qmetry-confluence",
                version="0.1.0",
            ),
        )

    async def _handle_list_tools(
        self, request: types.ListTools
    ) -> types.ListToolsResult:
        """List all available tools."""
        tools = []

        # QMetry tools
        tools.extend([
            types.Tool(
                name="create_test_case",
                description="Create a new test case in Jira Qmetry",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "projectKey": {
                            "type": "string",
                            "description": "Jira project key (e.g., 'DEMO')",
                        },
                        "summary": {
                            "type": "string",
                            "description": "Test case title",
                        },
                        "description": {
                            "type": "string",
                            "description": "Detailed description of the test",
                        },
                        "testSteps": {
                            "type": "array",
                            "description": "Array of test steps",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "step": {
                                        "type": "string",
                                        "description": "Step description",
                                    },
                                    "expectedResult": {
                                        "type": "string",
                                        "description": "Expected result for this step",
                                    },
                                },
                                "required": ["step"],
                            },
                        },
                    },
                    "required": ["projectKey", "summary"],
                },
            ),
            types.Tool(
                name="log_execution",
                description="Log test execution result in Jira Qmetry",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "testCaseKey": {
                            "type": "string",
                            "description": "QMetry test case key (e.g., 'QTM-T1')",
                        },
                        "status": {
                            "type": "string",
                            "enum": ["PASS", "FAIL", "SKIP"],
                            "description": "Execution result status",
                        },
                        "executedBy": {
                            "type": "string",
                            "description": "Username or 'automated' (default: 'automated')",
                        },
                        "executionNotes": {
                            "type": "string",
                            "description": "Notes about test execution",
                        },
                        "defectKey": {
                            "type": "string",
                            "description": "Linked Jira defect key",
                        },
                    },
                    "required": ["testCaseKey", "status"],
                },
            ),
            types.Tool(
                name="search_tests",
                description="Search for test cases in Jira Qmetry",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search keyword",
                        },
                        "projectKey": {
                            "type": "string",
                            "description": "Filter by project key (optional)",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum results to return (default: 10)",
                            "default": 10,
                        },
                    },
                    "required": ["query"],
                },
            ),
        ])

        # Confluence tools
        tools.extend([
            types.Tool(
                name="search_confluence",
                description="Search for content in Confluence",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search keyword or CQL query",
                        },
                        "spaceKey": {
                            "type": "string",
                            "description": "Filter by space key (optional)",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum results to return (default: 10)",
                            "default": 10,
                        },
                    },
                    "required": ["query"],
                },
            ),
            types.Tool(
                name="create_confluence_page",
                description="Create a new page in Confluence",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "title": {
                            "type": "string",
                            "description": "Page title",
                        },
                        "spaceKey": {
                            "type": "string",
                            "description": "Target space key",
                        },
                        "content": {
                            "type": "string",
                            "description": "Page content in HTML storage format",
                        },
                        "parentId": {
                            "type": "string",
                            "description": "Parent page ID for hierarchy (optional)",
                        },
                    },
                    "required": ["title", "spaceKey", "content"],
                },
            ),
            types.Tool(
                name="generate_tests_from_confluence",
                description="Generate test cases from Confluence requirements using template-based generation with flexible scoping and auto-assigned priorities (P0-P3)",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "confluence_page_id": {
                            "type": "string",
                            "description": "Confluence page ID or URL to extract requirements from",
                        },
                        "project_key": {
                            "type": "string",
                            "description": "Qmetry project key where test cases will be created",
                        },
                        "auto_create": {
                            "type": "boolean",
                            "description": "If true, automatically create test cases in Qmetry. If false, return preview only.",
                            "default": False,
                        },
                        "combine_threshold": {
                            "type": "integer",
                            "description": "Max requirements to combine into one test case (default: 3)",
                            "default": 3,
                        },
                    },
                    "required": ["confluence_page_id", "project_key"],
                },
            ),
        ])

        # Reporting tool
        tools.append(
            types.Tool(
                name="generate_test_report",
                description="Generate test execution report",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "projectKey": {
                            "type": "string",
                            "description": "QMetry project key",
                        },
                        "startDate": {
                            "type": "string",
                            "description": "Report start date (YYYY-MM-DD, optional)",
                        },
                        "endDate": {
                            "type": "string",
                            "description": "Report end date (YYYY-MM-DD, optional)",
                        },
                        "includePassedTests": {
                            "type": "boolean",
                            "description": "Include passed tests (default: true)",
                            "default": True,
                        },
                        "publishToConfluence": {
                            "type": "boolean",
                            "description": "Publish report as Confluence page (default: false)",
                            "default": False,
                        },
                        "confluenceSpaceKey": {
                            "type": "string",
                            "description": "Target Confluence space key if publishing",
                        },
                    },
                    "required": ["projectKey"],
                },
            )
        )

        return types.ListToolsResult(tools=tools)

    async def _handle_call_tool(
        self, request: types.CallTool
    ) -> types.CallToolResult:
        """Handle tool calls from client."""
        tool_name = request.name
        arguments = request.arguments or {}

        try:
            result = None

            # QMetry tools
            if tool_name == "create_test_case":
                result = await self.qmetry_tools.create_test_case(arguments)
            elif tool_name == "log_execution":
                result = await self.qmetry_tools.log_execution(arguments)
            elif tool_name == "search_tests":
                result = await self.qmetry_tools.search_tests(arguments)

            # Confluence tools
            elif tool_name == "search_confluence":
                result = await self.confluence_tools.search_confluence(arguments)
            elif tool_name == "create_confluence_page":
                result = await self.confluence_tools.create_confluence_page(arguments)
            elif tool_name == "generate_tests_from_confluence":
                result = await self.confluence_tools.generate_tests_from_confluence(arguments)

            # Reporting
            elif tool_name == "generate_test_report":
                result = await self.qmetry_tools.generate_test_report(arguments)

            else:
                return types.CallToolResult(
                    content=[
                        types.TextContent(
                            type="text",
                            text=f"Unknown tool: {tool_name}",
                        )
                    ],
                    isError=True,
                )

            # Return result
            if isinstance(result, dict):
                result_text = json.dumps(result, indent=2)
            else:
                result_text = str(result)

            return types.CallToolResult(
                content=[types.TextContent(type="text", text=result_text)]
            )

        except ValueError as e:
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=f"Invalid arguments: {e}")],
                isError=True,
            )
        except Exception as e:
            error_msg = f"Tool execution failed: {e}"
            if settings.debug:
                import traceback
                error_msg += f"\n{traceback.format_exc()}"
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=error_msg)],
                isError=True,
            )

    async def run(self) -> None:
        """Run the MCP server."""
        from mcp.server.stdio import stdio_server

        async with stdio_server() as streams:
            await self.server.run(
                streams[0],
                streams[1],
                self.server.create_initialization_options(),
            )
