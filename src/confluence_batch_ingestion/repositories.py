from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    ConfluenceAttachment,
    ConfluenceComment,
    ConfluenceLabel,
    ConfluencePage,
    ConfluencePagePermission,
    ConfluenceSpace,
    ConfluenceSpacePermission,
    ConfluenceSyncRun,
    ConfluenceUser,
)


class ConfluenceRepository:
    def __init__(self, session: Session):
        self.session = session

    def start_sync_run(self, config_snapshot: dict[str, Any] | None = None) -> ConfluenceSyncRun:
        sync_run = ConfluenceSyncRun(status="running", config_snapshot=config_snapshot, metrics={})
        self.session.add(sync_run)
        self.session.flush()
        return sync_run

    def finish_sync_run(self, sync_run: ConfluenceSyncRun, status: str, metrics: dict[str, Any] | None = None, error_message: str | None = None) -> ConfluenceSyncRun:
        sync_run.status = status
        sync_run.metrics = metrics or sync_run.metrics or {}
        sync_run.error_message = error_message
        sync_run.finished_at = datetime.now(timezone.utc)
        self.session.add(sync_run)
        self.session.flush()
        return sync_run

    def upsert_user(self, data: dict[str, Any]) -> ConfluenceUser:
        existing = self.session.scalar(
            select(ConfluenceUser).where(ConfluenceUser.confluence_account_id == data["confluence_account_id"])
        )
        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            return existing

        entity = ConfluenceUser(**data)
        self.session.add(entity)
        self.session.flush()
        return entity

    def upsert_space(self, data: dict[str, Any]) -> ConfluenceSpace:
        existing = self.session.scalar(
            select(ConfluenceSpace).where(ConfluenceSpace.confluence_space_id == data["confluence_space_id"])
        )
        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            return existing

        entity = ConfluenceSpace(**data)
        self.session.add(entity)
        self.session.flush()
        return entity

    def upsert_page(self, data: dict[str, Any]) -> ConfluencePage:
        existing = self.session.scalar(
            select(ConfluencePage).where(ConfluencePage.confluence_page_id == data["confluence_page_id"])
        )
        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            return existing

        entity = ConfluencePage(**data)
        self.session.add(entity)
        self.session.flush()
        return entity

    def upsert_comment(self, data: dict[str, Any]) -> ConfluenceComment:
        existing = self.session.scalar(
            select(ConfluenceComment).where(ConfluenceComment.confluence_comment_id == data["confluence_comment_id"])
        )
        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            return existing

        entity = ConfluenceComment(**data)
        self.session.add(entity)
        self.session.flush()
        return entity

    def upsert_attachment(self, data: dict[str, Any]) -> ConfluenceAttachment:
        existing = self.session.scalar(
            select(ConfluenceAttachment).where(ConfluenceAttachment.confluence_attachment_id == data["confluence_attachment_id"])
        )
        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            return existing

        entity = ConfluenceAttachment(**data)
        self.session.add(entity)
        self.session.flush()
        return entity

    def upsert_label(self, label_name: str, raw_payload: dict[str, Any] | None = None) -> ConfluenceLabel:
        existing = self.session.scalar(select(ConfluenceLabel).where(ConfluenceLabel.label_name == label_name))
        if existing:
            if raw_payload is not None:
                existing.raw_payload = raw_payload
            return existing

        entity = ConfluenceLabel(label_name=label_name, raw_payload=raw_payload)
        self.session.add(entity)
        self.session.flush()
        return entity

    def upsert_space_permission(self, data: dict[str, Any]) -> ConfluenceSpacePermission:
        existing = self._find_space_permission(data)
        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            return existing

        entity = ConfluenceSpacePermission(**data)
        self.session.add(entity)
        self.session.flush()
        return entity

    def upsert_page_permission(self, data: dict[str, Any]) -> ConfluencePagePermission:
        existing = self._find_page_permission(data)
        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            return existing

        entity = ConfluencePagePermission(**data)
        self.session.add(entity)
        self.session.flush()
        return entity

    def _find_space_permission(self, data: dict[str, Any]) -> ConfluenceSpacePermission | None:
        permission_id = data.get("confluence_permission_id")
        if permission_id:
            existing = self.session.scalar(
                select(ConfluenceSpacePermission).where(
                    ConfluenceSpacePermission.confluence_permission_id == permission_id
                )
            )
            if existing:
                return existing

        return self.session.scalar(
            select(ConfluenceSpacePermission).where(
                ConfluenceSpacePermission.space_id == data["space_id"],
                ConfluenceSpacePermission.principal_type == data["principal_type"],
                ConfluenceSpacePermission.principal_identifier == data["principal_identifier"],
                ConfluenceSpacePermission.permission_name == data["permission_name"],
                ConfluenceSpacePermission.target_type == data.get("target_type"),
            )
        )

    def _find_page_permission(self, data: dict[str, Any]) -> ConfluencePagePermission | None:
        permission_id = data.get("confluence_permission_id")
        if permission_id:
            existing = self.session.scalar(
                select(ConfluencePagePermission).where(
                    ConfluencePagePermission.confluence_permission_id == permission_id
                )
            )
            if existing:
                return existing

        return self.session.scalar(
            select(ConfluencePagePermission).where(
                ConfluencePagePermission.page_id == data["page_id"],
                ConfluencePagePermission.principal_type == data["principal_type"],
                ConfluencePagePermission.principal_identifier == data["principal_identifier"],
                ConfluencePagePermission.permission_name == data["permission_name"],
                ConfluencePagePermission.target_type == data.get("target_type"),
            )
        )
