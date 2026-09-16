"""Provision inquiry workflow users and, only with an explicit flag, remove old orders."""
from __future__ import annotations

import argparse
import asyncio

from sqlalchemy import delete, func, select

from app.auth.models import User
from app.auth.routes import hash_password
from app.dashboard.models import DashboardActivity
from app.db.session import async_session
from app.orders.models import Approval, InquiryFileEvent, InquiryFileVersion, InquiryFile, NotificationOutbox, OrderArchive, OrderHistory, Order
from app.workflow.inquiry_stages import (
    BOM_SUPPLEMENT, DRAWING_CONFIRM, DRAWING_EMAIL_UPLOAD, FINANCE_REFERENCE_PRICE, FINAL_PRICE_CONFIRM,
    PROJECT_FORM_SUBMIT, PROJECT_FORM_SUPPLEMENT, RD_MATERIAL_CONFIRM,
)
from app.workflow.level_models import LevelApprovalRecord, OrderCurrentLevel, OrderStageAssignee


BUSINESS_USERS = [
    ("yz", "业助"), ("yf", "研发"), ("cw", "财务"), ("mc", "MC"), ("pc", "PC"),
    ("ywzg", "业务主管"), ("gczg", "工程主管"), ("gyzg", "工艺主管"),
    ("zczg", "资材主管"), ("cgzg", "采购主管"), ("pzzg", "品质主管"),
]
STAGE_USERNAMES = {
    BOM_SUPPLEMENT: ["yz"],
    FINANCE_REFERENCE_PRICE: ["cw"],
    FINAL_PRICE_CONFIRM: ["ywzg"],
    DRAWING_EMAIL_UPLOAD: ["gczg"],
    DRAWING_CONFIRM: ["gyzg"],
    PROJECT_FORM_SUBMIT: ["yz"],
    PROJECT_FORM_SUPPLEMENT: ["yf"],
    RD_MATERIAL_CONFIRM: ["yf"],
}


async def counts(db):
    models = {
        "orders": Order, "order_history": OrderHistory, "approvals": Approval,
        "level_approval_records": LevelApprovalRecord, "order_current_levels": OrderCurrentLevel,
        "notification_outbox": NotificationOutbox, "dashboard_activity": DashboardActivity,
    }
    return {name: await db.scalar(select(func.count(model.id if hasattr(model, "id") else model.order_id))) for name, model in models.items()}


async def apply_users(db):
    existing = {user.wecom_userid: user for user in (await db.execute(select(User))).scalars()}
    reusable = [existing.get("user1"), existing.get("user2"), existing.get("user3")]
    users = {}
    for index, (username, name) in enumerate(BUSINESS_USERS):
        user = existing.get(username) or (reusable[index] if index < len(reusable) else None)
        if user is None:
            user = User(wecom_userid=username, display_name=name, password_hash=hash_password("123456"), role="approver")
            db.add(user)
        else:
            user.wecom_userid = username
            user.display_name = name
            user.password_hash = hash_password("123456")
            user.role = "approver"
        user.is_active = True
        user.wecom_status = 1
        user.can_create_orders = True
        users[username] = user
    await db.flush()
    await db.execute(delete(OrderStageAssignee))
    for stage_code, usernames in STAGE_USERNAMES.items():
        for username in usernames:
            db.add(OrderStageAssignee(stage_code=stage_code, user_id=users[username].id))


async def delete_order_records(db):
    await db.execute(delete(DashboardActivity))
    await db.execute(delete(LevelApprovalRecord))
    await db.execute(delete(OrderCurrentLevel))
    await db.execute(delete(Approval))
    await db.execute(delete(NotificationOutbox))
    await db.execute(delete(OrderArchive))
    await db.execute(delete(InquiryFileEvent))
    await db.execute(delete(InquiryFileVersion))
    await db.execute(delete(InquiryFile))
    await db.execute(delete(OrderHistory))
    await db.execute(delete(Order))


async def main(confirm_delete_orders: bool, apply_user_changes: bool):
    async with async_session() as db:
        before = await counts(db)
        print("当前订单关联记录：", before)
        if apply_user_changes:
            await apply_users(db)
            print("已配置账号：", ", ".join(username for username, _ in BUSINESS_USERS), "；已保留：admin、boss")
        if confirm_delete_orders:
            await delete_order_records(db)
            print("已删除订单及全部关联审批、流转、通知与看板活动记录")
        await db.commit()
        print("执行后订单关联记录：", await counts(db))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply-users", action="store_true", help="创建或更新11个业务账号")
    parser.add_argument("--confirm-delete-orders", action="store_true", help="确认删除全部订单及关联记录")
    args = parser.parse_args()
    asyncio.run(main(args.confirm_delete_orders, args.apply_users))
