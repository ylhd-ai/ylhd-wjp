"""WeChat Work message templates for approval notifications."""
from app.config import get_settings


def _node_label(node_id: int) -> str:
    """Return human-readable node label."""
    labels = {
        1: "订单录入与初审",
        2: "技术评审/工艺设计",
        3: "生产排期",
        4: "生产执行",
        5: "质检验收",
        6: "尾款结清",
    }
    return labels.get(node_id, f"节点 {node_id}")


def approval_notice(order_no: str, node_id: int, customer: str,
                     amount: float, wait_minutes: int = 0) -> dict:
    """Build the textcard fields for an initial approval notice."""
    settings = get_settings()
    node_label = _node_label(node_id)
    return {
        "title": f"[待审批] 订单 #{order_no}",
        "description": (
            f'<div class="normal">'
            f"节点: {node_id} {node_label}<br>"
            f"客户: {customer}<br>"
            f"金额: {amount:,.0f}<br>"
            f"已等待: {wait_minutes} 分钟"
            f"</div>"
        ),
        "url": f"{settings.app_base_url}/orders/{order_no}",
        "btntxt": "立即审批",
    }


def timeout_reminder(order_no: str, node_id: int,
                      wait_minutes: int, reminder_count: int) -> dict:
    """Build the textcard fields for a timeout reminder."""
    settings = get_settings()
    node_label = _node_label(node_id)
    return {
        "title": f"[超时提醒] 订单 #{order_no}",
        "description": (
            f'<div class="highlight">'
            f"节点: {node_id} {node_label}<br>"
            f"已等待: {wait_minutes} 分钟<br>"
            f"请尽快处理 (第 {reminder_count} 次提醒)"
            f"</div>"
        ),
        "url": f"{settings.app_base_url}/orders/{order_no}",
        "btntxt": "立即审批",
    }