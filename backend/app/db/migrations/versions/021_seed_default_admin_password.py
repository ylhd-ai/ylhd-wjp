"""seed a usable password for the default administrator account

Revision ID: 021_seed_default_admin_password
Revises: 020_add_inquiry_customer_fields
Create Date: 2026-09-21
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "021_seed_default_admin_password"
down_revision: Union[str, None] = "020_add_inquiry_customer_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_ADMIN_PASSWORD_HASH = "$2b$12$I7pz9qpj84x.2900IvIrougrzrxskhhiyeCmFSuK7.qZnboxhHIuu"

INSERT_ADMIN_SQL = """
INSERT INTO users (
    wecom_userid, display_name, password_hash, role, is_active, wecom_status
)
SELECT 'admin', '管理员', :password_hash, 'admin', 1, 1
WHERE NOT EXISTS (
    SELECT 1 FROM users WHERE wecom_userid = 'admin'
)
"""

SET_EMPTY_PASSWORD_SQL = """
UPDATE users
SET password_hash = :password_hash
WHERE wecom_userid = 'admin'
  AND (password_hash IS NULL OR password_hash = '')
"""


def upgrade() -> None:
    op.execute(
        sa.text(INSERT_ADMIN_SQL).bindparams(
            password_hash=DEFAULT_ADMIN_PASSWORD_HASH
        )
    )
    op.execute(
        sa.text(SET_EMPTY_PASSWORD_SQL).bindparams(
            password_hash=DEFAULT_ADMIN_PASSWORD_HASH
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE users
            SET password_hash = ''
            WHERE wecom_userid = 'admin'
              AND password_hash = :password_hash
            """
        ).bindparams(password_hash=DEFAULT_ADMIN_PASSWORD_HASH)
    )
