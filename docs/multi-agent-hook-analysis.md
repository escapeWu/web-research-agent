# 多Agent系统与Hook机制分析

本文档分析项目中多agent系统及agent hook如何工作实现自动推送进度。

> **📊 可视化图表**: 详细的 Mermaid 时序图和流程图请参见 [multi-agent-flow-diagrams.md](./multi-agent-flow-diagrams.md)
>
> 图表目录：
> 1. **Sequence Diagram** - 完整研究流程时序图
> 2. **Flowchart - Hook Event Flow** - Hook 事件流程图
> 3. **Flowchart - Subagent Lifecycle** - 子代理生命周期
> 4. **State Diagram** - 会话状态机
> 5. **Flowchart - RealtimeHooks Internal Logic** - Hook 内部逻辑（去重、上下文管理）
> 6. **Sequence Diagram - Subagent Type Normalization** - 类型规范化流程
> 7. **Flowchart - Event Data Structure** - 前后端事件数据结构
> 8. **Flowchart - Complete Message Processing Pipeline** - 完整消息处理管道

## 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (React)                          │
│   useWebSocket.ts ◄──── WebSocket ────► agentStore.ts            │
└───────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    WebSocket Endpoint                            │
│                 websocket.py:98 (/api/ws/{session_id})           │
│                              │                                    │
│                    ConnectionManager                              │
│              (管理连接, 发送事件到前端)                            │
└───────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     AgentManager                                 │
│                 research_agent.py:34                             │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │  Lead Agent (主控) - 只有 Task 工具                       │   │
│   │         │                                                 │   │
│   │         ▼ spawns subagents                                │   │
│   │  ┌──────────────────────────────────────────────────┐    │   │
│   │  │ researcher     │ data-analyst   │ report-writer  │    │   │
│   │  │ (WebSearch,    │ (Glob,Read,    │ (Skill,Write,  │    │   │
│   │  │  Write)        │  Bash,Write)   │  Glob,Read,    │    │   │
│   │  │                │                │  Bash)         │    │   │
│   │  └──────────────────────────────────────────────────┘    │   │
│   └─────────────────────────────────────────────────────────┘   │
│                              │                                    │
│                    RealtimeHooks                                  │
│              (PreToolUse / PostToolUse)                           │
└───────────────────────────────────────────────────────────────────┘
```

## 1. Hook 注册机制

在 `backend/agent/research_agent.py:126-139` 中注册 hooks：

```python
sdk_hooks = {
    'PreToolUse': [
        HookMatcher(
            matcher=None,  # 匹配所有工具
            hooks=[hooks.pre_tool_use_hook]
        )
    ],
    'PostToolUse': [
        HookMatcher(
            matcher=None,
            hooks=[hooks.post_tool_use_hook]
        )
    ]
}
```

- **PreToolUse**: 工具执行**前**触发
- **PostToolUse**: 工具执行**后**触发
- `matcher=None` 表示拦截所有工具调用

## 2. Hook 工作流程

### 2.1 工具开始时 (`pre_tool_use_hook`)

文件: `backend/agent/hooks/realtime_hooks.py:232`

```python
async def pre_tool_use_hook(self, hook_input, tool_use_id, context):
    tool_name = hook_input['tool_name']

    # 更新 session 状态
    await self.session_manager.set_current_tool(session_id, tool_name, agent_id)

    # 发送 tool_start 事件到前端（跳过 Task 工具，因为它会单独发 subagent_spawn）
    if tool_name != 'Task':
        event = ToolStartEvent(
            tool_name=tool_name,
            tool_use_id=tool_use_id,
            agent_id=agent_id,
        )
        await self.connection_manager.send_event(session_id, event)

    return {'continue_': True}  # 允许工具继续执行
```

### 2.2 工具完成时 (`post_tool_use_hook`)

文件: `backend/agent/hooks/realtime_hooks.py:255`

```python
async def post_tool_use_hook(self, hook_input, tool_use_id, context):
    # 检查是否是子代理完成（Task 工具的 tool_use_id 对应一个子代理）
    if tool_use_id in self.subagent_sessions:
        # 发送 subagent_complete 事件
        event = SubagentCompleteEvent(subagent_id=..., success=True)
    else:
        # 发送普通 tool_complete 事件
        event = ToolCompleteEvent(tool_name=..., success=True)

    await self.connection_manager.send_event(session_id, event)
```

## 3. 子代理生成追踪

在 `backend/agent/research_agent.py:221-232` 处理 `Task` 工具调用：

```python
if block.name == 'Task':
    subagent_type = block.input.get('subagent_type')  # researcher/data-analyst/report-writer
    description = block.input.get('description')

    # 注册子代理生成
    await hooks.register_subagent_spawn(
        tool_use_id=block.id,  # 用于后续追踪完成
        subagent_type=subagent_type,
        description=description,
        prompt=prompt
    )
