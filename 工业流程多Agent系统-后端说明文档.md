# 工业流程多Agent系统 —— 后端说明文档

> 本文档为「工业流程多Agent系统-初步试用方案」的后端部分提取，供后端开发人员参考。
> 原始文档版本: v1.2 | 编制日期: 2026-07-20

---

## 1. 项目概述

### 1.1 目标

构建一套基于多 Agent 架构的工业流程管理系统，覆盖从订单输入到尾款结清的完整链路，支持人工审批、流程跳转、企业微信通知和全链路数据监控。

### 1.2 核心需求

| 编号 | 需求 | 说明 |
|---|---|---|
| R1 | 六节点流程引擎 | 从订单输入到尾款结清共 6 个节点，每节点为独立子 Agent 系统 |
| R2 | 多角色人工审批 | 不同节点由不同用户审批，支持指定跳转到任意下游节点 |
| R3 | 企业微信集成 | 局域网环境，通过企业微信自建应用向个人推送审批通知和超时提醒 |
| R4 | 数据全览 | 实时 Dashboard 观察所有订单运行状态 |
| R5 | 长期归档 | 订单数据、审批记录持久化存储，定期导出归档 |
| R6 | 局域网部署 | 整套系统在局域网内运行，不依赖公网服务 |

### 1.3 6 个流程节点

```
[1] 订单录入与初审 --> [2] 技术评审/工艺设计 --> [3] 生产排期 --> [4] 生产执行 --> [5] 质检验收 --> [6] 尾款结清
```

- 每个节点包含: **子 Agent 自动处理逻辑** + **人工审批关卡**
- 审批人通过后可选择跳转到预设的任意下游节点（不仅限于相邻节点）

---

## 2. 技术选型（后端）

| 层次 | 技术 | 理由 |
|---|---|---|
| 后端框架 | Python 3.11+ / FastAPI | 异步高性能，生态丰富，适合 Agent 开发 |
| 工作流引擎 | LangGraph | 原生支持有向图、条件路由、状态持久化和人工审批注入点 |
| Agent 框架 | LangChain / LangGraph Agent | 每个节点是一个独立 sub-agent，有独立的 prompt 和工具 |
| 数据库 | MySQL 8.0 | 订单状态、审批记录、用户数据 |
| 缓存/调度 | Redis | 超时计时器、会话缓存、消息去重 |
| 后台 Worker | Celery + Outbox 模式 | 消息投递可靠性保障、自动重试（指数退避）、超时调度、归档导出 |
| 消息推送 | 企业微信自建应用消息推送 | 审批通知、超时提醒 |
| 数据归档 | Parquet + CSV 导出 | 定期归档，可离线分析 |

---

## 3. 用户模型与权限（后端）

### 3.1 角色体系

| 角色 | 权限 | 典型用户 |
|---|---|---|
| admin | 全览所有订单、配置节点跳转规则、分配审批人、管理用户 | 工厂管理者 |
| approver | 审批自己负责节点的订单、查看个人审批历史 | 各节点负责人 |
| viewer | 只读查看全览 Dashboard，不能操作 | 老板/外部审计 |

### 3.2 节点-用户映射

```sql
CREATE TABLE node_approvers (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    node_id       INTEGER NOT NULL,            -- 节点编号 1-6
    user_id       INTEGER NOT NULL,            -- 审批人 ID
    approval_mode VARCHAR(20) DEFAULT "any",   -- "any"=任一人通过即放行, "all"=所有人通过才放行
    UNIQUE(node_id, user_id)
);
```

两种审批模式:
- **抢单模式 (any)**: 任一人审批通过即流转
- **会签模式 (all)**: 配置的所有人都通过才放行

### 3.3 跳转规则配置

```sql
CREATE TABLE node_transitions (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    from_node   INTEGER NOT NULL,   -- 来源节点
    to_node     INTEGER NOT NULL,   -- 可跳转的目标节点
    UNIQUE(from_node, to_node)
);
```

**默认跳转配置:**

