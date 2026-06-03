from __future__ import annotations

import argparse
import json
import logging
import sys

from sqlalchemy.exc import OperationalError

from .config import settings
from .sync_service import ConfluenceSyncService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Confluence MCP batch ingestion")
    parser.add_argument("--mcp-url", default=settings.mcp_url, help="Confluence MCP HTTP endpoint")
    parser.add_argument("--database-url", default=settings.database_url, help="Override the PostgreSQL connection string")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    try:
        service = ConfluenceSyncService(mcp_url=args.mcp_url, database_url=args.database_url)
        result = service.sync()
        print(json.dumps(result, indent=2, default=str))
    except OperationalError as exc:
        print(
            "PostgreSQL is not reachable. Start a database on localhost:5432 or set DATABASE_URL to a live Postgres instance.",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
