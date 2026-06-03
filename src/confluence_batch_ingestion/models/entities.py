from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, JSON, String, Table, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


confluence_page_labels = Table(
    "confluence_page_labels",
    Base.metadata,
    Column("page_id", String(36), ForeignKey("confluence_pages.id", ondelete="CASCADE"), primary_key=True),
    Column("label_id", String(36), ForeignKey("confluence_labels.id", ondelete="CASCADE"), primary_key=True),
)


class ConfluenceSyncRun(Base):
    __tablename__ = "confluence_sync_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="running")
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False, default="mcp_http")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    config_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class ConfluenceSyncCursor(Base):
    __tablename__ = "confluence_sync_cursors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    cursor_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    scope_type: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    cursor_value: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class ConfluenceUser(Base):
    __tablename__ = "confluence_users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    confluence_account_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    account_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    authored_pages: Mapped[list[ConfluencePage]] = relationship(back_populates="author", foreign_keys="ConfluencePage.author_user_id")
    authored_comments: Mapped[list[ConfluenceComment]] = relationship(back_populates="author", foreign_keys="ConfluenceComment.author_user_id")


class ConfluenceSpace(Base):
    __tablename__ = "confluence_spaces"
    __table_args__ = (
        UniqueConstraint("space_key", name="uq_confluence_spaces_space_key"),
        Index("ix_confluence_spaces_space_key", "space_key"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    confluence_space_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    space_key: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    space_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    homepage_page_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("confluence_pages.id", ondelete="SET NULL"), nullable=True)
    read_permission_user_names: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    homepage_page: Mapped[Optional[ConfluencePage]] = relationship(
        "ConfluencePage",
        foreign_keys=[homepage_page_id],
        post_update=True,
    )
    pages: Mapped[list[ConfluencePage]] = relationship(back_populates="space", foreign_keys=lambda: [ConfluencePage.space_id])
    permissions: Mapped[list[ConfluenceSpacePermission]] = relationship(back_populates="space", cascade="all, delete-orphan")


class ConfluencePage(Base):
    __tablename__ = "confluence_pages"
    __table_args__ = (
        UniqueConstraint("confluence_page_id", name="uq_confluence_pages_confluence_page_id"),
        Index("ix_confluence_pages_space_id", "space_id"),
        Index("ix_confluence_pages_parent_page_id", "parent_page_id"),
        Index("ix_confluence_pages_confluence_page_id", "confluence_page_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    confluence_page_id: Mapped[str] = mapped_column(String(128), nullable=False)
    space_id: Mapped[str] = mapped_column(String(36), ForeignKey("confluence_spaces.id", ondelete="CASCADE"), nullable=False)
    parent_page_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("confluence_pages.id", ondelete="CASCADE"), nullable=True)
    author_user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("confluence_users.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    version_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    hierarchy_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    body_storage: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    read_permission_user_names: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    space: Mapped[ConfluenceSpace] = relationship(back_populates="pages", foreign_keys=[space_id])
    author: Mapped[Optional[ConfluenceUser]] = relationship(back_populates="authored_pages")
    parent_page: Mapped[Optional[ConfluencePage]] = relationship(
        "ConfluencePage",
        remote_side=lambda: [ConfluencePage.id],
        back_populates="children",
    )
    children: Mapped[list[ConfluencePage]] = relationship(
        "ConfluencePage",
        back_populates="parent_page",
        cascade="all, delete-orphan",
    )
    comments: Mapped[list[ConfluenceComment]] = relationship(back_populates="page", cascade="all, delete-orphan")
    attachments: Mapped[list[ConfluenceAttachment]] = relationship(back_populates="page", cascade="all, delete-orphan")
    labels: Mapped[list[ConfluenceLabel]] = relationship(
        secondary=confluence_page_labels,
        back_populates="pages",
    )
    permissions: Mapped[list[ConfluencePagePermission]] = relationship(back_populates="page", cascade="all, delete-orphan")


class ConfluenceComment(Base):
    __tablename__ = "confluence_comments"
    __table_args__ = (
        UniqueConstraint("confluence_comment_id", name="uq_confluence_comments_confluence_comment_id"),
        Index("ix_confluence_comments_page_id", "page_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    confluence_comment_id: Mapped[str] = mapped_column(String(128), nullable=False)
    page_id: Mapped[str] = mapped_column(String(36), ForeignKey("confluence_pages.id", ondelete="CASCADE"), nullable=False)
    parent_comment_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("confluence_comments.id", ondelete="CASCADE"), nullable=True)
    author_user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("confluence_users.id", ondelete="SET NULL"), nullable=True)
    comment_type: Mapped[str] = mapped_column(String(32), nullable=False, default="footer")
    body_storage: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    page: Mapped[ConfluencePage] = relationship(back_populates="comments")
    author: Mapped[Optional[ConfluenceUser]] = relationship(back_populates="authored_comments")
    parent_comment: Mapped[Optional[ConfluenceComment]] = relationship(
        "ConfluenceComment",
        remote_side=lambda: [ConfluenceComment.id],
        back_populates="children",
    )
    children: Mapped[list[ConfluenceComment]] = relationship(
        "ConfluenceComment",
        back_populates="parent_comment",
        cascade="all, delete-orphan",
    )


class ConfluenceAttachment(Base):
    __tablename__ = "confluence_attachments"
    __table_args__ = (
        UniqueConstraint("confluence_attachment_id", name="uq_confluence_attachments_confluence_attachment_id"),
        Index("ix_confluence_attachments_page_id", "page_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    confluence_attachment_id: Mapped[str] = mapped_column(String(128), nullable=False)
    page_id: Mapped[str] = mapped_column(String(36), ForeignKey("confluence_pages.id", ondelete="CASCADE"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(512), nullable=False)
    media_type: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    download_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    page: Mapped[ConfluencePage] = relationship(back_populates="attachments")


class ConfluenceLabel(Base):
    __tablename__ = "confluence_labels"
    __table_args__ = (
        UniqueConstraint("label_name", name="uq_confluence_labels_label_name"),
        Index("ix_confluence_labels_label_name", "label_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    label_name: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    pages: Mapped[list[ConfluencePage]] = relationship(
        secondary=confluence_page_labels,
        back_populates="labels",
    )


class ConfluenceSpacePermission(Base):
    __tablename__ = "confluence_space_permissions"
    __table_args__ = (
        Index("ix_confluence_space_permissions_space_id", "space_id"),
        Index("ix_confluence_space_permissions_principal", "principal_type", "principal_identifier"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    confluence_permission_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, unique=True)
    space_id: Mapped[str] = mapped_column(String(36), ForeignKey("confluence_spaces.id", ondelete="CASCADE"), nullable=False)
    principal_type: Mapped[str] = mapped_column(String(64), nullable=False)
    principal_identifier: Mapped[str] = mapped_column(String(255), nullable=False)
    principal_display_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    permission_name: Mapped[str] = mapped_column(String(128), nullable=False)
    target_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    access_level: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    inherited_from: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    space: Mapped[ConfluenceSpace] = relationship(back_populates="permissions")


class ConfluencePagePermission(Base):
    __tablename__ = "confluence_page_permissions"
    __table_args__ = (
        Index("ix_confluence_page_permissions_page_id", "page_id"),
        Index("ix_confluence_page_permissions_principal", "principal_type", "principal_identifier"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    confluence_permission_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, unique=True)
    page_id: Mapped[str] = mapped_column(String(36), ForeignKey("confluence_pages.id", ondelete="CASCADE"), nullable=False)
    principal_type: Mapped[str] = mapped_column(String(64), nullable=False)
    principal_identifier: Mapped[str] = mapped_column(String(255), nullable=False)
    principal_display_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    permission_name: Mapped[str] = mapped_column(String(128), nullable=False)
    target_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    access_level: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    inherited_from: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    page: Mapped[ConfluencePage] = relationship(back_populates="permissions")
