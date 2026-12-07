# 贡献指南

[English](CONTRIBUTING.md)

欢迎贡献！

## 本地开发

```bash
git clone https://github.com/iflytek/redash-mcp-pilot.git
cd redash-mcp-pilot
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # 填入你的 Redash 地址和 API Key
```

本地启动：

```bash
REDASH_URL=http://your-redash-host:8080 REDASH_API_KEY=xxx python -m redash_mcp_pilot
```

或使用 Docker Compose（从源码构建，只读挂载代码）：

```bash
docker compose --profile dev up -d redash-mcp-pilot-dev
```

## 测试

```bash
# 单元测试（无需 Redash 后端）
python -m unittest discover tests -v

# 可选：对真实 Redash 跑端到端冒烟
REDASH_API_KEY=xxx python tests/smoke_e2e.py http://localhost:8000/mcp
```

## 约定

- 保持轻依赖（标准库 + MCP SDK + ASGI 全家桶）。
- 新增工具必须同步四处：工具实现、`tools/help.py` 的 `redash_help`、`server/app.py` 的 instructions、`docs/api-reference.md`。
- 写入类工具返回值必须带 `hint` 字段（如"用 execute_query 重跑验证"）。
- 严禁提交真实内网地址、密钥、内部主机名。
- 用户可见的变更请更新 `CHANGELOG.md`。

## Pull Request

1. Fork 并新建特性分支。
2. 为变更补充/调整测试。
3. 确保单测通过、Docker 镜像可构建。
4. PR 中写清变更内容与验证方式。
