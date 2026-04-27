"""MCP server entry point."""

import asyncio
import os
import sys

from mcp_server_qmetry.server import QMetryConfluenceServer


def main() -> int:
    """Main entry point for the MCP server."""
    try:
        server = QMetryConfluenceServer()
        asyncio.run(server.run())
        return 0
    except KeyboardInterrupt:
        print("Server stopped.", file=sys.stderr)
        return 0
    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
