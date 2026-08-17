"""WeChat Work message templates for approval notifications."""
from app.config import get_settings


def _node_label(node_id: int) -> str:
    """Return human-readable node label."""
    labels = {
        1: "客户下单",
        2: "下ERP订单",
        3: "订单评审",
        4: "采购订单申请",
        5: "出货申请",
        6: "出货财务复核",
    }
    return labels.get(node_id, f"节点 {node_id}")


def approval_notice(inquiry_no: str | None, order_id: int, node_id: int, customer: str,
                     amount: float, wait_minutes: int = 0) -> dict:
    """Build the textcard fields for an initial approval notice."""
    settings = get_settings()
    node_label = _node_label(node_id)
    return {
        "title": f"[待审批] 询案 {inquiry_no or '暂无询案号'}",
        "description": (
            f'<div class="normal">'
            f"节点: {node_id} {node_label}<br>"
            f"客户: {customer}<br>"
            f"金额: {amount:,.0f}<br>"
            f"已等待: {wait_minutes} 分钟"
            f"</div>"
        ),
        "url": f"{settings.app_base_url}/orders/{order_id}",
        "btntxt": "立即审批",
    }


def timeout_reminder(inquiry_no: str | None, order_id: int, node_id: int,
                      wait_minutes: int, reminder_count: int) -> dict:
    """Build the textcard fields for a timeout reminder."""
    settings = get_settings()
    node_label = _node_label(node_id)
    return {
        "title": f"[超时提醒] 询案 {inquiry_no or '暂无询案号'}",
        "description": (
            f'<div class="highlight">'
            f"节点: {node_id} {node_label}<br>"
            f"已等待: {wait_minutes} 分钟<br>"
            f"请尽快处理 (第 {reminder_count} 次提醒)"
            f"</div>"
        ),
        "url": f"{settings.app_base_url}/orders/{order_id}",
        "btntxt": "立即审批",
    }