| 来源节点 | 可跳转至 |
|---|---|
| [1] 订单录入与初审 | [2] 技术评审 |
| [2] 技术评审/工艺设计 | [3] 生产排期, (驳回) [1] |
| [3] 生产排期 | [4] 生产执行 |
| [4] 生产执行 | [5] 质检验收 |
| [5] 质检验收 | [6] 尾款结清, (驳回) [4] |
| [6] 尾款结清 | (流程结束) |

> 跳转规则通过 Admin 的「流程配置」页面以可视化方式操作，前端操作后调用 API 写入数据库。

### 3.4 用户数据与企微通讯录接轨

系统用户数据以**企业微信通讯录为唯一身份数据源（Source of Truth）**。

**接轨原则:**

- **身份信息**（姓名、部门、账号状态、头像、手机号）从企微通讯录 API 自动同步，不在系统内手动维护
- **业务信息**（角色 role、密码、节点审批分配）由 Admin 在系统内管理，企微不管
- 企微中已离/禁用的用户自动无法登录系统
- 新员工加入企微后，凌晨自动同步到系统，默认赋予 `viewer` 角色，Admin 后续分配具体角色

**三种同步机制:**

| 机制 | 触发时机 | 说明 |
|---|---|---|
| 每日全量同步 | 每天 02:00（Celery Beat 定时） | 拉取企微通讯录全量 upsert 到 users 表 |
| 登录时校验 | 用户每次登录 | 检查 `wecom_status == 1`，企微已禁用的账号拒绝登录 |
| Admin 手动同步 | Admin 在用户管理页点「同步企微用户」 | 即时触发全量同步 |

---

## 4. 用户隔离机制（后端）

### 4.1 隔离规则

```
订单可见性规则:
  admin:   所有订单 x 所有节点
  viewer:  所有订单摘要（只读，不能进入详情/操作）
  approver: 仅能看到满足以下条件之一的订单:
    - 订单当前所在节点是自己负责的审批节点
    - 自己之前审批过的订单（历史追溯）
```

### 4.2 实现方式

- **FastAPI 中间件**: 每个请求注入 current_user，业务查询自动附加过滤条件
- **SQL 查询层**: 所有订单查询统一加上 `WHERE current_node_id IN (:approver_node_ids)` 或 `WHERE id IN (SELECT order_id FROM approvals WHERE approver_id = :user_id)`
- **数据库层面保证**: 即使 API 层有 bug，SQL 过滤也能兜底

---

## 5. 审批流程（后端核心）

### 5.1 完整时序

```
订单进入节点
    |
    v
LangGraph Node 执行子 Agent 自动处理
    |
    v
+-- 数据库事务（原子操作）------------------+
|  UPDATE orders SET status="pending"     |
|  INSERT INTO notification_outbox        |  <- 通知写入 outbox
|    (order_id,touser,msg_type,content)   |
+-----------------------------------------+
    |
    v
后台 Celery Worker 扫描 outbox (每 5 秒)
    |
    +-- status="pending" 且 retry_count < 5
    |       |
    |       +-- 调用企微 API 发送消息卡片给个人
    |       |       |
    |       |       +-- 成功 -> UPDATE status="sent"
    |       |       |          Redis SET timeout key EX 1800
    |       |       |
    |       |       +-- 失败 -> retry_count++
    |       |                   指数退避重试 (1s/2s/4s/8s/16s)
    |       |                   retry_count >= 5 -> status="failed"
    |       |                   通知 admin 人工介入
    |       |
    |       v (发送成功)
    |
    +-- 审批人在 Web 页面操作 <- 用户点击卡片链接跳转
            |
            +-- 审批事务（原子操作）:
            |     1. UPDATE orders 状态流转/驳回
            |     2. INSERT INTO order_history (审计)
            |     3. DELETE FROM notification_outbox
            |        WHERE order_id = :oid AND status = "pending"
            |     4. Redis DEL order:{oid}:timeout_*
            |
            +-- 若订单流转到下一节点 -> 回到「订单进入节点」循环
            +-- 若到达节点 6 完结 -> 触发终态清理任务
    |
    +-- Redis key 过期 -> 触发超时回调
            |
            +-- Worker 再次扫描 outbox 发送超时提醒
            +-- 重置计时器，最多重复 5 次
```

**Outbox 模式原理:**