```

`register_subagent_spawn` (`realtime_hooks.py:154`) 会：

1. 生成唯一 ID（如 `RESEARCHER-1`）
2. 发送 `dispatch` 事件（调度通知）
3. 发送 `subagent_spawn` 事件（子代理启动）

## 4. 事件类型汇总

文件: `backend/models/events.py`

| 事件类型 | 触发时机 | 数据字段 |
|---------|---------|---------|
| `text_delta` | 代理输出文本 | text, agent_id |
| `thinking` | 主代理规划中 | content, phase |
| `dispatch` | 准备启动子代理 | action, target_agent, task_summary |
| `tool_start` | 工具开始执行 | tool_name, tool_use_id |
| `tool_complete` | 工具执行完成 | tool_name, success, error |
| `subagent_spawn` | 子代理启动 | subagent_id, subagent_type, description |
| `subagent_complete` | 子代理完成 | subagent_id, success |
| `message_complete` | 整体完成 | full_text, report_path |
| `artifacts_ready` | 产出文件就绪 | artifacts[], primary_report |

## 5. 实时推送链路

```
Claude SDK 流式响应
       │
       ▼
AgentManager.receive_response()  ─────► 处理 AssistantMessage
       │
       ├──► TextBlock ──► hooks.publish_text_delta() ──► TextDeltaEvent
       │
       └──► ToolUseBlock (Task) ──► hooks.register_subagent_spawn()
                                          │
                                          ├──► DispatchEvent
                                          └──► SubagentSpawnEvent
                                                     │
                        ┌──────────────────────────────┘
                        ▼
              子代理执行工具时...
                        │
        PreToolUse Hook │ ──► ToolStartEvent
                        │
                   工具执行...
                        │
       PostToolUse Hook │ ──► ToolCompleteEvent / SubagentCompleteEvent
                        │
                        ▼
              ConnectionManager.send_event()
                        │
                        ▼
               WebSocket.send_json() ──────► 前端实时更新
```

## 6. 关键设计点

### 6.1 parent_tool_use_id 追踪

通过 `tool_use_id` 关联子代理与其工具调用，实现层级追踪。每个子代理的所有工具调用都带有对应的 `parent_tool_use_id`。

### 6.2 去重机制

文件: `realtime_hooks.py:167-176`

使用 `_spawned_descriptions` 字典防止重复发送相同任务的 spawn 事件：

```python
desc_key = description.strip()[:100]  # 使用前100字符作为key
if desc_key in self._spawned_descriptions:
    existing_id = self._spawned_descriptions[desc_key]
    # 跳过重复的spawn事件
    return existing_id
```

### 6.3 上下文管理

`set_current_context()` 维护当前正在执行的是哪个子代理，确保事件携带正确的 `agent_id`：

```python
def get_agent_id(self) -> str:
    if self._current_parent_id and self._current_parent_id in self.subagent_sessions:
        return self.subagent_sessions[self._current_parent_id]["subagent_id"]
    return "MAIN_AGENT"
```

### 6.4 异步推送

所有事件通过 `ConnectionManager.send_event()` 异步发送，不阻塞主流程：

```python
async def send_event(self, session_id: str, event: SSEEvent):
    event.session_id = session_id
    connections = list(self._connections.get(session_id, set()))

    for websocket in connections:
        await websocket.send_json(event.model_dump())
```

## 7. 子代理定义

文件: `backend/agent/research_agent.py:69-109`

| 子代理 | 工具 | 职责 |
|-------|------|------|
| `researcher` | WebSearch, Write | 网络搜索，写入研究笔记到 `files/research_notes/` |
| `data-analyst` | Glob, Read, Bash, Write | 读取研究笔记，生成图表到 `files/charts/`，数据摘要到 `files/data/` |
| `report-writer` | Skill, Write, Glob, Read, Bash | 综合所有材料，生成PDF报告到 `files/reports/` |

主控 Lead Agent 只有 `Task` 工具，用于协调和派发任务给子代理。

## 8. 文件结构

```
backend/
├── agent/
│   ├── research_agent.py    # AgentManager, 子代理定义
│   ├── hooks/
│   │   └── realtime_hooks.py # RealtimeHooks, 事件发布
│   └── prompts/              # 各代理的系统提示词
├── api/
│   └── websocket.py          # WebSocket端点, ConnectionManager
├── models/
│   └── events.py             # 事件类型定义 (Pydantic)
└── core/
    └── session_manager.py    # 会话状态管理
```
