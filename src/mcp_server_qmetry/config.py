"""Configuration and environment variable management."""

import os
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings from environment variables."""

    # QMetry Configuration
    qmetry_api_token: str = os.getenv("QMETRY_API_TOKEN", "")
    qmetry_base_url: str = os.getenv(
        "QMETRY_BASE_URL", "https://qtmcloud.qmetry.com/rest/api"
    )

    # Confluence Configuration
    confluence_user_email: str = os.getenv("CONFLUENCE_USER_EMAIL", "")
    confluence_api_token: str = os.getenv("CONFLUENCE_API_TOKEN", "")
    confluence_base_url: str = os.getenv(
        "CONFLUENCE_BASE_URL", "https://yoursite.atlassian.net/wiki"
    )

    # Server Configuration
    debug: bool = os.getenv("MCP_SERVER_DEBUG", "false").lower() == "true"
    request_timeout: int = int(os.getenv("MCP_REQUEST_TIMEOUT", "30"))
    max_retries: int = int(os.getenv("MCP_MAX_RETRIES", "3"))

    class Config:
        """Pydantic config."""

        env_file = ".env"
        case_sensitive = False

    def validate_qmetry(self) -> Optional[str]:
        """Validate QMetry configuration. Returns error message if invalid."""
        if not self.qmetry_api_token:
            return "QMETRY_API_TOKEN not set"
        if not self.qmetry_base_url:
            return "QMETRY_BASE_URL not set"
        return None

    def validate_confluence(self) -> Optional[str]:
        """Validate Confluence configuration. Returns error message if invalid."""
        if not self.confluence_user_email:
            return "CONFLUENCE_USER_EMAIL not set"
        if not self.confluence_api_token:
            return "CONFLUENCE_API_TOKEN not set"
        if not self.confluence_base_url:
            return "CONFLUENCE_BASE_URL not set"
        return None


# Singleton settings instance
settings = Settings()
