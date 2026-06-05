from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from .config import settings
from .mcp_client import ConfluenceMCPClient
from .transformer import ConfluenceTransformer

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class TraversalResult:
    user: dict[str, Any]
    spaces: list[dict[str, Any]]
    metadata: dict[str, Any]


class ConfluenceTraverser:
    def __init__(self, client: ConfluenceMCPClient, max_depth: int | None = None, continue_on_error: bool | None = None):
        self.client = client
        self.max_depth = max_depth if max_depth is not None else settings.max_page_depth
        self.continue_on_error = settings.continue_on_error if continue_on_error is None else continue_on_error
        self.transformer = ConfluenceTransformer()

    def build_tree(self) -> TraversalResult:
        user = self.client.get_current_user()
        spaces = self.client.list_spaces(limit=settings.sync_batch_size)

        spaces_tree: list[dict[str, Any]] = []
        total_pages = 0

        for space in spaces:
            try:
                space_tree = self._build_space_tree(space)
                spaces_tree.append(space_tree)
                total_pages += self._count_pages(space_tree.get("pages", []))
            except Exception:
                logger.exception("Failed to traverse space %s", space.get("id") or space.get("space_key"))
                if not self.continue_on_error:
                    raise

        return TraversalResult(
            user=user,
            spaces=spaces_tree,
            metadata={
                "total_spaces": len(spaces_tree),
                "total_pages": total_pages,
                "max_depth": self.max_depth,
            },
        )

    def _build_space_tree(self, space: dict[str, Any]) -> dict[str, Any]:
        space_id = str(space.get("id") or space.get("space_id") or space.get("key") or "")
        top_level_pages = self.client.list_space_pages(space_id, limit=settings.sync_batch_size)
        permissions = self.client.list_space_permissions(space_id) if settings.enable_permissions_ingestion else []
        read_permission_user_names = self._collect_read_permission_user_names(permissions, "space", space_id)

        pages = []
        for page in top_level_pages:
            pages.append(self._build_page_tree(page, depth=0))

        return {
            "space": space,
            "pages": pages,
            "permissions": permissions,
            "read_permission_user_names": read_permission_user_names,
        }

    def _build_page_tree(self, page: dict[str, Any], depth: int) -> dict[str, Any]:
        page_id = str(page.get("id") or page.get("page_id") or "")
        page_details = self.client.get_page(page_id) if page_id else page
        comments = self.client.list_page_comments(page_id) if page_id else []
        attachments = self.client.list_page_attachments(page_id) if page_id else []
        permissions = self.client.list_page_permissions(page_id) if settings.enable_permissions_ingestion and page_id else []
        read_permission_user_names = self._collect_read_permission_user_names(permissions, "page", page_id)

        children: list[dict[str, Any]] = []
        if depth < self.max_depth and page_id:
            try:
                child_pages = self.client.get_page_children(page_id, limit=settings.sync_batch_size)
            except Exception:
                logger.exception("Failed to fetch children for page %s", page_id)
                if not self.continue_on_error:
                    raise
                child_pages = []

            for child in child_pages:
                try:
                    children.append(self._build_page_tree(child, depth=depth + 1))
                except Exception:
                    logger.exception("Failed to traverse child page %s", child.get("id"))
                    if not self.continue_on_error:
                        raise

        return {
            "page": page_details,
            "comments": comments,
            "attachments": attachments,
            "permissions": permissions,
            "read_permission_user_names": read_permission_user_names,
            "children": children,
            "depth": depth,
        }

    def _collect_read_permission_user_names(
        self,
        permissions: list[dict[str, Any]],
        scope_type: str,
        scope_id: str,
    ) -> list[str]:
        user_names: list[str] = []
        seen: set[str] = set()

        for permission in permissions:
            normalized = self.transformer.normalize_permission(permission, scope_type, scope_id)
            if normalized["principal_type"].lower() != "user":
                continue
            if not self._is_read_permission(normalized["permission_name"]):
                continue

            display_name = normalized.get("principal_display_name")
            if not display_name:
                display_name = self.client.resolve_user_display_name(normalized["principal_identifier"])
            if not display_name:
                display_name = normalized["principal_identifier"]

            if display_name and display_name not in seen:
                seen.add(display_name)
                user_names.append(display_name)

        return sorted(user_names, key=str.casefold)

    @staticmethod
    def _is_read_permission(permission_name: str | None) -> bool:
        if not permission_name:
            return False
        return permission_name.lower() in {"read", "use", "view"}

    def _count_pages(self, pages: list[dict[str, Any]]) -> int:
        total = 0
        for page in pages:
            total += 1
            total += self._count_pages(page.get("children", []))
        return total
