# 本项目编码规范（自动加载）

# 工业流程多Agent系统 —— 后端编码规范

> 版本: v1.1 | 适用范围: `damo/backend/` 全部 Python 代码

---

## 1. 文件基础

### 1.1 编码与格式

- **文件编码**：UTF-8 无 BOM
- **缩进**：4 空格，禁止 Tab
- **行宽**：不超过 100 字符；函数签名过长时每个参数单独一行
- **文件末尾**：一个空行

### 1.2 模块文档字符串

每个 `.py` 文件以一段简洁的 `"""..."""` 开头，描述该模块的职责：

```python
"""Async SQLAlchemy engine, session factory, and Base model class."""
```

仅描述模块职责，不写作者、日期、版本号（由 git 管理）。

---

## 2. Import 规范

### 2.1 分组与顺序

分三组，组间空一行，组内按字母排序：

```
1. 标准库
2. 第三方库
3. 项目内部模块 (app.*)
```

```python
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.db.session import get_db
```

### 2.2 导入风格

- 优先 `import module` 或 `from module import Class`
- 避免 `from module import *`
- 给带有歧义的导入加别名：`from app.auth.routes import router as auth_router`

---

## 3. 命名约定

| 类型 | 风格 | 示例 |
|---|---|---|
| 文件 | snake_case | `order_service.py` |
| 类 | PascalCase | `Settings`, `OrderHistory` |
| 函数 / 方法 | snake_case | `get_current_user()`, `verify_password()` |
| 变量 | snake_case | `current_user`, `order_id` |
| 常量 | UPPER_SNAKE | `JWT_ALGORITHM`（仅 pydantic Settings 中可小写） |
| 数据库表名 | snake_case 复数 | `users`, `node_transitions` |
| 路由前缀 | `/api/` + snake_case | `/api/auth`, `/api/orders` |

---

## 4. 代码注释

### 4.1 原则

- 注释说明**为什么**，而非**做了什么**（代码本身说明做了什么）
- 有歧义或业务背景复杂的逻辑必须加注释
- 注释使用中文，保持与错误消息语言一致

### 4.2 函数文档字符串

**每个公开函数必须写文档字符串**。只描述对外行为，不描述内部实现。

单行函数（行为一目了然）：

```python
async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """仅 admin 角色可通过。"""
```

逻辑稍复杂的函数：

```python
def verify_password(plain: str, hashed: str) -> bool:
    """校验明文密码与 bcrypt 哈希是否匹配。

    捕获 bcrypt 库可能抛出的异常（哈希格式错误、编码问题），
    任何异常均视为校验失败，返回 False。
    """
```

### 4.3 模型字段注释

SQLAlchemy 模型中，**枚举类字段的合法值必须用行内注释标注**：

```python
role = Column(String(20), default="viewer")       # admin / approver / viewer
wecom_status = Column(Integer, default=1)           # 1=启用 0=已离职（企微同步）
status = Column(String(20), default="pending")      # pending / approved / rejected / completed
version = Column(Integer, default=1)                 # 乐观锁
touser = Column(String(256), nullable=False)          # 企微 UserID，多人用 | 分隔
```

如果某种值有特殊业务含义，注释说明含义，例如 `# 乐观锁`、`# 本地冻结开关`。

### 4.4 区块分隔注释

在较长的模块（如 `main.py`、迁移文件）中，用块注释划分逻辑段落：

```python
# CORS — 局域网开发环境允许全部来源
app.add_middleware(...)

# Routers
app.include_router(auth_router)
```

迁移文件中用醒目分隔符：

```python
def upgrade() -> None:
    # --- users ---
    op.create_table("users", ...)

    # --- orders ---
    op.create_table("orders", ...)

    # --- seed default admin user ---
    op.execute(...)
```

### 4.5 不需要注释的情况

以下情况**不要**写注释：

- 代码本身已经自解释：`token = jwt.encode(payload, secret, algorithm="HS256")`
- 描述显而易见的操作：`# 从数据库查询用户`（对着 `select(User).where(...)` 重复一遍）
- 注释掉的旧代码——直接删除，git 历史可追溯

### 4.6 待实现模块

尚未实现的路由或服务，用单行文档字符串占位：

```python
"""Order API routes (to be implemented in Phase 2)."""
```