> 传统「直接调用 API 发消息」方式有致命缺陷: 订单状态已更新但网络抖动导致消息没发出，审批人就永远不知道。Outbox 模式将消息写入与订单状态变更放在**同一个数据库事务**里——两者要么同时成功要么同时回滚。后台 Worker 异步扫描 outbox 表投递消息，确保至少一次送达（At-Least-Once）。即使服务器宕机，重启后未发送的消息不丢失。

### 5.2 超时策略

| 配置项 | 默认值 | 说明 |
|---|---|---|
| 首次超时 | 30 分钟 | 订单进入节点后首次提醒 |
| 重复间隔 | 15 分钟 | 超时后每 15 分钟重复提醒 |
| 最大提醒次数 | 5 次 | 超过后不再提醒，标记为"超时未处理" |
| 升级通知 | 是 | 第 3 次超时后同时通知 admin |

---

## 6. API 设计

### 6.1 认证接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/login` | 企微 UserID + 密码登录，返回 JWT |
| POST | `/api/auth/refresh` | 刷新 JWT token |

### 6.2 订单接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/orders` | 订单列表（按角色自动过滤），支持分页/筛选 |
| GET | `/api/orders/{id}` | 订单详情 |
| POST | `/api/orders` | 创建新订单 |
| POST | `/api/orders/{id}/approve` | 审批操作（通过/驳回 + 跳转目标节点 + 备注） |
| GET | `/api/orders/{id}/history` | 订单流转历史 |

### 6.3 配置接口（Admin）

| 方法 | 路径 | 说明 |
|---|---|---|
| PUT | `/api/config/transitions` | 批量更新节点跳转规则 |
| PUT | `/api/config/approvers` | 批量更新节点审批人绑定 |
| GET | `/api/config/transitions` | 查询当前跳转规则 |
| GET | `/api/config/approvers` | 查询当前审批人配置 |

### 6.4 用户管理接口（Admin）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/admin/users` | 用户列表 |
| PUT | `/api/admin/users/{id}` | 修改用户角色/审批节点 |
| POST | `/api/admin/users/sync` | 从企微通讯录同步用户 |

### 6.5 数据看板接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/dashboard/summary` | 汇总数据（今日新增、待审批、进行中、本月完成） |
| GET | `/api/dashboard/node-distribution` | 各节点订单数量分布 |
| GET | `/api/dashboard/avg-time` | 各节点平均耗时 |
| GET | `/api/dashboard/sse/stream` | SSE 实时数据推送 |

### 6.6 审批接口核心逻辑

```python
@router.post("/api/orders/{order_id}/approve")
async def approve_order(
    order_id: int,
    body: ApprovalRequest,
    current_user: User = Depends(get_current_user)
):
    # 1. 权限校验: 当前用户必须是该订单当前节点的审批人
    order = await get_order(order_id)
    if not can_approve(current_user, order.current_node_id):
        raise HTTPException(403)

    # 2. 审批人选择跳转目标
    target_node_id = body.target_node_id
    allowed_targets = await get_allowed_targets(order.current_node_id)
    if target_node_id not in allowed_targets:
        raise HTTPException(400, "不允许跳转到该节点")

    # 3. 事务性操作: 乐观锁防并发
    async with db.transaction():
        # 乐观锁检查
        result = await db.execute(
            "UPDATE orders SET status="approved", current_node_id=:target, "
            "version=version+1 "
            "WHERE id=:oid AND version=:ver",
            {"oid": order_id, "target": target_node_id, "ver": order.version}
        )
        if result.rowcount == 0:
            raise HTTPException(409, "订单已被他人处理，请刷新页面")

        # 记录审批历史
        await db.execute(
            "INSERT INTO order_history (order_id, from_node, to_node, "
            "action, operator, comment) VALUES "
            "(:oid, :from, :to, :action, :uid, :comment)",
            {"oid": order_id, "from": order.current_node_id,
             "to": target_node_id, "action": body.action,
             "uid": current_user.id, "comment": body.comment}
        )

        # 清理 outbox 和 Redis
        await db.execute(
            "DELETE FROM notification_outbox WHERE order_id=:oid AND status="pending"",
            {"oid": order_id}
        )
        await redis.delete(f"order:{order_id}:timeout_*")
```

