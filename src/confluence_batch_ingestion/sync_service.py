from __future__ import annotations

from typing import Any

from .config import settings
from .database import init_db, session_scope
from .mcp_client import ConfluenceMCPClient
from .repositories import ConfluenceRepository
from .transformer import ConfluenceTransformer
from .traverser import ConfluenceTraverser


class ConfluenceSyncService:
    def __init__(self, mcp_url: str | None = None, database_url: str | None = None):
        self.database_url = database_url
        self.client = ConfluenceMCPClient(mcp_url=mcp_url)
        self.traverser = ConfluenceTraverser(self.client)
        self.transformer = ConfluenceTransformer()

    def sync(self) -> dict[str, Any]:
        init_db(self.database_url)

        with session_scope(self.database_url) as session:
            repository = ConfluenceRepository(session)
            sync_run = repository.start_sync_run(
                config_snapshot={
                    "mcp_url": self.client.mcp_url,
                    "max_page_depth": settings.max_page_depth,
                    "sync_batch_size": settings.sync_batch_size,
                }
            )

            try:
                tree = self.traverser.build_tree()
                self._persist_tree(repository, tree.user, tree.spaces)
                metrics = {
                    "total_spaces": tree.metadata["total_spaces"],
                    "total_pages": tree.metadata["total_pages"],
                }
                repository.finish_sync_run(sync_run, "completed", metrics=metrics)
                session.flush()
                return {"status": "completed", "metrics": metrics}
            except Exception as exc:
                session.rollback()
                raise
            finally:
                self.client.close()

    def _persist_tree(self, repository: ConfluenceRepository, user_payload: dict[str, Any], spaces: list[dict[str, Any]]) -> None:
        repository.upsert_user(self.transformer.normalize_user(user_payload))

        for space_node in spaces:
            space_payload = self.transformer.normalize_space(
                {
                    **(space_node.get("space") or {}),
                    "read_permission_user_names": space_node.get("read_permission_user_names", []),
                }
            )
            space = repository.upsert_space(space_payload)

            for permission_payload in space_node.get("permissions", []) or []:
                normalized = self.transformer.normalize_permission(permission_payload, "space", space.confluence_space_id)
                repository.upsert_space_permission(
                    {
                        "confluence_permission_id": normalized["confluence_permission_id"],
                        "space_id": space.id,
                        "principal_type": normalized["principal_type"],
                        "principal_identifier": normalized["principal_identifier"],
                        "principal_display_name": self._resolve_permission_display_name(normalized),
                        "permission_name": normalized["permission_name"],
                        "target_type": normalized["target_type"],
                        "access_level": normalized["access_level"],
                        "inherited_from": normalized["inherited_from"],
                        "raw_payload": normalized["raw_payload"],
                    }
                )

            for page_node in space_node.get("pages", []):
                self._persist_page_tree(repository, space.id, page_node, parent_page=None, depth=0)

    def _persist_page_tree(
        self,
        repository: ConfluenceRepository,
        space_db_id: str,
        page_node: dict[str, Any],
        parent_page: str | None,
        depth: int,
    ) -> None:
        page_payload = page_node.get("page", {})
        page = repository.upsert_page(
            self.transformer.normalize_page(
                {
                    **(page_payload or {}),
                    "read_permission_user_names": page_node.get("read_permission_user_names", []),
                },
                space_db_id,
                parent_page_id=parent_page,
                depth=depth,
            )
        )

        for permission_payload in page_node.get("permissions", []) or []:
            normalized = self.transformer.normalize_permission(permission_payload, "page", page.confluence_page_id)
            repository.upsert_page_permission(
                {
                    "confluence_permission_id": normalized["confluence_permission_id"],
                    "page_id": page.id,
                    "principal_type": normalized["principal_type"],
                    "principal_identifier": normalized["principal_identifier"],
                    "principal_display_name": self._resolve_permission_display_name(normalized),
                    "permission_name": normalized["permission_name"],
                    "target_type": normalized["target_type"],
                    "access_level": normalized["access_level"],
                    "inherited_from": normalized["inherited_from"],
                    "raw_payload": normalized["raw_payload"],
                }
            )

        for comment_payload in page_node.get("comments", []):
            repository.upsert_comment(self.transformer.normalize_comment(comment_payload, page.id))

        for attachment_payload in page_node.get("attachments", []):
            repository.upsert_attachment(self.transformer.normalize_attachment(attachment_payload, page.id))

        for child_node in page_node.get("children", []):
            self._persist_page_tree(repository, space_db_id, child_node, parent_page=page.id, depth=depth + 1)

    def _resolve_permission_display_name(self, normalized_permission: dict[str, Any]) -> str | None:
        display_name = normalized_permission.get("principal_display_name")
        if display_name:
            return display_name

        if normalized_permission.get("principal_type", "").lower() != "user":
            return None

        return self.client.resolve_user_display_name(normalized_permission["principal_identifier"])