---

## 5. 项目结构

```
backend/
  app/
    main.py               # FastAPI 入口
    config.py              # pydantic-settings 全局配置
    auth/                  # 认证模块
      models.py            # SQLAlchemy 模型定义
      middleware.py         # Depends 依赖（JWT 校验、角色守卫）
      routes.py            # APIRouter 路由端点
    orders/                # 订单模块
      models.py
      routes.py
      service.py           # 纯业务逻辑（不含 HTTP 依赖）
    workflow/              # LangGraph 工作流
      graph.py
      state.py
      nodes/
    notifications/         # 企微通知
    dashboard/             # 数据看板
    db/
      session.py           # engine、async_session、Base
      migrations/          # Alembic
  tests/
  requirements.txt
  alembic.ini
```

**原则：**
- 每个业务模块包含 `models.py` + `routes.py`，复杂模块增加 `service.py`
- 与 HTTP 无关的业务逻辑放在 `service.py`，路由层只做参数校验和响应组装
- `__init__.py` 保持空文件（不写导入副作用）

---

## 6. 配置管理

使用 `pydantic-settings` 加载 `.env`，通过 `@lru_cache` 提供单例：

```python
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    # Database
    database_url: str = "mysql+aiomysql://damo:damo123@localhost:3306/damo"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # JWT
    jwt_secret: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480  # 8 小时

    # App
    app_name: str = "工业流程多Agent系统"
    debug: bool = True

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

@lru_cache()
def get_settings() -> Settings:
    return Settings()
```

**规则：**
- 配置字段用块注释分组（`# Database`、`# Redis`）
- 含单位的数值字段补充行内注释（`# 8 小时`）
- 所有配置项在 `Settings` 类中定义类型注解和默认值
- 敏感信息默认值使用占位字符串，真实值通过 `.env` 注入
- `get_settings()` 在模块级调用一次，存入局部变量复用

---

## 7. 数据库

### 7.1 Session 管理

```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

engine = create_async_engine(settings.database_url, echo=settings.debug)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
```

**FastAPI 依赖注入：**

```python
async def get_db():
    """FastAPI 依赖：注入异步 DB 会话，请求成功自动 commit，异常自动 rollback。"""
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

- 请求成功自动 commit，异常自动 rollback
- 路由中通过 `Depends(get_db)` 注入

### 7.2 模型定义

```python
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.db.session import Base

class SomeModel(Base):
    __tablename__ = "table_name"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False, index=True)
    status = Column(String(20), default="active")      # active / inactive / deleted
    created_at = Column(DateTime, server_default=func.now())
```

**规则：**
- 所有模型继承 `app.db.session.Base`
- `id` 用 `Integer` + `autoincrement=True`（MySQL 兼容）
- 枚举类字段的合法值用行内注释标注（见 4.3）
- 时间戳字段用 `server_default=func.now()` 让数据库生成
- 外键用字符串引用：`ForeignKey("users.id")`
- 唯一约束在 Column 上用 `unique=True, index=True`

### 7.3 查询

```python
# 使用 select() + execute() 风格
result = await db.execute(select(User).where(User.id == user_id))
user = result.scalar_one_or_none()
```

- 禁止使用 `session.query()`（旧风格，SQLAlchemy 2.0+ 已废弃）
- 单行用 `scalar_one_or_none()`，多行用 `scalars().all()`

---

## 8. API 设计

### 8.1 路由结构

```python
from fastapi import APIRouter

router = APIRouter(prefix="/api/auth", tags=["认证"])

@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    ...
```

**规则：**
- 路由前缀统一 `/api/<module>`
- `tags` 使用中文描述
- 端点函数全部 `async`
- 响应类型通过 `response_model` 声明

### 8.2 请求/响应模型

按用途分为三类，写在对应路由文件中：

```python
class LoginRequest(BaseModel):      # 请求体
class LoginResponse(BaseModel):     # 响应体
class UserInfo(BaseModel):          # 嵌套复用模型
```

### 8.3 错误处理

```python
raise HTTPException(status_code=401, detail="用户不存在")
raise HTTPException(status_code=403, detail="企业微信账号已被禁用，请联系管理员")
```

- 全部使用 `HTTPException`，不自己构造 Response
- 错误消息用中文，面向最终用户可读
- 状态码：401 认证问题，403 权限问题，409 并发冲突，400 参数问题

---

## 9. 认证与权限

### 9.1 JWT 中间件

```python
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """解码 JWT 并查询数据库，返回当前登录 User 对象。失败抛出 401/403。"""
```

### 9.2 角色守卫

```python
async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """仅 admin 角色可通过。"""

