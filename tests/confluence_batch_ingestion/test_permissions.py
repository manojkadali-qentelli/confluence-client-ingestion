from __future__ import annotations

import os

os.environ["DEBUG"] = "false"

from confluence_batch_ingestion.traverser import ConfluenceTraverser
from confluence_batch_ingestion.transformer import ConfluenceTransformer


class _FakeClient:
    def __init__(self) -> None:
        self.lookups: list[str] = []

    def resolve_user_display_name(self, identifier: str) -> str | None:
        self.lookups.append(identifier)
        return {
            "user-1": "Alice Example",
            "user-3": "Bob Example",
        }.get(identifier)


def test_normalize_permission_handles_nested_space_permissions_payload() -> None:
    transformer = ConfluenceTransformer()
    payload = {
        "id": "1114131",
        "principal": {
            "type": "user",
            "id": "6113a3f23900e6007059e477",
        },
        "operation": {
            "key": "read",
            "targetType": "space",
        },
    }

    normalized = transformer.normalize_permission(payload, "space", "1114114")

    assert normalized["confluence_permission_id"] == "1114131"
    assert normalized["principal_type"] == "user"
    assert normalized["principal_identifier"] == "6113a3f23900e6007059e477"
    assert normalized["permission_name"] == "read"
    assert normalized["target_type"] == "space"


def test_normalize_resource_read_permission_user_names() -> None:
    transformer = ConfluenceTransformer()

    space_payload = transformer.normalize_space(
        {
            "id": "1114114",
            "read_permission_user_names": ["Alice Example", "Alice Example", "Bob Example"],
        }
    )
    page_payload = transformer.normalize_page(
        {
            "id": "2222222",
            "read_permission_user_names": ["Carol Example", "", "Carol Example"],
        },
        "1114114",
    )

    assert space_payload["read_permission_user_names"] == ["Alice Example", "Bob Example"]
    assert page_payload["read_permission_user_names"] == ["Carol Example"]


def test_collect_read_permission_user_names_filters_and_deduplicates() -> None:
    traverser = ConfluenceTraverser(_FakeClient())
    permissions = [
        {
            "id": "perm-1",
            "principal": {"type": "user", "id": "user-1"},
            "operation": {"key": "read", "targetType": "space"},
        },
        {
            "id": "perm-2",
            "principal": {"type": "user", "id": "user-1"},
            "operation": {"key": "use", "targetType": "page"},
        },
        {
            "id": "perm-3",
            "principal": {"type": "group", "id": "group-1"},
            "operation": {"key": "read", "targetType": "space"},
        },
        {
            "id": "perm-4",
            "principal": {"type": "user", "id": "user-3"},
            "operation": {"key": "read", "targetType": "page"},
        },
        {
            "id": "perm-5",
            "principal": {"type": "user", "id": "user-2"},
            "operation": {"key": "update", "targetType": "page"},
        },
    ]

    assert traverser._collect_read_permission_user_names(permissions, "space", "1114114") == [
        "Alice Example",
        "Bob Example",
    ]
