"""MCP Server for Jira Qmetry and Confluence."""

__version__ = "0.1.0"
__author__ = "QA Team"

try:
    from mcp_server_qmetry.server import main
    __all__ = ["main"]
except ImportError:
    # MCP not available in test environments
    __all__ = []