---

## 7. 工作流引擎设计

### 7.1 LangGraph 架构

每个流程节点是一个独立的子 Agent 系统:

```python
# app/workflow/graph.py
from langgraph.graph import StateGraph, END

class OrderState(TypedDict):
    order_id: int
    current_node: int       # 当前节点编号 1-6
    status: str             # pending / approved / rejected
    order_data: dict        # 订单数据
    agent_output: str       # 当前子 Agent 处理结果
    target_node: Optional[int]  # 审批人选择的跳转目标

def build_workflow() -> StateGraph:
    workflow = StateGraph(OrderState)

    # 添加6个节点
    workflow.add_node("node_01", node_01_order_input)
    workflow.add_node("node_02", node_02_tech_review)
    workflow.add_node("node_03", node_03_production_schedule)
    workflow.add_node("node_04", node_04_production_exec)
    workflow.add_node("node_05", node_05_quality_check)
    workflow.add_node("node_06", node_06_final_payment)

    # 条件路由: 根据审批结果决定下一节点
    workflow.add_conditional_edges(
        "node_01", route_after_approval, {2: "node_02", END: END}
    )
    workflow.add_conditional_edges(
        "node_02", route_after_approval, {1: "node_01", 3: "node_03", END: END}
    )
    # ... 其他节点类似配置

    return workflow.compile()
```

### 7.2 状态持久化

LangGraph 工作流状态持久化到 MySQL（不使用内存/文件 checkpoint），防止断电或进程崩溃导致流程状态丢失。每个订单的 checkpoint 在订单完结后清理。

---

## 8. 数据与存储

### 8.1 核心数据表

| 表名 | 用途 |
|---|---|
| users | 用户信息（企微同步 + 本地业务字段） |
| orders | 订单主表 |
| order_history | 订单流转历史（审计日志） |
| approvals | 审批记录 |
| node_approvers | 节点审批人映射 |
| node_transitions | 节点跳转规则 |
| notification_outbox | 企微通知发件箱 |
| langgraph_checkpoints | 工作流状态持久化 |

### 8.2 users 表结构

```sql
CREATE TABLE users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    wecom_userid  VARCHAR(64) NOT NULL UNIQUE,   -- 企微 UserID（唯一标识）
    display_name  VARCHAR(64) NOT NULL,           -- 姓名（企微同步）
    password_hash VARCHAR(255) NOT NULL,          -- bcrypt 哈希
    role          VARCHAR(20) DEFAULT "viewer",   -- admin / approver / viewer
    is_active     BOOLEAN DEFAULT TRUE,           -- 本地冻结开关
    wecom_status  TINYINT DEFAULT 1,              -- 1=启用 0=已离职（企微同步）
    wecom_synced_at DATETIME,                     -- 最后同步时间
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### 8.3 数据安全与容灾

| 机制 | 说明 |
|---|---|
| Redis AOF 持久化 | `appendonly yes`，服务器断电后重启可恢复 |
| MySQL crash-safe | `sync_binlog=1` + `innodb_flush_log_at_trx_commit=1`，确保事务不丢 |
| LangGraph 状态 MySQL 化 | 不使用内存/文件 checkpoint |
| 每日自动备份 | Celery Beat 定时任务，备份到 `archive/backups/` |

### 8.4 数据清理机制

三层清理:

1. **审批即时清理**: 订单被审批时，即时删除 outbox 中该订单的 pending 通知 + 清理 Redis timeout key
2. **订单完结清理**: 订单到达节点 6 完成后，清理 LangGraph checkpoint
3. **定时兜底清理**:
   - 03:30 清理 7 天前已发送的通知
   - 04:00 删除 7 天前的备份文件
   - 04:30 清理已完成订单的残留 checkpoint
   - 每小时清理无对应活跃订单的 Redis 缓存 key

---

## 9. 企业微信集成（后端）

### 9.1 集成前提

- 企业微信管理后台创建**自建应用**
- 应用在企业微信客户端**工作台可见**，确保审批人都在可见范围内
- 记录每个审批人的企业微信 **UserID**（存入 `users.wecom_userid` 字段）
- 自建应用无需公网回调 URL，仅用于主动向个人推送消息

### 9.2 配置文件

```yaml
# config/wecom.yaml
wecom:
  corpid: "ww1234567890abcdef"
  agentid: 1000002
  secret: "xxxxxxxxxxxxxxxxxxxxxxxxxxxx"       # 消息推送 Secret
  contact_secret: "yyyyyyyyyyyyyyyyyyyyyyy"     # 通讯录同步 Secret（单独获取）

