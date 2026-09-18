"""[Node 6] 尾款结清 — auto-processing agent."""
from app.workflow.state import OrderState


async def node_06_final_payment(state: OrderState) -> OrderState:
    """Calculate final payment, close order."""
    state["current_node"] = 6
    state["status"] = "pending"
    state["agent_output"] = "[尾款结清] auto-processing complete, awaiting responsible handler"
    return state
