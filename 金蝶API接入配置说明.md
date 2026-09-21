# 金蝶 API 接入配置说明

## 1. 配置文件位置

配置模板：

```text
E:\PMC工作台\backend\.env.example
```

实际填写文件：

```text
E:\PMC工作台\backend\.env
```

请先复制模板：

```powershell
Copy-Item backend\.env.example backend\.env
```

`backend/.env` 已被 Git 忽略，不会提交到本地归档。不要把真实密码、Cookie 或令牌写入 `.env.example`、代码、测试数据或 Git 提交。

## 2. 需要填写的信息

| 配置项 | 是否填写 | 填写内容 |
|---|---|---|
| `PMC_MPS_SOURCE` | 生产固定为 `kingdee` | 真实运行使用金蝶；Mock仅用于自动化测试 |
| `KINGDEE_BASE_URL` | 已有默认值 | 金蝶服务地址，当前文档值为 `http://10.0.0.251:8080/k3cloud`；如果实际地址不同，以金蝶管理员提供的地址为准 |
| `KINGDEE_ACCT_ID` | 必填 | 金蝶账套 ID，不是应用名称，也不是第三方应用 ID |
| `KINGDEE_USERNAME` | 必填 | 用于 API 登录的金蝶账号 |
| `KINGDEE_PASSWORD` | 必填 | 上述金蝶账号密码 |
| `KINGDEE_LCID` | 通常不改 | 中文账套通常为 `2052`，以实际金蝶环境为准 |
| `KINGDEE_TIMEOUT_SECONDS` | 可选 | 单次请求超时时间，默认 `30` 秒 |
| `KINGDEE_PAGE_SIZE` | 可选 | 单次列表查询条数，默认 `100` |
| `KINGDEE_MAX_RETRIES` | 可选 | 网络失败时的最大重试次数，默认 `2` |
| `PMC_DATABASE_PATH` | 可选 | SQLite 文件路径；留空使用 `backend/data/pmc_workbench.db` |

示例（以下账号和密码仅为占位符，不是真实凭证）：

```dotenv
PMC_MPS_SOURCE=kingdee
KINGDEE_BASE_URL=http://10.0.0.251:8080/k3cloud
KINGDEE_ACCT_ID=请填写账套ID
KINGDEE_USERNAME=请填写API账号
KINGDEE_PASSWORD=请填写API密码
KINGDEE_LCID=2052
KINGDEE_TIMEOUT_SECONDS=30
KINGDEE_PAGE_SIZE=100
KINGDEE_MAX_RETRIES=2
```

## 3. 当前填写建议

现在填写以下三项并保持真实数据源：

```dotenv
KINGDEE_ACCT_ID=真实账套ID
KINGDEE_USERNAME=真实API账号
KINGDEE_PASSWORD=真实API密码
```

`PMC_MPS_SOURCE` 保持为 `kingdee`。如果金蝶配置不完整，系统会提示真实数据源不可用，不会自动回退到Mock。

## 4. 金蝶文档中已确定的接口

- 登录：`AuthService.ValidateUser.common.kdsvc`
- 列表查询：`DynamicFormService.ExecuteBillQuery.common.kdsvc`
- 请求方式：`POST` + `application/json`
- 登录成功后：保存 Cookie，并在后续请求中携带同一 Cookie
- 查询成功判断：同时检查 HTTP 状态、`ResponseStatus.IsSuccess` 和 `Errors`

销售订单查询使用 `SAL_SaleOrder` 的明细行字段；同步优先使用 `FID+FSaleOrderEntry_FEntryID` 作为唯一来源键，接口未返回分录号时才使用稳定指纹兜底，避免同一单据多行数据被错误合并。

## 5. 当前真实拉取范围

当前适配器拉取当年已审核销售订单一次，再在本地统一分类：

- `FormId=SAL_SaleOrder`
- 用户指定的 14 个 `FieldKeys`
- 产品分类、费用排除、关闭未完成排除均由同一套本地规则处理
- 产品名称包含 `TP` 的订单统一归入 MPS 主计划，包括“单TP+控制卡”等组合名称
- 已完成数大于等于订单数的主计划订单进入“已完成入库单”
- 拉取结果映射到 MPS 主表和单出配件表
- PC/MC 后续本地字段按来源键保留，不写回金蝶

BOM刷新时，毛需求量仍按 BOM 用量计算；有计划订单时读取 MRP 计划量，并按实际存在的采购申请、采购订单、生产订单或委外订单判断执行方式。采购申请的 `FReceiveQty` 是采购到货主口径，不再使用采购入库单进行数量合并。没有计划订单的 BOM 物料才查询原料仓即时库存，库存只供 MC 参考，不自动占用。若当前账套的计划订单不支持 `FQty` 字段，系统会自动降级为仅识别计划订单存在，BOM 仍可打开，MRP计划量留空等待字段核验。

如果当前账套的关闭状态编码与适配器规则不同，需要根据账套实际值调整本地关闭状态映射；不应再把关闭条件写入金蝶产品名称筛选字符串。生产订单和委外订单的字段名也需要用接口测试响应确认，当前未启用或字段不支持时会降级为采购申请/库存链路。

## 6. 启动前检查

在 `backend` 目录启动服务：

```powershell
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

真实接口测试时，服务启动会读取 `backend/.env`，但不会在启动阶段主动连接金蝶；点击现有 MPS 页面的“刷新数据”才会调用后端 `/api/v1/mps/sync`，由后端登录金蝶并拉取销售订单。当前适配器已支持：

1. 金蝶登录和 Cookie 会话客户端。
2. 销售订单分页拉取和标准字段转换。
3. 刷新时按来源键保留本地 PC/MC 人工字段。
4. 接口失败时保留 SQLite 最近一次成功快照。

销售订单、BOM、采购申请、采购订单、生产订单、委外订单和原料仓库存的查询链路已接入适配器；其中生产/委外单据的字段名需在目标账套完成一次接口响应核验后再作为正式生产口径。

开发者管理员仍只负责本系统自建用户管理；金蝶连接参数不放入用户管理页面，统一由部署环境的 `.env` 配置。
