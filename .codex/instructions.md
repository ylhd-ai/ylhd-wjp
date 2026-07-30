# 本项目编码规范（自动加载）

所有代码都精简构建，不要冗余


# 后端规范

## 文件基础
- UTF-8 无 BOM，4 空格缩进，行宽 ≤100
- 每个 `.py` 模块首行 """模块职责。"""
- 不写作者日期版本号

## Import 顺序
分三组，组间空行：标准库 → 第三方 → `app.*`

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
- 每个公开函数写 docstring
- 模型枚举字段行内标注：`status = Column(String(20), default="pending")  # pending/approved/rejected`

## 项目结构
```
backend/app/
  main.py / config.py
  auth/       models.py middleware.py routes.py
  orders/     models.py routes.py service.py schemas.py
  workflow/   graph.py state.py nodes/
  notifications/ wecom.py templates.py outbox.py timeout.py processor.py
  dashboard/  routes.py queries.py schemas.py export.py
  db/         session.py migrations/
```
`__init__.py` 全部空文件；业务逻辑放 `service.py`

## 配置
`pydantic-settings` + `@lru_cache()` 单例，字段分组注释，敏感信息默认占位通过 `.env` 注入

## 数据库
- 模型继承 `Base`，id 用 `Integer + autoincrement`
- 时间戳：`server_default=func.now()`，外键：`ForeignKey("users.id")`
- 查询用 `select().where()` + `scalar_one_or_none()`，禁止 `session.query()`

## API 设计
- 路由前缀统一 `/api/<module>`，`tags` 用中文
- 全部 async，`response_model` 声明返回类型
- 错误统一 `HTTPException(status_code=N, detail="中文消息")`

## 认证
```python
async def get_current_user(...) -> User:     # JWT 解码 + DB 查询
async def require_admin(...) -> User:        # 仅 admin
async def require_approver(...) -> User:     # approver 或 admin
```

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
Alembic async 引擎，迁移文件 `NNN_descriptive.py`

## 单元测试
- 框架：pytest + pytest-asyncio + SQLite `:memory:`
- 命名：`test_<函数>_<场景>_<期望>`

## 开发工作流
```
修改代码 → 编写/更新测试 → pytest 全部通过 → git add -A && git commit
```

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

---

# 前端规范

## 文件基础
- Vue 3 SFC 用 `<script setup>` + Composition API
- 样式用 `<style scoped>`
- 缩进 2 空格

## Import 顺序
Vue 核心 → Naive UI → 第三方 → 项目内部
Naive UI 组件从 `naive-ui` 统一导入

## 命名
| 类型 | 风格 | 示例 |
|---|---|---|
| 组件文件 | PascalCase | `LoginPage.vue` |
| 组合式函数 | camelCase + use 前缀 | `useAuth()` |
| Store | camelCase + use 前缀 | `useUserStore` |
| API 函数 | camelCase 动词开头 | `login()`, `getMe()` |
| 路由路径 | kebab-case | `/approval-history` |

## 目录结构
```
src/
  pages/        页面级组件
  components/   可复用组件
  api/          Axios 实例 + API 函数
  stores/       Pinia store
  router/       Vue Router + 导航守卫
  hooks/        组合式函数
```

## API 层
- Axios 实例 baseURL `/api`，JWT 拦截器注入 token
- 401 自动跳转登录页
- 409 冲突提示"已被他人处理"

## Store (Pinia)
- setup 风格 defineStore
- 状态用 ref/reactive，派生用 computed

## 路由
- 页面组件懒加载
- 公开路由 `meta: { public: true }`
- 角色限制 `meta: { role: 'admin' }`

## Naive UI 使用
- 组件名 `n-` 前缀
- 消息提示用 `useMessage()`

## 错误消息
- 中文，用户可读
- 网络错误用 `e.response?.data?.detail || '操作失败'`
## 单元测试
- 框架：Vitest + @vue/test-utils + jsdom
- 文件：`src/__tests__/` 目录下，`ComponentName.spec.js`
- 命名：`describe('组件名', () => { it('场景 → 期望', () => {...}) })`
- 覆盖：页面组件（渲染 + 交互 + API mock）、Store（state + actions）、API 层（mock Axios）
- 每个页面至少覆盖：正常渲染 + 空数据状态 + API 错误处理

## 开发工作流
```
修改代码 → 编写/更新测试 → npm run test 通过 → npm run build 通过 → git commit
```
提交前检查：无遗留 console.log、无注释掉的旧代码、node_modules 已排除

## Git 提交
格式同后端：`<type>: <简述>`，中文谓语开头
| type | 用途 |
|---|---|
| feat | 新功能 |
| fix | 修复 bug |
| refactor | 重构 |
| docs | 文档 |
| chore | 构建/配置/依赖 |
| style | UI 样式调整 |

禁止提交：`node_modules/` `dist/` `.env`（含真实密钥的）