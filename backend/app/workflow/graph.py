"""LangGraph workflow builder with 6 nodes and conditional routing.

The conditional routing (add_conditional_edges) is applied at the application
layer in orders/service.py via the approve_order function, which sets
target_node on the state before invoking the graph.
"""
from langgraph.graph import StateGraph, END
from app.workflow.state import OrderState
from app.workflow.nodes.node_01 import node_01_order_input
from app.workflow.nodes.node_02 import node_02_tech_review
from app.workflow.nodes.node_03 import node_03_production_schedule
from app.workflow.nodes.node_04 import node_04_production_exec
from app.workflow.nodes.node_05 import node_05_quality_check
from app.workflow.nodes.node_06 import node_06_final_payment

# Node registry: node_id -> { name, handler, label }
NODES: dict[int, dict] = {
    1: {"name": "node_01", "handler": node_01_order_input, "label": "订单录入与初审"},
    2: {"name": "node_02", "handler": node_02_tech_review, "label": "技术评审/工艺设计"},
    3: {"name": "node_03", "handler": node_03_production_schedule, "label": "生产排期"},
    4: {"name": "node_04", "handler": node_04_production_exec, "label": "生产执行"},
    5: {"name": "node_05", "handler": node_05_quality_check, "label": "质检验收"},
    6: {"name": "node_06", "handler": node_06_final_payment, "label": "尾款结清"},
}


def build_workflow() -> StateGraph:
    """Build and compile the 6-node order processing workflow.

    Uses simple add_edge for verification. Conditional routing
    (approver choosing target node) is handled at the API layer.
    """
    workflow = StateGraph(OrderState)

    for node_def in NODES.values():
        workflow.add_node(node_def["name"], node_def["handler"])

    workflow.set_entry_point("node_01")

    # Linear chain: node_01 -> node_02 -> ... -> node_06
    workflow.add_edge("node_01", "node_02")
    workflow.add_edge("node_02", "node_03")
    workflow.add_edge("node_03", "node_04")
    workflow.add_edge("node_04", "node_05")
    workflow.add_edge("node_05", "node_06")
    workflow.add_edge("node_06", END)

    return workflow.compile()
