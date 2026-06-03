from __future__ import annotations

import os

os.environ["DEBUG"] = "false"

import httpx

from confluence_batch_ingestion.mcp_client import ConfluenceMCPClient


def test_decode_response_parses_event_stream_jsonrpc_payload() -> None:
    client = ConfluenceMCPClient(mcp_url="http://example.invalid/mcp")
    response = httpx.Response(
        200,
        headers={"content-type": "text/event-stream"},
        content=(
            b'event: message\r\n'
            b'data: {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"{\\"ok\\":true}"}],"structuredContent":{"ok":true},"isError":false}}\r\n'
            b"\r\n"
        ),
    )

    body = client._decode_response(response)

    assert body["jsonrpc"] == "2.0"
    assert body["result"]["structuredContent"] == {"ok": True}
    assert client._extract_payload(body["result"]) == {"ok": True}


def test_paginate_cursor_uses_cursor_tokens_not_start_offsets() -> None:
    client = ConfluenceMCPClient(mcp_url="http://example.invalid/mcp")
    calls: list[dict[str, object]] = []

    def fake_call_tool(tool_name: str, arguments: dict[str, object] | None = None) -> dict[str, object]:
        assert tool_name == "list_spaces"
        payload = dict(arguments or {})
        calls.append(payload)

        cursor = payload.get("cursor")
        if not cursor:
            return {
                "results": [{"id": "1"}],
                "_links": {"next": "/wiki/api/v2/spaces?limit=1&cursor=cursor-1"},
            }

        if cursor == "cursor-1":
            return {"results": [{"id": "2"}], "_links": {}}

        return {"results": [], "_links": {}}

    client.call_tool = fake_call_tool  # type: ignore[method-assign]

    spaces = client.list_spaces(limit=1)

    assert [space["id"] for space in spaces] == ["1", "2"]
    assert calls[0].get("start") is None
    assert calls[0].get("cursor") is None
    assert calls[1]["cursor"] == "cursor-1"
