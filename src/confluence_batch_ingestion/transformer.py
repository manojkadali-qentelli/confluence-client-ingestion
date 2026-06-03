from __future__ import annotations

from typing import Any


def _pick(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        value = data.get(key)
        if value is not None:
            return value
    return default


def _nested(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key)
    return value if isinstance(value, dict) else {}


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []

    seen: set[str] = set()
    items: list[str] = []
    for item in value:
        if isinstance(item, str):
            normalized = item.strip()
            if normalized and normalized not in seen:
                seen.add(normalized)
                items.append(normalized)
    return items


class ConfluenceTransformer:
    def normalize_user(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "confluence_account_id": str(_pick(payload, "accountId", "id", default="")),
            "display_name": _pick(payload, "displayName", "display_name", default="Unknown"),
            "email": _pick(payload, "email", "emailAddress"),
            "account_type": _pick(payload, "type", "accountType"),
            "active": bool(_pick(payload, "active", default=True)),
            "raw_payload": payload,
        }

    def normalize_space(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "confluence_space_id": str(_pick(payload, "id", "spaceId", default="")),
            "space_key": str(_pick(payload, "key", "spaceKey", default="")),
            "name": _pick(payload, "name", default="Unnamed space"),
            "description": _pick(payload, "description"),
            "space_type": _pick(payload, "type", "spaceType"),
            "read_permission_user_names": _string_list(
                _pick(payload, "read_permission_user_names", "readPermissionUserNames", default=[])
            ),
            "raw_payload": payload,
        }

    def normalize_page(self, payload: dict[str, Any], space_id: str, parent_page_id: str | None = None, depth: int | None = None) -> dict[str, Any]:
        return {
            "confluence_page_id": str(_pick(payload, "id", "pageId", default="")),
            "space_id": space_id,
            "parent_page_id": parent_page_id,
            "title": _pick(payload, "title", default="Untitled page"),
            "status": _pick(payload, "status"),
            "version_number": self._extract_version_number(payload),
            "hierarchy_level": depth,
            "position": _pick(payload, "position"),
            "body_storage": self._extract_body_storage(payload),
            "read_permission_user_names": _string_list(
                _pick(payload, "read_permission_user_names", "readPermissionUserNames", default=[])
            ),
            "raw_payload": payload,
        }

    def normalize_comment(self, payload: dict[str, Any], page_id: str, comment_type: str = "footer") -> dict[str, Any]:
        return {
            "confluence_comment_id": str(_pick(payload, "id", "commentId", default="")),
            "page_id": page_id,
            "parent_comment_id": _pick(payload, "parentId", "parent_comment_id"),
            "comment_type": comment_type,
            "body_storage": self._extract_body_storage(payload),
            "raw_payload": payload,
        }

    def normalize_attachment(self, payload: dict[str, Any], page_id: str) -> dict[str, Any]:
        return {
            "confluence_attachment_id": str(_pick(payload, "id", "attachmentId", default="")),
            "page_id": page_id,
            "file_name": _pick(payload, "title", "fileName", "name", default="attachment"),
            "media_type": _pick(payload, "mediaType", "mimeType"),
            "size_bytes": _pick(payload, "size", "sizeBytes"),
            "download_url": _pick(payload, "downloadLink", "downloadUrl", "url"),
            "version_number": self._extract_version_number(payload),
            "raw_payload": payload,
        }

    def normalize_permission(self, payload: dict[str, Any], scope_type: str = "", scope_id: str = "") -> dict[str, Any]:
        principal = _nested(payload, "principal")
        operation = _nested(payload, "operation")

        permission_name = _pick(
            operation,
            "key",
            "operationKey",
            default=_pick(payload, "permission", "permissionName", "accessLevel", default="unknown"),
        )
        target_type = _pick(operation, "targetType", "target_type", default=_pick(payload, "targetType", "target_type", default=scope_type or None))
        principal_type = _pick(
            principal,
            "type",
            "principalType",
            "subjectType",
            default=_pick(payload, "principalType", "subjectType", "type", default="unknown"),
        )
        principal_identifier = str(
            _pick(
                principal,
                "id",
                "principalId",
                "subjectId",
                "accountId",
                "userKey",
                "name",
                default=_pick(payload, "principalId", "subjectId", "accountId", "userKey", "name", default="unknown"),
            )
        )
        principal_display_name = _pick(
            principal,
            "displayName",
            "display_name",
            default=_pick(payload, "principalDisplayName", "displayName", "display_name"),
        )
        if not isinstance(principal_display_name, str) or not principal_display_name.strip():
            principal_display_name = None

        permission_id = str(_pick(payload, "id", "permissionId", "permission_id", default="")).strip()
        if not permission_id:
            permission_id = f"{scope_type}:{scope_id}:{principal_type}:{principal_identifier}:{permission_name}:{target_type or ''}"

        return {
            "confluence_permission_id": permission_id,
            "scope_type": scope_type,
            "scope_id": scope_id,
            "principal_type": principal_type,
            "principal_identifier": principal_identifier,
            "principal_display_name": principal_display_name,
            "permission_name": permission_name,
            "target_type": target_type,
            "access_level": _pick(payload, "accessLevel", "role"),
            "inherited_from": _pick(payload, "inheritedFrom", "source"),
            "raw_payload": payload,
        }

    def _extract_body_storage(self, payload: dict[str, Any]) -> str | None:
        body = payload.get("body")
        if isinstance(body, dict):
            storage = body.get("storage")
            if isinstance(storage, dict):
                value = storage.get("value")
                if isinstance(value, str):
                    return value
        if isinstance(payload.get("storage"), dict):
            storage = payload["storage"].get("value")
            if isinstance(storage, str):
                return storage
        value = payload.get("bodyStorage")
        return value if isinstance(value, str) else None

    def _extract_version_number(self, payload: dict[str, Any]) -> int | None:
        version = payload.get("version")
        if isinstance(version, dict):
            number = version.get("number")
            if isinstance(number, int):
                return number
            if isinstance(number, str) and number.isdigit():
                return int(number)

        version_number = payload.get("versionNumber")
        if isinstance(version_number, int):
            return version_number
        if isinstance(version_number, str) and version_number.isdigit():
            return int(version_number)

        return None
