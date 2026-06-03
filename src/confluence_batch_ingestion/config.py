from functools import cached_property
import json
import os
from typing import Any

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Confluence MCP Batch Ingestion"
    debug: bool = Field(default=False, alias="DEBUG")

    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    db_host: str = Field(default="localhost", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_name: str = Field(default="confluence_ingestion", alias="DB_NAME")
    db_user: str = Field(default="postgres", alias="DB_USER")
    db_password: str = Field(default="postgres", alias="DB_PASSWORD")

    mcp_url: str = Field(default="http://127.0.0.1:8007/mcp", alias="MCP_URL")
    mcp_timeout_seconds: int = Field(default=30, alias="MCP_TIMEOUT_SECONDS")
    mcp_max_retries: int = Field(default=3, alias="MCP_MAX_RETRIES")

    sync_schedule_cron: str = Field(default="0 2 * * *", alias="SYNC_SCHEDULE_CRON")
    sync_batch_size: int = Field(default=100, alias="SYNC_BATCH_SIZE")
    max_page_depth: int = Field(default=10, alias="MAX_PAGE_DEPTH")
    continue_on_error: bool = Field(default=True, alias="CONTINUE_ON_ERROR")
    retry_failed_pages: bool = Field(default=True, alias="RETRY_FAILED_PAGES")
    enable_permissions_ingestion: bool = Field(default=True, alias="ENABLE_PERMISSIONS_INGESTION")

    store_raw_payloads: bool = Field(default=True, alias="STORE_RAW_PAYLOADS")
    tool_map_json: str | None = Field(default=None, alias="MCP_TOOL_MAP_JSON")

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url:
            return self.database_url

        from urllib.parse import quote_plus

        encoded_password = quote_plus(self.db_password)
        return (
            f"postgresql+psycopg2://{self.db_user}:{encoded_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @cached_property
    def mcp_tool_map(self) -> dict[str, str]:
        default_map: dict[str, str] = {
            "get_current_user": "get_current_user",
            "search_users": "search_users",
            "get_user_by_key": "get_user_by_key",
            "get_user_by_account_id": "get_user_by_account_id",
            "list_spaces": "list_spaces",
            "list_space_pages": "list_space_pages",
            "get_page_children": "get_page_children",
            "get_page": "get_page",
            "list_page_footer_comments": "list_page_footer_comments",
            "list_page_attachments": "list_page_attachments",
        }

        if self.enable_permissions_ingestion:
            default_map.update(
                {
                    "list_space_permissions": "list_space_permissions",
                    "list_page_permissions": "list_page_permissions",
                }
            )

        if not self.tool_map_json:
            return default_map

        try:
            loaded = json.loads(self.tool_map_json)
        except json.JSONDecodeError:
            return default_map

        if not isinstance(loaded, dict):
            return default_map

        merged = default_map.copy()
        for key, value in loaded.items():
            if isinstance(key, str) and isinstance(value, str) and value.strip():
                merged[key] = value.strip()
        return merged


settings = Settings()