timeout:
  first_reminder_minutes: 30
  repeat_interval_minutes: 15
  max_reminders: 5
  escalation_after: 3

app_url: "http://192.168.1.100:3000"
```

### 9.3 消息推送流程

```
FastAPI 后端
    |
    +-> GET https://qyapi.weixin.qq.com/cgi-bin/gettoken?corpid=xxx&corpsecret=xxx
    |     取得 access_token
    |
    +-> POST https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token=xxx
    |     Body: { "touser": "LiGong", "msgtype": "textcard", ... }
    |
    v
  审批人个人企微收到消息卡片
```

**初次通知 (textcard):**

```json
{
    "touser": "LiGong",
    "msgtype": "textcard",
    "agentid": 1000002,
    "textcard": {
        "title": "[待审批] 订单 #PO-2026-0042",
        "description": "<div class=\"normal\">节点: 2 技术评审/工艺设计<br>申请人: 张三<br>金额: 128000<br>已等待: 0 分钟</div>",
        "url": "http://192.168.1.100:3000/orders/PO-2026-0042",
        "btntxt": "立即审批"
    }
}
```

**超时提醒 (textcard):**

```json
{
    "touser": "LiGong|WangGong",
    "msgtype": "textcard",
    "agentid": 1000002,
    "textcard": {
        "title": "[超时提醒] 订单 #PO-2026-0042",
        "description": "<div class=\"highlight\">节点: 2 技术评审/工艺设计<br>已等待: 30 分钟<br>请尽快处理</div>",
        "url": "http://192.168.1.100:3000/orders/PO-2026-0042",
        "btntxt": "立即审批"
    }
}
```

> `touser` 使用用户的企微 UserID（如 `LiGong`），多人时用 `|` 分隔。

### 9.4 消息推送频率限制

企微自建应用消息接口有频率限制: 每个应用每分钟最多 **200 次**调用。正常试用场景下不会触发限制，但仍建议用 Redis 做去重和降速。

### 9.5 通讯录同步机制

**每日全量同步（Celery Beat 定时任务）:**

每天凌晨 02:00 拉取企微通讯录 department_id=1 下所有用户（fetch_child=1 递归子部门），upsert 到 users 表。

```python
# app/tasks/sync_wecom_users.py
import httpx

async def get_wecom_contact_token():
    """通讯录 API 用独立 secret"""
    cached = await redis.get("wecom:contact_token")
    if cached:
        return cached
    resp = await httpx.get(
        "https://qyapi.weixin.qq.com/cgi-bin/gettoken",
        params={"corpid": settings.WECOM_CORPID, "corpsecret": settings.WECOM_CONTACT_SECRET}
    )
    data = resp.json()
    token = data["access_token"]
    await redis.set("wecom:contact_token", token, ex=data["expires_in"] - 300)
    return token

@celery_app.task(name="sync_wecom_users")
async def sync_wecom_users():
    """每日 02:00 全量同步企微通讯录 -> users 表"""
    token = await get_wecom_contact_token()

    resp = await httpx.get(
        "https://qyapi.weixin.qq.com/cgi-bin/user/simplelist",
        params={"access_token": token, "department_id": 1, "fetch_child": 1}
    )
    wecom_users = resp.json()["userlist"]

    seen_ids = set()
    for wu in wecom_users:
        seen_ids.add(wu["userid"])
        await db.execute("""
            INSERT INTO users (wecom_userid, display_name, wecom_status, wecom_synced_at)
            VALUES (:uid, :name, :status, NOW())
            ON DUPLICATE KEY UPDATE
                display_name = VALUES(display_name),
                wecom_status = VALUES(wecom_status),
                wecom_synced_at = NOW()
        """, {"uid": wu["userid"], "name": wu["name"], "status": wu["status"]})

    # 企微已不存在的用户 -> 标记 wecom_status=0
    await db.execute("""
        UPDATE users SET wecom_status = 0
        WHERE wecom_userid NOT IN :seen AND wecom_status != 0
    """, {"seen": tuple(seen_ids)})

    await db.commit()
