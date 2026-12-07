# redash-mcp-pilot

[English](README.md) | **简体中文**

生产可用的 [Redash](https://redash.io/) MCP Server。

redash-mcp-pilot 暴露 **40 个工具**，覆盖查询、ad-hoc SQL 执行、可视化、看板、Widget 与参数管理 —— 为需要真正"运维"Redash 的 AI Agent 设计，而不只是只读查询。

## 🎯 为什么做这个项目？

大多数开源 Redash MCP 只覆盖"列查询 / 跑查询"。本项目面向真实 BI 运维场景：

- ✅ 查询全生命周期：搜索 / 创建 / 更新 / 复制 / 归档 / 标签
- ✅ Ad-hoc SQL 直跑，带**安全护栏**（DROP/TRUNCATE/ALTER 检测，`strict` / `warn` / `off`）
- ✅ 完整参数定义读写（含 `enumOptions` / `queryId`），写入时校验
- ✅ 安全参数合并更新（默认 `merge=True`）—— 只改一个参数，不误删其他；整体替换必须先确认 `would_remove` 再传 `confirm_replace=True`
- ✅ **Widget 原地编辑**：位置 / 尺寸 / 看板级参数映射，widget ID 不变，不用删了重建
- ✅ 结果集分页拉取（`get_query_result`）—— 不再只有 5 行预览
- ✅ Redash 错误详情透传 —— 不再只有干巴巴的 `HTTP 400 BAD REQUEST`
- ✅ 多租户按请求认证：API Key 或邮箱密码请求头
- ✅ **个人工作区**：我创建的查询/看板、我的收藏、回收站，误删可用 `restore_query` / `restore_dashboard` 恢复
- ✅ 可选 Playwright 截图（带明确的启用指引）

## 🚀 核心特性

- 40 个工具，8 大分类：datasource / query / execution / visualization / dashboard / workspace / screenshot / help
- 两种认证方式：`X-Redash-Api-Key`，或 `X-Redash-Email` + `X-Redash-Password`
- 多租户 HTTP 模式：每个调用方可使用自己的 Redash 凭据
- Streamable HTTP MCP 端点（`/mcp`）
- 内置 `redash_help` 工具，提供分类导航与快速上手指引
- 写入类工具返回 `hint` 字段 —— 内置"改完必验证"提醒

## 🚀 快速开始

### 前置条件

- 一个运行中的 Redash，其 API 可从本服务访问
- Docker + Compose v2（或 Python 3.10+ 源码运行）
- Redash 用户 API Key（个人资料 → API Key）

```bash
# 1. 克隆仓库
git clone https://github.com/iflytek/redash-mcp-pilot.git
cd redash-mcp-pilot

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env —— 设置 REDASH_URL 和 REDASH_API_KEY

# 3. 从源码构建并启动
docker compose --profile dev up -d redash-mcp-pilot-dev

# 4. 确认容器健康
docker compose --profile dev ps
```

MCP 端点现在是 `http://localhost:8000/mcp`。配置到支持 HTTP 的 MCP 客户端：

```json
{
  "mcpServers": {
    "redash": {
      "type": "streamable-http",
      "url": "http://localhost:8000/mcp",
      "headers": { "X-Redash-Api-Key": "your_api_key" }
    }
  }
}
```

安全的第一次检查：让你的 Agent "列出我的 Redash 数据源和看板，不要做任何修改"。

## 💡 常见场景

| 场景 | 示例指令 | 主要工具 |
|------|----------|----------|
| 不建查询直接探数 | "在数据源 1 上跑 `SELECT ... LIMIT 10`，给我看看列。" | `execute_sql` |
| 从 SQL 到看板 | "建查询、验证能跑通、加折线图、放到新看板上。" | `create_query`、`execute_query`、`create_visualization`、`create_dashboard`、`add_widget` |
| 加全局日期筛选 | "给这些 widget 加看板级开始/结束日期参数。" | `set_query_parameters`、`set_widget_parameters` |
| 调整布局 | "把这个 widget 挪到第 2 行、全宽 —— 不要删了重建。" | `update_widget` |
| 只改一个参数 | "加一个平台枚举参数，保留已有日期参数。" | `set_query_parameters(merge=True)` |
| 排查查询失败 | "这个查询为什么失败？给我 Redash 的真实报错。" | `execute_query` / `execute_sql` |
| 取全量结果 | "把上次结果全拉下来，每次 100 行。" | `get_query_result` |

在 MCP 客户端里调用 `redash_help(category="quickstart")` 可查看各场景推荐流程。

## 📚 文档

| 文档 | 说明 |
|------|------|
| 📦 [安装](docs/installation.md) | Docker Compose（dev/prod）、源码安装、运行模式 |
| ⚙️ [配置](docs/configuration.md) | 环境变量、认证方式、Compose 可调项 |
| 🚀 [部署](docs/deployment.md) | 生产部署、验证、排障 |
| 🔐 [客户端配置](docs/client-config.md) | MCP 客户端接入（Claude Desktop、CodeBuddy 等）、多租户认证 |
| 📖 [API 参考](docs/api-reference.md) | 全部 40 个工具、参数约定、错误处理 |
| ❓ [FAQ](docs/faq.md) | 常见问题与解决方案 |

## ⚠️ 改完必验证

保存成功 ≠ 能跑通。很多 Redash 错误只在执行/渲染时才暴露：

- 改 SQL 或参数后 → 必须 `execute_query` 重跑
- 枚举/query 参数：`enumOptions` 格式错、`queryId` 无效，保存时通过、执行才报错（本服务已尽可能提前校验）
- 改 widget 后 → `get_dashboard(compact=True)` 确认布局与映射
- 改图表配置后 → `get_visualization` 确认合并结果

所有写入工具都会返回带推荐验证步骤的 `hint` 字段。

## 🤝 贡献

欢迎贡献，见 [CONTRIBUTING.md](CONTRIBUTING.md)（[中文](CONTRIBUTING.zh-CN.md)）。

## 📄 许可证

[Apache-2.0](LICENSE)

## 🙏 致谢

基于官方 [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) 构建，感谢 Redash 社区及开源 Redash MCP 项目（ad-hoc SQL 执行与 SQL 安全护栏思路来源）。
