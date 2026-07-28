# Bandao Personal Agent

半岛的个人 Agent。当前只处理两类请求：

- 根据批准公开的个人资料回答问题，并返回实际使用的资料来源。
- 日常闲聊，不补写知识库中没有的个人事实。

`gpt-5.6-sol` 是唯一的主 Agent 模型。它同时理解对话、决定是否使用工具、读取工具结果并组织最终回答。生产链路没有必经的意图分类器、固定 `chat/knowledge` 分支、预先召回或单独的回答模型，也不使用问候语、年龄等固定关键词判断。

当前本地运行链路已经切换为“统一 Agent + 原生工具调用 + 渐进披露”。详细契约记录在 `openspec/changes/unified-tool-using-agent-loop/`。最终 claim/citation 校验、向量检索和外部知识源同步仍属于后续阶段。

## 请求链路

```text
Web / API / CLI
  -> app                HTTP 契约、限流、依赖装配
  -> AgentRuntime       会话上下文和一次 turn
  -> ToolUsingAgentGraph
       -> gpt-5.6-sol    接收 persona、对话、知识目录和全部允许的工具 schema
            -> 直接回答  问候、能力说明、闲聊或无需外部资料的问题
            -> 调用工具  搜索 / 查看目录 / 打开公开章节
                 -> observation  结果带原 call_id 返回同一条对话
                 -> gpt-5.6-sol  继续查、改用其他工具或最终回答
  -> Answer             统一结果、来源和 trace
```

模型每轮都能看到当前请求允许的完整工具清单，但不要求必须调用。普通闲聊可以零工具直接回答；个人问题可以搜索短片段、按需打开章节，也可以在预算内换一个查询再次搜索。空召回会作为普通观察结果交还模型，不再触发固定拒答文案。

模型只能使用显式注册并对当前请求开放的只读工具：`list_knowledge_topics`、`search_public_knowledge`、`get_document_outline` 和 `open_public_knowledge`。工具调用必须经过名称白名单、参数 schema、超时、去重、调用次数、模型轮次和正文字符预算；`open` 只能使用本回合已披露的 ID。未来写工具和外部执行工具必须先增加服务端确认协议，不能因为注册就自动开放。

`PERSONAL_AGENT_KNOWLEDGE_MAX_CHARS` 限制的是本轮送入回答模型的证据正文，不包含目录、来源元数据和提示词包装。

### 当前校验边界

为了先跑通知识问答能力，本阶段暂缓最终 claim/citation 校验。知识回答仍然只能读取 public manifest 内的 Markdown，并返回参与回答合成的 `sources`；但暂时不会逐条验证回答中的每个事实、引文和时间线覆盖。

因此，当前阶段知识回答会保留 `sources`，但返回 `grounded: false`，避免把“模型拿到了公开资料”误报成“每个陈述都已经验证”。严格引用、事实蕴含和完整性校验属于后续 hardening 阶段。

## 工程结构

```text
bandao-personal-agent/
├── knowledge/                    # 当前公开 Markdown 与 manifest
├── agent.json                    # 当前实例的展示名、真名与别名
├── src/personal_agent/
│   ├── app/                      # API、CLI、诊断和 composition root
│   ├── agent/                    # Runtime、统一工具 Graph、会话和提示词
│   ├── domain/                   # Question、Answer、Citation、Tool、Trace
│   ├── knowledge/                # Source、清洗、切块、索引、检索、证据
│   ├── tools/                    # LangChain BaseTool、授权策略与公开知识工具
│   ├── extensions/               # 第三方工具插件发现与启用边界
│   ├── integrations/             # 外部知识源 connector 边界
│   ├── infrastructure/           # LLM、持久化、限流和可替换适配器
│   └── evaluation/               # 固定 case、指标、runner 和报告
├── scripts/                      # 入库、校验、检索探针、工具契约
├── tests/{unit,integration,contract,e2e}/
├── docs/{architecture,knowledge-sources,operations}/
├── deploy/                       # 不直接修改服务器的部署样例
└── openspec/                     # 本次架构变更记录
```

## 本地启动

需要 Python 3.11 或更高版本。

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
cp .env.example .env
```

`.env` 中只保存服务端配置：

```dotenv
PERSONAL_AGENT_API_KEY=你的 Bandao AI Key
PERSONAL_AGENT_BASE_URL=https://www.bandao-ai.com/v1
PERSONAL_AGENT_MODEL=gpt-5.6-sol
PERSONAL_AGENT_AGENT_MAX_ROUNDS=3
PERSONAL_AGENT_AGENT_MAX_TOOL_CALLS=4
```

启动：

```bash
.venv/bin/personal-agent-api --host 127.0.0.1 --port 8000
```

打开 `http://127.0.0.1:8000/`。接口包括：

