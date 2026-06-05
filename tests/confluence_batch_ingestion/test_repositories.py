from __future__ import annotations

from unittest.mock import MagicMock

from confluence_batch_ingestion.models import ConfluencePage
from confluence_batch_ingestion.repositories import ConfluenceRepository


def test_upsert_page_skips_unchanged_row_updates() -> None:
    session = MagicMock()
    existing = ConfluencePage(
        id="page-db-id",
        confluence_page_id="page-1",
        space_id="space-1",
        parent_page_id=None,
        author_user_id=None,
        title="Home",
        status="current",
        version_number=3,
        hierarchy_level=0,
        position=1,
        body_storage="<p>Home</p>",
        read_permission_user_names=["Alice Example", "Bob Example"],
        raw_payload={"id": "page-1", "title": "Home"},
    )
    session.scalar.return_value = existing

    repository = ConfluenceRepository(session)
    data = {
        "confluence_page_id": "page-1",
        "space_id": "space-1",
        "parent_page_id": None,
        "author_user_id": None,
        "title": "Home",
        "status": "current",
        "version_number": 3,
        "hierarchy_level": 0,
        "position": 1,
        "body_storage": "<p>Home</p>",
        "read_permission_user_names": ["Alice Example", "Bob Example"],
        "raw_payload": {"id": "page-1", "title": "Home"},
    }

    result = repository.upsert_page(data)

    assert result is existing
    session.flush.assert_not_called()


def test_upsert_page_updates_when_values_change() -> None:
    session = MagicMock()
    existing = ConfluencePage(
        id="page-db-id",
        confluence_page_id="page-1",
        space_id="space-1",
        parent_page_id=None,
        author_user_id=None,
        title="Home",
        status="current",
        version_number=3,
        hierarchy_level=0,
        position=1,
        body_storage="<p>Home</p>",
        read_permission_user_names=["Alice Example"],
        raw_payload={"id": "page-1", "title": "Home"},
    )
    session.scalar.return_value = existing

    repository = ConfluenceRepository(session)
    data = {
        "confluence_page_id": "page-1",
        "space_id": "space-1",
        "parent_page_id": None,
        "author_user_id": None,
        "title": "Home updated",
        "status": "current",
        "version_number": 4,
        "hierarchy_level": 0,
        "position": 1,
        "body_storage": "<p>Home updated</p>",
        "read_permission_user_names": ["Alice Example", "Bob Example"],
        "raw_payload": {"id": "page-1", "title": "Home updated"},
    }

    result = repository.upsert_page(data)

    assert result.title == "Home updated"
    assert result.version_number == 4
    assert result.body_storage == "<p>Home updated</p>"
    assert result.read_permission_user_names == ["Alice Example", "Bob Example"]
    session.flush.assert_not_called()