async def require_approver(current_user: User = Depends(get_current_user)) -> User:
    """仅 approver 或 admin 角色可通过。"""
```

- 所有守卫函数返回 `User` 对象，可被下游路由继续使用
- 路由中链式组合：`Depends(require_admin)`

---

## 10. 密码处理

使用 `bcrypt` 直接调用（不用 `passlib`）：

```python
import bcrypt

def hash_password(plain: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()

def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except (ValueError, TypeError, AttributeError):
        return False
```

---

## 11. 日志（待实现）

```python
# 暂未引入 logging 模块，下一阶段统一添加
# 预期方案：使用 Python logging，通过 app.config 控制级别
```

---

## 12. 数据库迁移

- 使用 Alembic + async 引擎
- 迁移文件位于 `app/db/migrations/versions/`
- 迁移命名：`NNN_descriptive_name.py`
- 建表语句按依赖顺序排列，用 `# --- table_name ---` 分隔
- Seed 数据写在建表之后，注明 `# --- seed ... ---`
- `downgrade()` 按依赖逆序 drop 表

---

## 13. 待补充规范

以下项目在后续阶段细化：

- [ ] 单元测试规范（pytest + pytest-asyncio）
- [ ] Celery 任务编写规范
- [ ] LangGraph 工作流节点开发规范
- [ ] 企微 API 调用封装规范
---

## 14. Git 提交规范

### 14.1 提交时机

- 每完成一个独立可运行的功能增量，立即提交
- 提交前确保代码能正常运行（至少通过已有验证）
- 不积攒多个不相关改动在一个提交中

### 14.2 提交信息格式

```
<类型>: <简述>
```

**类型（type）关键字：**

| 类型 | 说明 | 示例 |
|---|---|---|
| `feat` | 新功能 | `feat: 新增订单审批接口` |
| `fix` | 修复 bug | `fix: 修复 JWT 过期后未正确跳转登录页` |
| `refactor` | 重构（不改变外部行为） | `refactor: 将密码哈希从 passlib 迁移到 bcrypt` |
| `docs` | 文档变更 | `docs: 新增后端编码规范` |
| `chore` | 构建/依赖/配置变更 | `chore: 添加 .gitignore` |
| `init` | 项目初始化 | `init: 搭建 FastAPI 项目骨架` |

**简述（description）：**

- 中文，10-30 字
- 描述"做了什么"，不加句号
- 谓语开头：`新增`、`修复`、`重构`、`添加`、`删除`、`更新`

### 14.3 示例

```bash
git commit -m "init: 搭建 FastAPI 项目骨架与阶段一代码"
git commit -m "feat: 新增用户登录接口与 JWT 认证中间件"
git commit -m "docs: 新增后端编码规范"
git commit -m "fix: 修复取消认证后未清理 token 的问题"
git commit -m "refactor: 将密码哈希从 passlib 迁移到 bcrypt"
git commit -m "chore: 更新 requirements.txt 依赖版本"
```

### 14.4 不得提交的内容

- 敏感信息（密码、密钥、token）—— 使用 `.env` 管理且加入 `.gitignore`
- 编译产物（`__pycache__/`、`*.pyc`、`node_modules/`）
- 临时测试文件（`test_verify.db`、`debug_*.py`）
- IDE 配置文件（`.vscode/`、`.idea/`）

### 14.5 .gitignore

项目根目录必须包含 `.gitignore`，至少涵盖：

```
# Python
__pycache__/
*.py[cod]
*.egg-info/
dist/
build/

# Virtual environment
venv/
.venv/

# Environment
.env

# IDE
.vscode/
.idea/

# Database (local test files)
*.db
*.sqlite3

# Docker volumes
mysqldata/
redisdata/

# Archive
archive/exports/
archive/backups/
```


---

> 本文档基于当前代码实际风格提炼。后续代码变更如涉及新模式的引入，需同步更新本文档。