如果 8000 已被其他本地项目占用，换一个端口，例如 `--port 8011`。

- `POST /api/agent/chat`
- `POST /api/agent/chat/stream`，NDJSON 流式回答，事件类型为 `delta`、`done`、`error`
- `POST /api/v1/chat`，兼容别名
- `GET /api/agent/health`
- `GET /api/agent/live`

## 创建自己的 Agent

安装项目后，可以生成一个不会覆盖已有文件的新实例：

```bash
personal-agent-init ./my-agent --name 小明 --real-name 王明 --alias 明哥
```

命令会创建 `agent.json`、`knowledge/manifest.json` 和 `knowledge/profile.md`。启动时把路径交给环境变量：

```dotenv
PERSONAL_AGENT_IDENTITY_FILE=/path/to/my-agent/agent.json
PERSONAL_AGENT_KNOWLEDGE_DIR=/path/to/my-agent/knowledge
```

## 添加工具插件

第三方 Python 包通过标准 entry point 暴露 LangChain `BaseTool` 工厂，核心工程不导入插件源码。工具可以直接使用 LangChain `@tool`、`StructuredTool` 或 `BaseTool`：

```toml
[project.entry-points."personal_agent.tools"]
weather = "my_agent_tools:build_tools"
```

工厂接收 `ToolPluginContext`，返回一个工具或工具列表。安装插件包后显式启用：

```dotenv
PERSONAL_AGENT_TOOL_PLUGINS=weather
```

发现插件不等于授权插件。只有配置中点名的插件会加载；未声明策略的 LangChain 工具默认按 `read_only` 处理。重复工具名、未安装插件和显式声明为有副作用的插件工具都会让服务启动失败。有副作用的能力必须接入服务端确认协议后才能开放。

生产链路会把 `BaseTool` 直接交给 `ChatOpenAI.bind_tools`，并通过框架的 `ainvoke` 执行。项目不再维护平行的 `ToolSpec` schema；自定义层只负责工具白名单、执行模式、超时、调用预算、知识 ID 血缘和二次确认。

插件是本机管理员安装并信任的 Python 代码，不运行在沙箱中。工具超时限制的是 Agent 等待时间，无法强制终止已经进入同步线程的插件代码；网络插件应自行设置连接和读取超时。

## 知识维护

当前实现使用 `knowledge/manifest.json` 声明公开文件，并构建 BM25、字符 trigram 与标题/章节加权组合的本地混合词法索引。主 Agent 先看到目录，需要正文时再自主调用工具。每轮开始会检查 manifest 和公开 Markdown 是否变化，完整构建成功后才原子替换活动索引；坏 manifest 或不完整文件不会覆盖上一版。Markdown 标题形成章节和 outline；未进入 manifest 的草稿、软链接和知识目录外文件不会加载、搜索或打开。

会话、待确认动作和知识源版本存放在 `PERSONAL_AGENT_STATE_DB` 指向的 SQLite 数据库中。会话按条数和 TTL 清理，待确认动作可跨进程重启继续确认。Docker Compose 使用 `personal-agent-data` 命名卷挂载 `/app/data`，重新构建容器不会清空这些状态。

```bash
.venv/bin/python scripts/validate_knowledge.py
.venv/bin/python scripts/probe_retrieval.py '你最近在研究什么？'
.venv/bin/python scripts/ingest_knowledge.py
.venv/bin/python scripts/sync_bandao_public_knowledge.py
```

Bandao AI 平台资料由人工整理的源码白名单和两个固定公开接口组成。同步脚本只从 `/api/status` 与 `/api/pricing` 提取允许公开的字段并原子替换 `platform-live-catalog.md`；模型、分组和站点状态回答必须带上快照时间。源码目录、内部数据目录和通用 URL 抓取不会交给知识连接器。

Git、GitHub、飞书和工单还没有启用网络 connector；它们共享 `KnowledgeConnector -> MaterializedKnowledgeSource -> KnowledgeSyncService` 契约。定时任务和 webhook 都应调用同一个版本化同步入口。当前索引完全在本机内存中构建，原始 Markdown 和同步版本留在本地磁盘；PostgreSQL + pgvector 或 Qdrant 不在本阶段范围内。

## 测试

```bash
.venv/bin/pytest -q
.venv/bin/ruff check src tests
node --check web/app.js
.venv/bin/python -m compileall -q src
```

测试使用假模型，不消耗 Token。架构契约测试会阻止同名模块/包冲突、主链路重新依赖扁平服务文件，以及标准分层缺失。

## Docker

```bash
docker compose up -d --build
```

容器端口只映射到宿主机 `127.0.0.1:8010`。API Key 只能放在服务器 `.env` 中，不能写入网站 JavaScript、知识文档、镜像或 Nginx 配置。
