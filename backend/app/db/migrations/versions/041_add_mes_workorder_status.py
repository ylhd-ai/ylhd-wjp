"""store MES workorder status for display and automatic transitions"""
from alembic import op
import sqlalchemy as sa

revision = "041_add_mes_workorder_status"
down_revision = "040_add_mes_route_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("mes_order_bindings", sa.Column("mes_status_code", sa.String(16), nullable=True))
    op.add_column("mes_order_bindings", sa.Column("mes_status", sa.String(32), nullable=True))
    op.create_index("ix_mes_order_bindings_mes_status", "mes_order_bindings", ["mes_status"])


def downgrade() -> None:
    op.drop_index("ix_mes_order_bindings_mes_status", table_name="mes_order_bindings")
    op.drop_column("mes_order_bindings", "mes_status")
    op.drop_column("mes_order_bindings", "mes_status_code")
