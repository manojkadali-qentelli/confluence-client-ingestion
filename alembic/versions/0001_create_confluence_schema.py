"""create confluence schema

Revision ID: 0001_create_confluence_schema
Revises:
Create Date: 2026-06-01 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_create_confluence_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "confluence_sync_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("source_kind", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("config_snapshot", sa.JSON(), nullable=True),
        sa.Column("metrics", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "confluence_sync_cursors",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("cursor_key", sa.String(length=128), nullable=False),
        sa.Column("scope_type", sa.String(length=32), nullable=False),
        sa.Column("scope_id", sa.String(length=36), nullable=True),
        sa.Column("cursor_value", sa.JSON(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("cursor_key", name="uq_confluence_sync_cursors_cursor_key"),
    )
    op.create_index("ix_confluence_sync_cursors_cursor_key", "confluence_sync_cursors", ["cursor_key"], unique=True)

    op.create_table(
        "confluence_users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("confluence_account_id", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("account_type", sa.String(length=64), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("confluence_account_id", name="uq_confluence_users_confluence_account_id"),
    )
    op.create_index("ix_confluence_users_confluence_account_id", "confluence_users", ["confluence_account_id"], unique=True)

    op.create_table(
        "confluence_spaces",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("confluence_space_id", sa.String(length=128), nullable=False),
        sa.Column("space_key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("space_type", sa.String(length=64), nullable=True),
        sa.Column("homepage_page_id", sa.String(length=36), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("confluence_space_id", name="uq_confluence_spaces_confluence_space_id"),
        sa.UniqueConstraint("space_key", name="uq_confluence_spaces_space_key"),
    )
    op.create_index("ix_confluence_spaces_confluence_space_id", "confluence_spaces", ["confluence_space_id"], unique=True)
    op.create_index("ix_confluence_spaces_space_key", "confluence_spaces", ["space_key"], unique=False)

    op.create_table(
        "confluence_pages",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("confluence_page_id", sa.String(length=128), nullable=False),
        sa.Column("space_id", sa.String(length=36), nullable=False),
        sa.Column("parent_page_id", sa.String(length=36), nullable=True),
        sa.Column("author_user_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=True),
        sa.Column("hierarchy_level", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=True),
        sa.Column("body_storage", sa.Text(), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["space_id"], ["confluence_spaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_page_id"], ["confluence_pages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_user_id"], ["confluence_users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("confluence_page_id", name="uq_confluence_pages_confluence_page_id"),
    )
    op.create_index("ix_confluence_pages_confluence_page_id", "confluence_pages", ["confluence_page_id"], unique=True)
    op.create_index("ix_confluence_pages_space_id", "confluence_pages", ["space_id"], unique=False)
    op.create_index("ix_confluence_pages_parent_page_id", "confluence_pages", ["parent_page_id"], unique=False)

    op.create_foreign_key(
        "fk_confluence_spaces_homepage_page_id_confluence_pages",
        "confluence_spaces",
        "confluence_pages",
        ["homepage_page_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "confluence_comments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("confluence_comment_id", sa.String(length=128), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("parent_comment_id", sa.String(length=36), nullable=True),
        sa.Column("author_user_id", sa.String(length=36), nullable=True),
        sa.Column("comment_type", sa.String(length=32), nullable=False),
        sa.Column("body_storage", sa.Text(), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["page_id"], ["confluence_pages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_comment_id"], ["confluence_comments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_user_id"], ["confluence_users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("confluence_comment_id", name="uq_confluence_comments_confluence_comment_id"),
    )
    op.create_index("ix_confluence_comments_confluence_comment_id", "confluence_comments", ["confluence_comment_id"], unique=True)
    op.create_index("ix_confluence_comments_page_id", "confluence_comments", ["page_id"], unique=False)

    op.create_table(
        "confluence_attachments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("confluence_attachment_id", sa.String(length=128), nullable=False),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("file_name", sa.String(length=512), nullable=False),
        sa.Column("media_type", sa.String(length=255), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("download_url", sa.Text(), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["page_id"], ["confluence_pages.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("confluence_attachment_id", name="uq_confluence_attachments_confluence_attachment_id"),
    )
    op.create_index("ix_confluence_attachments_confluence_attachment_id", "confluence_attachments", ["confluence_attachment_id"], unique=True)
    op.create_index("ix_confluence_attachments_page_id", "confluence_attachments", ["page_id"], unique=False)

    op.create_table(
        "confluence_labels",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("label_name", sa.String(length=255), nullable=False),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("label_name", name="uq_confluence_labels_label_name"),
    )
    op.create_index("ix_confluence_labels_label_name", "confluence_labels", ["label_name"], unique=True)

    op.create_table(
        "confluence_page_labels",
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("label_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["page_id"], ["confluence_pages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["label_id"], ["confluence_labels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("page_id", "label_id"),
    )

    op.create_table(
        "confluence_space_permissions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("space_id", sa.String(length=36), nullable=False),
        sa.Column("principal_type", sa.String(length=64), nullable=False),
        sa.Column("principal_identifier", sa.String(length=255), nullable=False),
        sa.Column("permission_name", sa.String(length=128), nullable=False),
        sa.Column("access_level", sa.String(length=64), nullable=True),
        sa.Column("inherited_from", sa.String(length=128), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["space_id"], ["confluence_spaces.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_confluence_space_permissions_space_id", "confluence_space_permissions", ["space_id"], unique=False)
    op.create_index("ix_confluence_space_permissions_principal", "confluence_space_permissions", ["principal_type", "principal_identifier"], unique=False)

    op.create_table(
        "confluence_page_permissions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("page_id", sa.String(length=36), nullable=False),
        sa.Column("principal_type", sa.String(length=64), nullable=False),
        sa.Column("principal_identifier", sa.String(length=255), nullable=False),
        sa.Column("permission_name", sa.String(length=128), nullable=False),
        sa.Column("access_level", sa.String(length=64), nullable=True),
        sa.Column("inherited_from", sa.String(length=128), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["page_id"], ["confluence_pages.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_confluence_page_permissions_page_id", "confluence_page_permissions", ["page_id"], unique=False)
    op.create_index("ix_confluence_page_permissions_principal", "confluence_page_permissions", ["principal_type", "principal_identifier"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_confluence_page_permissions_principal", table_name="confluence_page_permissions")
    op.drop_index("ix_confluence_page_permissions_page_id", table_name="confluence_page_permissions")
    op.drop_table("confluence_page_permissions")

    op.drop_index("ix_confluence_space_permissions_principal", table_name="confluence_space_permissions")
    op.drop_index("ix_confluence_space_permissions_space_id", table_name="confluence_space_permissions")
    op.drop_table("confluence_space_permissions")

    op.drop_table("confluence_page_labels")

    op.drop_index("ix_confluence_labels_label_name", table_name="confluence_labels")
    op.drop_table("confluence_labels")

    op.drop_index("ix_confluence_attachments_page_id", table_name="confluence_attachments")
    op.drop_index("ix_confluence_attachments_confluence_attachment_id", table_name="confluence_attachments")
    op.drop_table("confluence_attachments")

    op.drop_index("ix_confluence_comments_page_id", table_name="confluence_comments")
    op.drop_index("ix_confluence_comments_confluence_comment_id", table_name="confluence_comments")
    op.drop_table("confluence_comments")

    op.drop_constraint(
        "fk_confluence_spaces_homepage_page_id_confluence_pages",
        "confluence_spaces",
        type_="foreignkey",
    )
    op.drop_index("ix_confluence_pages_parent_page_id", table_name="confluence_pages")
    op.drop_index("ix_confluence_pages_space_id", table_name="confluence_pages")
    op.drop_index("ix_confluence_pages_confluence_page_id", table_name="confluence_pages")
    op.drop_table("confluence_pages")

    op.drop_index("ix_confluence_spaces_space_key", table_name="confluence_spaces")
    op.drop_index("ix_confluence_spaces_confluence_space_id", table_name="confluence_spaces")
    op.drop_table("confluence_spaces")

    op.drop_index("ix_confluence_users_confluence_account_id", table_name="confluence_users")
    op.drop_table("confluence_users")

    op.drop_index("ix_confluence_sync_cursors_cursor_key", table_name="confluence_sync_cursors")
    op.drop_table("confluence_sync_cursors")

    op.drop_table("confluence_sync_runs")
