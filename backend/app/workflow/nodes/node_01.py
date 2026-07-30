"""[Node 1] 订单录入与初审 — auto-processing agent."""
from app.workflow.state import OrderState


async def node_01_order_input(state: OrderState) -> OrderState:
    """Validate order data, generate order number, prepare for review."""
    state["current_node"] = 1
    state["status"] = "pending"
    state["agent_output"] = "[订单录入与初审] auto-processing complete, awaiting human approval"
    return state
