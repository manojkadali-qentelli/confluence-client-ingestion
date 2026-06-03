from __future__ import annotations

import json
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx

from .config import settings


class MCPClientError(RuntimeError):
    pass


class ConfluenceMCPClient:
    def __init__(self, mcp_url: str | None = None, timeout_seconds: int | None = None):
        self.mcp_url = mcp_url or settings.mcp_url
        self.timeout_seconds = timeout_seconds or settings.mcp_timeout_seconds
        self.client = httpx.Client(
            timeout=self.timeout_seconds,
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "MCP-Protocol-Version": "2024-11-05",
            },
        )
        self.request_id = 0
        self.session_id: str | None = None
        self._user_display_name_cache: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        headers = {}
        if self.session_id:
            headers["MCP-Session-Id"] = self.session_id
        return headers

    def _ensure_session(self) -> None:
        if self.session_id:
            return

        self.request_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self.request_id,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {
                    "name": "confluence-mcp-batch-ingestion",
                    "version": "0.1.0",
                },
            },
        }

        response = self.client.post(self.mcp_url, json=payload, headers=self._headers())
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise MCPClientError(
                f"MCP initialization failed: {exc}. Response body: {response.text}"
            ) from exc

        session_id = response.headers.get("mcp-session-id") or response.headers.get("MCP-Session-Id")
        if not session_id:
            raise MCPClientError(f"MCP initialization succeeded but no session ID was returned. Response body: {response.text}")

        self.session_id = session_id

    def close(self) -> None:
        self.client.close()

    def _extract_payload(self, raw_result: Any) -> Any:
        if isinstance(raw_result, dict):
            if "structuredContent" in raw_result and raw_result["structuredContent"] is not None:
                return raw_result["structuredContent"]
            if "content" in raw_result:
                content = raw_result["content"]
                if isinstance(content, list):
                    text_parts = [item.get("text", "") for item in content if isinstance(item, dict)]
                    text = "\n".join(part for part in text_parts if part)
                    if text:
                        try:
                            return json.loads(text)
                        except json.JSONDecodeError:
                            return {"text": text}
            return raw_result
        return raw_result

    def _parse_event_stream(self, text: str) -> list[str]:
        events: list[str] = []
        data_lines: list[str] = []

        for raw_line in text.splitlines():
            line = raw_line.rstrip("\r")
            if not line:
                if data_lines:
                    events.append("\n".join(data_lines).strip())
                    data_lines = []
                continue

            if line.startswith(":"):
                continue

            field, separator, value = line.partition(":")
            if not separator:
                continue

            value = value[1:] if value.startswith(" ") else value
            if field == "data":
                data_lines.append(value)

        if data_lines:
            events.append("\n".join(data_lines).strip())

        return [event for event in events if event]

    def _decode_response(self, response: httpx.Response) -> Any:
        content_type = response.headers.get("content-type", "").lower()
        text = response.text
        if "text/event-stream" in content_type:
            for event_data in reversed(self._parse_event_stream(text)):
                try:
                    return json.loads(event_data)
                except json.JSONDecodeError:
                    continue
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                pass
            raise MCPClientError(f"Failed to parse MCP event-stream response. Body: {text[:500]}")

        try:
            return response.json()
        except json.JSONDecodeError:
            for event_data in reversed(self._parse_event_stream(text)):
                try:
                    return json.loads(event_data)
                except json.JSONDecodeError:
                    continue
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                pass
            raise MCPClientError(f"Failed to parse MCP response as JSON. Body: {text[:500]}")

    def _extract_display_name(self, payload: Any) -> str | None:
        if isinstance(payload, dict):
            for key in ("displayName", "display_name", "name"):
                value = payload.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()

            results = payload.get("results")
            if isinstance(results, list):
                for item in results:
                    display_name = self._extract_display_name(item)
                    if display_name:
                        return display_name

        if isinstance(payload, list):
            for item in payload:
                display_name = self._extract_display_name(item)
                if display_name:
                    return display_name

        return None

    def _extract_next_cursor(self, payload: Any) -> str | None:
        if not isinstance(payload, dict):
            return None

        links = payload.get("_links")
        if isinstance(links, dict):
            next_link = links.get("next")
            if isinstance(next_link, str) and next_link.strip():
                parsed = urlparse(next_link)
                query = parse_qs(parsed.query)
                cursor_values = query.get("cursor", [])
                if cursor_values and isinstance(cursor_values[0], str) and cursor_values[0].strip():
                    return cursor_values[0].strip()
                return next_link.strip()

        for key in ("nextCursor", "next_cursor", "cursor"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()

        return None

    def call_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> Any:
        self._ensure_session()
        self.request_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self.request_id,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments or {},
            },
        }

        response = self.client.post(self.mcp_url, json=payload, headers=self._headers())
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise MCPClientError(
                f"MCP HTTP error calling {tool_name}: {exc}. Response body: {response.text}"
            ) from exc

        body = self._decode_response(response)
        if not isinstance(body, dict):
            raise MCPClientError(
                f"Unexpected MCP response shape calling {tool_name}: {type(body).__name__}. Body: {body!r}"
            )

        if "error" in body and body["error"]:
            raise MCPClientError(f"MCP tool error for {tool_name}: {body['error']}")

        result = body.get("result", body)
        return self._extract_payload(result)

    def paginate(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        result_key: str = "results",
        limit: int = 100,
        start_key: str = "start",
        limit_key: str = "limit",
    ) -> list[dict[str, Any]]:
        args = dict(arguments or {})
        items: list[dict[str, Any]] = []
        start = int(args.get(start_key, 0) or 0)

        while True:
            args[start_key] = start
            args[limit_key] = limit
            payload = self.call_tool(tool_name, args)
            if isinstance(payload, list):
                batch = payload
            elif isinstance(payload, dict):
                batch = payload.get(result_key, []) or []
            else:
                batch = []

            if not batch:
                break

            items.extend([item for item in batch if isinstance(item, dict)])
            if len(batch) < limit:
                break
            start += limit

        return items

    def paginate_cursor(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        result_key: str = "results",
        cursor_key: str = "cursor",
        limit: int = 100,
        limit_key: str = "limit",
    ) -> list[dict[str, Any]]:
        args = dict(arguments or {})
        items: list[dict[str, Any]] = []
        cursor = str(args.get(cursor_key, "") or "")
        seen_cursors: set[str] = set()

        while True:
            if cursor:
                args[cursor_key] = cursor
            else:
                args.pop(cursor_key, None)
            if limit_key:
                args[limit_key] = limit

            payload = self.call_tool(tool_name, args)
            if isinstance(payload, list):
                batch = payload
            elif isinstance(payload, dict):
                batch = payload.get(result_key, []) or []
            else:
                batch = []

            if not batch:
                break

            items.extend([item for item in batch if isinstance(item, dict)])

            next_cursor = self._extract_next_cursor(payload)
            if not next_cursor or next_cursor in seen_cursors:
                break

            seen_cursors.add(next_cursor)
            cursor = next_cursor

        return items

    def get_current_user(self) -> dict[str, Any]:
        payload = self.call_tool(settings.mcp_tool_map["get_current_user"], {})
        return payload if isinstance(payload, dict) else {"value": payload}

    def search_users(self, query: str, limit: int = 25, start: int = 0) -> list[dict[str, Any]]:
        tool_name = settings.mcp_tool_map.get("search_users")
        if not tool_name:
            return []
        try:
            return self.paginate(
                tool_name,
                {"query": query, "start": start},
                limit=limit,
            )
        except MCPClientError:
            return []

    def get_user_by_key(self, user_key: str, expand: str = "") -> dict[str, Any] | None:
        tool_name = settings.mcp_tool_map.get("get_user_by_key")
        if not tool_name:
            return None
        try:
            payload = self.call_tool(tool_name, {"user_key": user_key, "expand": expand})
        except MCPClientError:
            return None
        return payload if isinstance(payload, dict) else None

    def get_user_by_account_id(self, account_id: str, expand: str = "") -> dict[str, Any] | None:
        tool_name = settings.mcp_tool_map.get("get_user_by_account_id")
        if not tool_name:
            return None
        try:
            payload = self.call_tool(tool_name, {"account_id": account_id, "expand": expand})
        except MCPClientError:
            return None
        return payload if isinstance(payload, dict) else None

    def resolve_user_display_name(self, identifier: str) -> str | None:
        identifier = str(identifier or "").strip()
        if not identifier:
            return None

        cached = self._user_display_name_cache.get(identifier)
        if cached:
            return cached

        for lookup in (
            self.get_user_by_account_id,
            self.get_user_by_key,
        ):
            payload = lookup(identifier)
            display_name = self._extract_display_name(payload)
            if display_name:
                self._user_display_name_cache[identifier] = display_name
                return display_name

        for user in self.search_users(identifier, limit=10):
            candidate_identifier = str(user.get("accountId") or user.get("userKey") or user.get("id") or "").strip()
            if candidate_identifier != identifier:
                continue
            display_name = self._extract_display_name(user)
            if display_name:
                self._user_display_name_cache[identifier] = display_name
                return display_name

        return None

    def list_spaces(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.paginate_cursor(settings.mcp_tool_map["list_spaces"], {}, limit=limit)

    def list_space_pages(self, space_id: str, limit: int = 100) -> list[dict[str, Any]]:
        return self.paginate_cursor(
            settings.mcp_tool_map["list_space_pages"],
            {"space_id": space_id},
            limit=limit,
        )

    def get_page_children(self, page_id: str, limit: int = 100) -> list[dict[str, Any]]:
        return self.paginate_cursor(
            settings.mcp_tool_map["get_page_children"],
            {"page_id": page_id},
            limit=limit,
        )

    def get_page(self, page_id: str) -> dict[str, Any]:
        payload = self.call_tool(settings.mcp_tool_map["get_page"], {"page_id": page_id})
        return payload if isinstance(payload, dict) else {"value": payload}

    def list_page_comments(self, page_id: str, limit: int = 100) -> list[dict[str, Any]]:
        return self.paginate_cursor(
            settings.mcp_tool_map["list_page_footer_comments"],
            {"page_id": page_id},
            limit=limit,
        )

    def list_page_attachments(self, page_id: str, limit: int = 100) -> list[dict[str, Any]]:
        return self.paginate_cursor(
            settings.mcp_tool_map["list_page_attachments"],
            {"page_id": page_id},
            limit=limit,
        )

    def list_space_permissions(self, space_id: str) -> list[dict[str, Any]]:
        tool_name = settings.mcp_tool_map.get("list_space_permissions")
        if not tool_name:
            return []
        try:
            return self.paginate_cursor(
                tool_name,
                {"space_id": space_id},
            )
        except MCPClientError:
            return []

    def list_page_permissions(self, page_id: str) -> list[dict[str, Any]]:
        tool_name = settings.mcp_tool_map.get("list_page_permissions")
        if not tool_name:
            return []
        try:
            return self.paginate_cursor(
                tool_name,
                {"page_id": page_id},
            )
        except MCPClientError:
            return []
