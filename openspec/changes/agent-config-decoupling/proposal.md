# Agent Configuration Decoupling

## Problem

当前 Agent 配置存在以下问题：

1. **硬编码耦合**：Agent 定义（tools、description、model、prompt）直接写死在 `backend/agent/research_agent.py` 的 `_create_agent_definitions()` 方法中
2. **无法动态配置**：添加/修改 Agent 需要修改 Python 代码并重启服务
3. **前端无配置能力**：用户无法通过 UI 管理 Agent 配置
4. **无持久化**：配置仅存在于内存中，无法保存自定义配置

## Solution

### 架构变更

```
[Frontend Config UI]
        ↓ REST API
[Backend API Layer]
        ↓ CRUD
[SQLite Database] ← AgentConfig, PromptTemplate tables
        ↓ Load
[AgentManager] → Dynamic AgentDefinition creation
```

### 核心组件

1. **Database Layer** (SQLite + SQLAlchemy async)
   - `AgentConfig` 表：存储 Agent 定义
   - `PromptTemplate` 表：存储 Prompt 模板
   - Alembic 迁移支持

2. **Configuration API**
   - CRUD endpoints for Agent configs
   - Prompt template management
   - 配置验证

3. **Dynamic AgentManager**
   - 从数据库加载配置
   - 支持运行时刷新
   - 保留默认配置作为 fallback

4. **Frontend Config Panel**
   - Agent 列表管理
   - Prompt 编辑器
   - Tool 选择器

## Affected Domains

- [x] backend (database, API, AgentManager)
- [x] frontend (config UI components)

## Constraints

- SQLite WAL 模式用于并发读写
- 开发阶段使用 SQLite，生产可切换 PostgreSQL
- 配置变更需要显式刷新生效
- 保留硬编码默认配置作为初始数据
