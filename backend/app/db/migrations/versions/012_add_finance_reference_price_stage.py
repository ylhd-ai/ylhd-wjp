"""add finance reference price material stage assignee

Revision ID: 012
Revises: 011
Create Date: 2026-09-16
"""
from alembic import op
import sqlalchemy as sa


revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


STAGE_CODE = "finance_reference_price"
FINANCE_USERID = "cw"


def upgrade():
    bind = op.get_bind()
    finance_user_id = bind.execute(
        sa.text("SELECT id FROM users WHERE wecom_userid = :wecom_userid"),
        {"wecom_userid": FINANCE_USERID},
    ).scalar_one_or_none()
    if finance_user_id is None:
        return

    exists = bind.execute(
        sa.text(
            "SELECT 1 FROM order_stage_assignees "
            "WHERE stage_code = :stage_code AND user_id = :user_id"
        ),
        {"stage_code": STAGE_CODE, "user_id": finance_user_id},
    ).scalar_one_or_none()
    if exists is None:
        bind.execute(
            sa.text(
                "INSERT INTO order_stage_assignees (stage_code, user_id) "
                "VALUES (:stage_code, :user_id)"
            ),
            {"stage_code": STAGE_CODE, "user_id": finance_user_id},
        )


def downgrade():
    op.execute(
        sa.text("DELETE FROM order_stage_assignees WHERE stage_code = :stage_code").bindparams(
            stage_code=STAGE_CODE
        )
    )