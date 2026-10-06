"""store the MES route selected by each workorder"""
from alembic import op
import sqlalchemy as sa

revision = "040_add_mes_route_id"
down_revision = "039_expand_mes_bindings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("mes_order_bindings", sa.Column("route_id", sa.String(64), nullable=True))
    op.create_index("ix_mes_order_bindings_route_id", "mes_order_bindings", ["route_id"])


def downgrade() -> None:
    op.drop_index("ix_mes_order_bindings_route_id", table_name="mes_order_bindings")
    op.drop_column("mes_order_bindings", "route_id")
