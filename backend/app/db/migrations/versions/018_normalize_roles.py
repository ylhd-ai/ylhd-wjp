"""normalize business roles after removing system approval

Revision ID: 018_normalize_roles
Revises: 017_remove_system_approval
Create Date: 2026-09-21
"""
from alembic import op

revision = "018_normalize_roles"
down_revision = "017_remove_system_approval"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE users SET role = 'user' WHERE role IN ('approver', 'viewer')")


def downgrade() -> None:
    op.execute("UPDATE users SET role = 'viewer' WHERE role = 'user'")