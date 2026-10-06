"""add read-only MES bindings and snapshots"""
from alembic import op
import sqlalchemy as sa

revision = "038_add_mes_snapshots"
down_revision = "037_stage_escalation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("erp_runtime_config", sa.Column("mes_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("erp_runtime_config", sa.Column("mes_sync_interval_minutes", sa.Integer(), nullable=False, server_default="5"))
    op.create_table(
        "mes_order_bindings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workorder_no", sa.String(128), nullable=False),
        sa.Column("woid", sa.String(64)), sa.Column("mtid", sa.String(64)),
        sa.Column("material_code", sa.String(128)),
        sa.Column("match_status", sa.String(16), nullable=False, server_default="matched"),
        sa.Column("error_message", sa.Text()), sa.Column("last_matched_at", sa.DateTime()),
        sa.Column("last_route_sync_at", sa.DateTime()), sa.Column("last_progress_sync_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("order_id", name="uq_mes_order_binding_order"),
    )
    for name, column in (("order_id", "order_id"), ("workorder_no", "workorder_no"), ("woid", "woid"), ("mtid", "mtid"), ("material_code", "material_code"), ("match_status", "match_status")):
        op.create_index(f"ix_mes_order_bindings_{name}", "mes_order_bindings", [column])
    op.create_table(
        "mes_route_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("binding_id", sa.Integer(), sa.ForeignKey("mes_order_bindings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("mtid", sa.String(64), nullable=False), sa.Column("route_json", sa.Text(), nullable=False),
        sa.Column("source_route_id", sa.String(64)), sa.Column("fetched_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("binding_id", name="uq_mes_route_binding"),
    )
    op.create_index("ix_mes_route_snapshots_binding_id", "mes_route_snapshots", ["binding_id"])
    op.create_index("ix_mes_route_snapshots_mtid", "mes_route_snapshots", ["mtid"])
    op.create_index("ix_mes_route_snapshots_fetched_at", "mes_route_snapshots", ["fetched_at"])
    op.create_table(
        "mes_procedure_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("binding_id", sa.Integer(), sa.ForeignKey("mes_order_bindings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("wopid", sa.String(64), nullable=False), sa.Column("workorder_no", sa.String(128), nullable=False),
        sa.Column("procedure_order", sa.Integer()), sa.Column("procedure_name", sa.String(255)),
        sa.Column("plan_qty", sa.Float()), sa.Column("arranged_qty", sa.Float()), sa.Column("completed_qty", sa.Float()), sa.Column("pending_qty", sa.Float()),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"), sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("binding_id", "wopid", name="uq_mes_procedure_binding_wopid"),
    )
    for name, column in (("binding_id", "binding_id"), ("workorder_no", "workorder_no"), ("procedure_order", "procedure_order"), ("status", "status"), ("fetched_at", "fetched_at")):
        op.create_index(f"ix_mes_procedure_snapshots_{name}", "mes_procedure_snapshots", [column])


def downgrade() -> None:
    for name in ("binding_id", "workorder_no", "procedure_order", "status", "fetched_at"):
        op.drop_index(f"ix_mes_procedure_snapshots_{name}", table_name="mes_procedure_snapshots")
    op.drop_table("mes_procedure_snapshots")
    for name in ("binding_id", "mtid", "fetched_at"):
        op.drop_index(f"ix_mes_route_snapshots_{name}", table_name="mes_route_snapshots")
    op.drop_table("mes_route_snapshots")
    for name in ("order_id", "workorder_no", "woid", "mtid", "material_code", "match_status"):
        op.drop_index(f"ix_mes_order_bindings_{name}", table_name="mes_order_bindings")
    op.drop_table("mes_order_bindings")
    op.drop_column("erp_runtime_config", "mes_sync_interval_minutes")
    op.drop_column("erp_runtime_config", "mes_enabled")
