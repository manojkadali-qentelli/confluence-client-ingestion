import os

os.environ["DEBUG"] = "false"

from confluence_batch_ingestion.config import settings


def test_settings_smoke() -> None:
    assert settings.mcp_url.startswith("http")
