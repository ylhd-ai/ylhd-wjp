"""LangGraph workflow state definition."""
from typing import Optional, TypedDict


class OrderState(TypedDict, total=False):
    """State object passed between workflow nodes."""
    order_id: int
    inquiry_no: str
    current_node: int               # 当前节点编号 1-6
    status: str                     # pending / in_progress / paused / terminated / completed
    customer_name: str
    amount: float
    product_desc: str
    delivery_date: str
    agent_output: str               # 当前子 Agent 处理结果
    target_node: Optional[int]      # 处理人选择的跳转目标, None = 流程结束
    error: Optional[str]            # 异常信息