```

**登录时校验企微状态:**

```python
# app/auth/routes.py
@router.post("/api/auth/login")
async def login(body: LoginRequest):
    user = await db.fetch_one(
        "SELECT * FROM users WHERE wecom_userid = :uid", {"uid": body.wecom_userid}
    )
    if not user:
        raise HTTPException(401, "用户不存在")

    if not bcrypt.verify(body.password, user["password_hash"]):
        raise HTTPException(401, "密码错误")

    if user["wecom_status"] != 1:
        raise HTTPException(403, "企业微信账号已被禁用，请联系管理员")

    if not user["is_active"]:
        raise HTTPException(403, "账号已被管理员冻结")

    token = create_jwt({
        "user_id": user["id"],
        "wecom_userid": user["wecom_userid"],
        "role": user["role"],
    })

    return {"token": token, "user": {"name": user["display_name"], "role": user["role"]}}
```

### 9.6 为什么不用 OAuth2 扫码登录

企微 OAuth2 需要在管理后台配置可信域名并通过 ICP 备案验证，局域网 IP（如 `192.168.1.100`）无法通过验证。因此采用 `wecom_userid + 密码` 登录。如果未来有公网域名，可升级为 OAuth2 扫码登录。

### 9.7 企微集成配置清单

| 配置项 | 说明 | 在哪获取 |
|---|---|---|
| corpid | 企业 ID | 企微管理后台 -> 我的企业 |
| agentid | 自建应用 ID | 自建应用 -> 应用详情 |
| secret | 消息推送 secret | 自建应用 -> API 配置 |
| contact_secret | 通讯录同步 secret | 自建应用 -> API 配置（需先开启通讯录权限） |
| 通讯录权限 | 需手动开启 | 自建应用 -> 通讯录管理 -> 开启 |
| 可信 IP | 加入服务器 IP | 自建应用 -> 可信 IP 配置 |

---

## 10. 部署架构（后端）

### 10.1 部署拓扑

一台服务器运行全部后端服务，多台客户端电脑通过浏览器访问，无需安装任何软件。

```
                  服务器 (IP 固定为 192.168.1.100)
                  ================================
                  |     Docker Compose 一键拉起       |
                  |                                |
                  |  +--------------------------+  |
                  |  |  Nginx :80               |  |
                  |  |  - 托管前端静态文件         |  |
                  |  |  - 反向代理 /api/* -> :8000|  |
                  |  +--------------------------+  |
                  |  |  FastAPI :8000            |  |
                  |  +--------------------------+  |
                  |  |  MySQL :3306              |  |
                  |  +--------------------------+  |
                  |  |  Redis :6379              |  |
                  |  +--------------------------+  |
                  =====+===========================
                       | 局域网 (同一网段)
         +-------------+-------------+-------------+
         |             |             |             |
  +------v------+ +---v----+ +-----v-----+ +----v------+
  | 客户端浏览器   | | 浏览器  | | 浏览器     | | 浏览器    |
  | admin        | | approver| | approver  | | viewer    |
  +-------------+ +--------+ +-----------+ +-----------+
     所有设备访问: http://192.168.1.100
```

### 10.2 服务清单

| 服务 | 容器/进程 | 端口 | 说明 |
|---|---|---|---|
| Nginx | Docker | 80 | 前端静态文件托管 + API 反向代理 |
| FastAPI | Docker | 8000 (仅内网) | REST API + LangGraph 工作流 |
| MySQL | Docker | 3306 (仅内网) | 主数据库 |
| Redis | Docker | 6379 (仅内网) | 缓存/超时队列 |

### 10.3 Docker Compose

```yaml
version: "3.8"

services:
  mysql:
    image: mysql:8.0
    container_name: damo-mysql
    restart: unless-stopped
    environment:
      MYSQL_DATABASE: damo
      MYSQL_USER: damo
      MYSQL_PASSWORD: change_me_in_production
      MYSQL_ROOT_PASSWORD: change_me_root
    volumes:
      - mysqldata:/var/lib/mysql
      - ./config/my.cnf:/etc/mysql/conf.d/my.cnf:ro
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
      interval: 10s
      timeout: 5s
      retries: 5
    ports:
      - "127.0.0.1:3306:3306"

  redis:
    image: redis:7-alpine
    container_name: damo-redis
    restart: unless-stopped
    volumes:
      - redisdata:/data
      - ./config/redis.conf:/usr/local/etc/redis/redis.conf:ro
    command: redis-server /usr/local/etc/redis/redis.conf
    ports:
      - "127.0.0.1:6379:6379"

  backend:
    build: ./backend
    container_name: damo-backend
    restart: unless-stopped
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
    environment:
      DATABASE_URL: mysql+aiomysql://damo:change_me_in_production@mysql:3306/damo
      REDIS_URL: redis://redis:6379/0
      JWT_SECRET: replace_with_random_string
      WECOM_CORPID: ww1234567890abcdef
      WECOM_AGENTID: 1000002
      WECOM_SECRET: xxxxxxxxxxxxxxxxxxxxxxxxxxxx
      WECOM_CONTACT_SECRET: yyyyyyyyyyyyyyyyyyyy
    ports:
      - "127.0.0.1:8000:8000"
    volumes:
      - ./archive/exports:/app/archive/exports
      - ./archive/backups:/app/archive/backups

  nginx:
    image: nginx:alpine
    container_name: damo-nginx
    restart: unless-stopped
    depends_on:
      - backend
    ports:
      - "80:80"
    volumes:
      - ./frontend/dist:/usr/share/nginx/html:ro
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro

  worker:
    build: ./backend
    container_name: damo-worker
    restart: unless-stopped
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
    environment:
      DATABASE_URL: mysql+aiomysql://damo:change_me_in_production@mysql:3306/damo
      REDIS_URL: redis://redis:6379/0
      JWT_SECRET: replace_with_random_string
      WECOM_CORPID: ww1234567890abcdef
      WECOM_AGENTID: 1000002
      WECOM_SECRET: xxxxxxxxxxxxxxxxxxxxxxxxxxxx
      WECOM_CONTACT_SECRET: yyyyyyyyyyyyyyyyyyyy
    command: celery -A app.worker worker --loglevel=info --concurrency=2

  beat:
    build: ./backend
    container_name: damo-beat
    restart: unless-stopped
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_started
    environment:
      DATABASE_URL: mysql+aiomysql://damo:change_me_in_production@mysql:3306/damo
      REDIS_URL: redis://redis:6379/0
      JWT_SECRET: replace_with_random_string
      WECOM_CORPID: ww1234567890abcdef
      WECOM_AGENTID: 1000002
      WECOM_SECRET: xxxxxxxxxxxxxxxxxxxxxxxxxxxx
      WECOM_CONTACT_SECRET: yyyyyyyyyyyyyyyyyyyy
    command: celery -A app.worker beat --loglevel=info

volumes:
  mysqldata:
  redisdata:
```

**Celery Beat 调度汇总:**

| 时间 | 任务 | 说明 |
|---|---|---|
| 02:00 | `sync_wecom_users` | 企微通讯录全量同步 |
| 03:00 | `backup_database` | 每日数据库备份 |
| 03:30 | `cleanup_outbox` | 清理 7 天前已发送通知 |
| 04:00 | `cleanup_old_backups` | 删除 7 天前备份文件 |
| 04:30 | `cleanup_stale_checkpoints` | 清理已完成订单的残留状态 |
| 每小时 | `cleanup_stale_redis_keys` | 清理无对应活跃订单的缓存 |

### 10.4 Nginx 配置

```nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        # SSE 长连接（数据看板实时刷新用）
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 3600s;
    }
}
```

### 10.5 首次部署步骤

```bash
# 1. 拉取代码
cd /opt && git clone <仓库地址> damo && cd damo

# 2. 构建前端静态文件
cd frontend && npm install && npm run build && cd ..

# 3. 修改配置文件（docker-compose.yml 中的密码、JWT_SECRET、企微凭证）

# 4. 一键启动
docker-compose up -d
```

### 10.6 日常运维

| 操作 | 命令 |
|---|---|
| 重启全部服务 | `docker-compose restart` |
| 查看日志 | `docker-compose logs -f backend` |
| 更新代码后重新部署 | `git pull && cd frontend && npm run build && cd .. && docker-compose up -d --build` |
| 数据库备份 | `docker exec damo-mysql mysqldump -u damo -p damo > backup_$(date +%Y%m%d).sql` |
| 查看运行状态 | `docker-compose ps` |

---

## 11. 目录结构（后端）

```
damo/
  backend/
    app/
      main.py                # FastAPI 应用入口
      config.py              # 配置管理
      auth/                  # 认证模块
        models.py            # 用户模型
        middleware.py        # JWT 中间件 + 用户注入
        routes.py            # 登录/注册接口
      workflow/              # LangGraph 工作流
        graph.py             # 工作流图定义（6节点+条件路由）
        state.py             # 工作流状态定义
        nodes/               # 6 个节点的子 Agent 逻辑
          node_01_order_input.py
          node_02_tech_review.py
          node_03_production_schedule.py
          node_04_production_exec.py
          node_05_quality_check.py
          node_06_final_payment.py
      orders/                # 订单管理
        models.py            # 订单 ORM 模型
        routes.py            # 订单 CRUD + 审批接口
        service.py           # 业务逻辑
      notifications/         # 企微个人通知
        wecom.py             # 企微自建应用消息发送
        timeout.py           # 超时调度（Redis 回调）
        templates.py         # 消息模板
      dashboard/             # 数据看板
        routes.py
        queries.py           # 统计 SQL
      db/                    # 数据库
        session.py           # SQLAlchemy session
        migrations/          # Alembic 迁移脚本
    tests/
    requirements.txt
    alembic.ini
  config/
    wecom.yaml               # 企微自建应用配置
  archive/
    exports/                 # 定期归档输出目录
  docker-compose.yml
```

---

## 12. 开发阶段规划（后端）

### 阶段一: 骨架搭建 (1-2 周)
- [ ] FastAPI 项目初始化 + MySQL + Redis 环境
- [ ] 用户认证（JWT + 中间件）
- [ ] 数据库表创建（Migrations）

### 阶段二: 核心流程 (2-3 周)
- [ ] LangGraph 工作流图定义（6 节点状态机 + 条件路由）
- [ ] 订单 CRUD + 审批接口
- [ ] 用户隔离逻辑（中间件 + SQL 过滤）

### 阶段三: 企业微信集成 (1 周)
- [ ] 企微自建应用消息推送（通知模板 + 限流 + 个人推送）
- [ ] Redis 超时调度器
- [ ] 超时提醒 + 升级通知

### 阶段四: 数据全览与归档 (1 周)
- [ ] Dashboard 统计接口
- [ ] 数据导出（Parquet/CSV）+ 归档脚本

### 阶段五: 测试与部署 (1 周)
- [ ] 集成测试 + 端到端测试
- [ ] Docker Compose 一键部署
- [ ] 局域网部署文档

---

## 13. 风险与注意事项（后端）

| 风险 | 应对 |
|---|---|
| 企微消息投递可靠性 | Outbox 模式: DB 事务保证消息不丢 + Worker 自动重试（指数退避，最多 5 次）+ 最终失败通知 admin |
| 断电/进程崩溃导致数据丢失 | Redis AOF 持久化 + MySQL crash-safe + LangGraph 状态 MySQL 化 + 每日自动备份 |
| Redis 内存/磁盘无限膨胀 | 三层清理——审批即时清 outbox+TTL、订单完结清空、定时兜底扫漏 |
| 局域网内 DNS/网络不稳定 | FastAPI 加 health check + 重试 |
| LangGraph 学习曲线 | 先用最简单的 StateGraph 搭建骨架，agent 逻辑逐步填充 |
| 审批并发冲突 | 数据库乐观锁（version 字段），后来的请求返回"已被处理" |
| 数据安全（局域网内密码明文） | JWT + bcrypt 密码哈希，HTTPS 非必须但建议 nginx 自签证书 |
