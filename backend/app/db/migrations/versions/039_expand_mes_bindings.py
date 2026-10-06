"""expand MES bindings for multiple workorders and product metadata"""
from alembic import op
import sqlalchemy as sa

revision = "039_expand_mes_bindings"
down_revision = "038_add_mes_snapshots"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_mes_order_binding_order", "mes_order_bindings", type_="unique")
    op.add_column("mes_order_bindings", sa.Column("material_name", sa.String(255), nullable=True))
    op.add_column("mes_order_bindings", sa.Column("plan_qty", sa.Float(), nullable=True))
    op.add_column("mes_order_bindings", sa.Column("mes_start_at", sa.DateTime(), nullable=True))
    op.add_column("mes_order_bindings", sa.Column("mes_end_at", sa.DateTime(), nullable=True))
    op.create_unique_constraint(
        "uq_mes_order_binding_order_workorder",
        "mes_order_bindings",
        ["order_id", "workorder_no"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_mes_order_binding_order_workorder", "mes_order_bindings", type_="unique")
    op.drop_column("mes_order_bindings", "mes_end_at")
    op.drop_column("mes_order_bindings", "mes_start_at")
    op.drop_column("mes_order_bindings", "plan_qty")
    op.drop_column("mes_order_bindings", "material_name")
    op.create_unique_constraint("uq_mes_order_binding_order", "mes_order_bindings", ["order_id"])
