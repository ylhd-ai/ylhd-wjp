# 本项目编码规范（自动加载）

## 文件基础
- UTF-8 无 BOM，4 空格缩进，行宽 ≤100
- 每个 `.py` 模块首行 `"""模块职责。"""`
- 不写作者日期版本号

## Import 顺序
分三组，组间空行：标准库 → 第三方 → `app.*`
```python
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from app.auth.models import User
```
禁止 `from module import *`

## 命名
| 类型 | 风格 | 示例 |
|---|---|---|
| 文件 | snake_case | `order_service.py` |
| 类 | PascalCase | `OrderHistory` |
| 函数/变量 | snake_case | `get_current_user` |
| DB 表 | snake_case 复数 | `node_transitions` |
| 路由 | `/api/` + snake_case | `/api/orders` |

## 注释
- 注释说**为什么**，不说做了什么；用中文
- 每个公开函数写 docstring；单行函数 `"""仅 admin 角色可通过。"""`
- 模型枚举字段行内标注：`status = Column(String(20), default="pending")  # pending/approved/rejected`
- 长文件用块注释分隔 `# --- section ---`
- 占位模块：`"""Order API routes (to be implemented in Phase 2)."""`
- **不要**：重复代码的注释、注释掉的旧代码

## 项目结构
```
backend/app/
  main.py / config.py
  auth/       models.py middleware.py routes.py
  orders/     models.py routes.py service.py
  workflow/   graph.py state.py nodes/
  db/         session.py migrations/
```
`__init__.py` 全部空文件；业务逻辑放 `service.py`，路由只做参数校验和响应组装

## 配置
`pydantic-settings` + `@lru_cache()` 单例，字段用 `# Database` 分组注释，敏感信息默认占位通过 `.env` 注入

## 数据库
```python
async def get_db():
    """请求成功 commit，异常 rollback。"""
    async with async_session() as session:
        try: yield session; await session.commit()
        except Exception: await session.rollback(); raise
```
- 模型继承 `Base`，id 用 `Integer + autoincrement`
- 时间戳：`server_default=func.now()`，外键：`ForeignKey("users.id")`
- 查询用 `select().where()` + `scalar_one_or_none()`，禁止 `session.query()`

## API 设计
```python
router = APIRouter(prefix="/api/auth", tags=["认证"])
@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
```
- 全部 async，`response_model` 声明返回类型
- 错误统一 `HTTPException(status_code=N, detail="中文消息")`
- 401=认证 403=权限 409=冲突 400=参数

## 认证
```python
async def get_current_user(...) -> User:     # JWT 解码 + DB 查询
async def require_admin(...) -> User:        # 仅 admin
async def require_approver(...) -> User:     # approver 或 admin
```
守卫返回 User 可链式组合：`Depends(require_admin)`

## 密码
```python
import bcrypt
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()
def verify_password(plain: str, hashed: str) -> bool:
    try: return bcrypt.checkpw(plain.encode(), hashed.encode())
    except: return False
```

## 数据库迁移
Alembic async 引擎，迁移文件 `NNN_descriptive.py`；建表按依赖排序用 `# --- name ---` 分隔；seed 数据写在建表之后；downgrade 逆序 drop

## 单元测试
- 框架：pytest + pytest-asyncio + SQLite `:memory:`
- 文件：`tests/test_<模块>/test_<文件>.py`，共享 fixture 在 `conftest.py`
- 命名：`test_<函数>_<场景>_<期望>`
- 覆盖：路由（正常+401+参数）、service（正常+边界+异常）、中间件（通过+拒绝）
- 每个公开函数至少 1 条，数据独立不依赖副作用

## 开发工作流
```
修改代码 → 编写/更新测试 → pytest 全部通过 → git add -A && git commit
```
提交前检查：无遗留 print/注释代码；纯文档/配置改动可跳过测试

## Git 提交
格式：`<type>: <简述>`，中文谓语开头
| type | 用途 |
|---|---|
| feat | 新功能 |
| fix | 修复 bug |
| refactor | 重构 |
| docs | 文档 |
| chore | 构建/配置/依赖 |
| init | 项目初始化 |

禁止提交：敏感信息、`__pycache__/`、`*.db`、IDE 配置