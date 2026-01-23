# Tasks

## Phase 1: Database Layer

- [ ] 1.1 添加数据库依赖 (sqlalchemy[asyncio], aiosqlite, alembic)
- [ ] 1.2 创建数据库配置模块 `backend/db/config.py`
- [ ] 1.3 定义 ORM 模型 `backend/db/models.py` (AgentConfig, PromptTemplate)
- [ ] 1.4 创建数据库初始化逻辑 `backend/db/init.py`
- [ ] 1.5 配置 Alembic 迁移 (batch mode for SQLite)
- [ ] 1.6 创建初始迁移脚本 (seed default agents)

## Phase 2: Configuration Repository

- [ ] 2.1 创建配置仓库 `backend/db/repository.py` (CRUD operations)
- [ ] 2.2 实现 AgentConfigRepository (get_all, get_by_name, create, update, delete)
- [ ] 2.3 实现 PromptTemplateRepository
- [ ] 2.4 添加配置缓存层 (避免频繁 DB 查询)

## Phase 3: AgentManager 重构

- [ ] 3.1 修改 AgentManager 从数据库加载配置
- [ ] 3.2 实现配置刷新机制 (reload_configs)
- [ ] 3.3 保留默认配置作为 fallback
- [ ] 3.4 添加配置验证逻辑

## Phase 4: Backend API

- [ ] 4.1 创建配置路由 `backend/api/routes/config.py`
- [ ] 4.2 实现 Agent 配置 CRUD endpoints
- [ ] 4.3 实现 Prompt 模板 CRUD endpoints
- [ ] 4.4 添加配置刷新 endpoint
- [ ] 4.5 添加 Pydantic schemas for config API

## Phase 5: Frontend Configuration UI

- [ ] 5.1 创建配置 store `frontend/src/stores/configStore.ts`
- [ ] 5.2 创建 Agent 配置 API hooks `frontend/src/hooks/useConfig.ts`
- [ ] 5.3 创建 Agent 列表组件 `frontend/src/components/Config/AgentList.tsx`
- [ ] 5.4 创建 Agent 编辑表单 `frontend/src/components/Config/AgentForm.tsx`
- [ ] 5.5 创建 Prompt 编辑器组件 `frontend/src/components/Config/PromptEditor.tsx`
- [ ] 5.6 创建配置页面路由

## Phase 6: Integration & Testing

- [ ] 6.1 集成数据库到 FastAPI lifespan
- [ ] 6.2 添加配置 API 测试
- [ ] 6.3 验证 Agent 动态加载
- [ ] 6.4 端到端测试
