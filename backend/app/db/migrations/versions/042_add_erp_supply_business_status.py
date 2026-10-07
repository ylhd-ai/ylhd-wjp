"""Store Kingdee production-order business status on supply snapshots."""

from alembic import op
import sqlalchemy as sa


revision = "042_add_erp_supply_business_status"
down_revision = "041_add_mes_workorder_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "erp_supply_document_snapshots",
        sa.Column("business_status", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("erp_supply_document_snapshots", "business_status")