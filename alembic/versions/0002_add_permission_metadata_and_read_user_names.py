"""add permission metadata and read permission user names

Revision ID: 0002_add_permission_metadata_and_read_user_names
Revises: 0001_create_confluence_schema
Create Date: 2026-06-03 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0002_add_permission_metadata_and_read_user_names"
down_revision = "0001_create_confluence_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("confluence_spaces", sa.Column("read_permission_user_names", sa.JSON(), nullable=True))
    op.add_column("confluence_pages", sa.Column("read_permission_user_names", sa.JSON(), nullable=True))

    op.add_column("confluence_space_permissions", sa.Column("confluence_permission_id", sa.String(length=128), nullable=True))
    op.add_column("confluence_space_permissions", sa.Column("principal_display_name", sa.String(length=255), nullable=True))
    op.add_column("confluence_space_permissions", sa.Column("target_type", sa.String(length=64), nullable=True))
    op.create_unique_constraint(
        "uq_confluence_space_permissions_confluence_permission_id",
        "confluence_space_permissions",
        ["confluence_permission_id"],
    )

    op.add_column("confluence_page_permissions", sa.Column("confluence_permission_id", sa.String(length=128), nullable=True))
    op.add_column("confluence_page_permissions", sa.Column("principal_display_name", sa.String(length=255), nullable=True))
    op.add_column("confluence_page_permissions", sa.Column("target_type", sa.String(length=64), nullable=True))
    op.create_unique_constraint(
        "uq_confluence_page_permissions_confluence_permission_id",
        "confluence_page_permissions",
        ["confluence_permission_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_confluence_page_permissions_confluence_permission_id",
        "confluence_page_permissions",
        type_="unique",
    )
    op.drop_column("confluence_page_permissions", "target_type")
    op.drop_column("confluence_page_permissions", "principal_display_name")
    op.drop_column("confluence_page_permissions", "confluence_permission_id")

    op.drop_constraint(
        "uq_confluence_space_permissions_confluence_permission_id",
        "confluence_space_permissions",
        type_="unique",
    )
    op.drop_column("confluence_space_permissions", "target_type")
    op.drop_column("confluence_space_permissions", "principal_display_name")
    op.drop_column("confluence_space_permissions", "confluence_permission_id")

    op.drop_column("confluence_pages", "read_permission_user_names")
    op.drop_column("confluence_spaces", "read_permission_user_names")
