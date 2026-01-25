# Multi-Agent Research System Architecture

本文档详细描述基于 Claude Agent SDK 的多代理研究系统架构设计。

## 1. 系统概述

### 1.1 目标与边界

多代理研究系统通过协调专业化子代理（researcher、data-analyst、report-writer）来完成研究任务，并生成包含数据可视化的 PDF 报告。系统支持 WebSocket 实时通信，实现前端对代理执行过程的实时监控。

### 1.2 核心特性

- **多代理协调**：Lead Agent 统一调度，子代理专业分工
- **实时事件流**：基于 WebSocket 的双向实时通信
- **Hook 驱动**：Pre/PostToolUse 钩子捕获工具执行状态
- **产物管理**：自动扫描并聚合研究产出文件

---

## 2. 架构模式

系统采用 **事件驱动 + 分层协调器 + 多代理编排** 架构模式：

| 层级 | 组件 | 职责 |
|------|------|------|
| Orchestration | `AgentManager` | 管理 Claude SDK 客户端、协调子代理、处理消息流 |
| Event Adapter | `RealtimeHooks` | 捕获工具调用、发布事件、管理子代理生命周期 |
| Transport | `ConnectionManager` | WebSocket 连接管理、事件广播 |
| State Store | `SessionManager` | 会话状态、当前工具、执行状态追踪 |

---

## 3. 系统架构图

```mermaid
flowchart TD
  U[User/Frontend] -->|WebSocket message| WS[ConnectionManager]
  WS -->|create/lookup session| SM[SessionManager]
  WS -->|enqueue task| AM[AgentManager]

  AM -->|ClaudeAgentOptions + hooks| SDK[Claude SDK Client]
  SDK -->|stream response| AM
  AM -->|AssistantMessage blocks| RH[RealtimeHooks]

  RH -->|text_delta/thinking/dispatch| WS
  RH -->|tool_start/tool_complete| WS
  RH -->|subagent_spawn/subagent_complete| WS
  WS -->|events| U

  AM -->|Task tool| SUB[Subagents]
  SUB -->|tools + writes| FS[files/...]

  AM -->|scan artifacts| AR[artifacts_ready]
  AR --> WS --> U
  AM -->|message_complete| WS

  AM -->|update status| SM

  subgraph Subagents[子代理]
    R[researcher<br/>WebSearch, Write]
    DA[data-analyst<br/>Glob, Read, Bash, Write]
    RW[report-writer<br/>Skill, Write, Glob, Read, Bash]
  end

  subgraph FileSystem[文件系统]
    RN[files/research_notes/]
    DATA[files/data/]
    CHARTS[files/charts/]
    REPORTS[files/reports/]
  end
```

---

## 4. 核心组件说明

### 4.1 AgentManager

**文件**: `backend/agent/research_agent.py`

```python
class AgentManager:
    """
    管理 Claude SDK 客户端生命周期和消息处理。
    支持从数据库动态加载配置，具备默认配置回退机制。
    """
```

**职责**：
- 初始化 Claude SDK 客户端
- 加载代理配置（Prompts、AgentDefinitions）
- 处理流式响应并分发到 Hooks
- 扫描产物目录并发送 `artifacts_ready` 事件
- 更新会话状态

### 4.2 RealtimeHooks

**文件**: `backend/agent/hooks/realtime_hooks.py`

**职责**：
- 实现 `PreToolUse` / `PostToolUse` 钩子
- 管理子代理生命周期（spawn → complete）
- 发布各类事件到 WebSocket
- 维护 `parent_tool_use_id` 映射关系

**关键方法**：

| 方法 | 触发时机 | 发布事件 |
|------|----------|----------|
| `pre_tool_use_hook()` | 工具执行前 | `ToolStartEvent` |
| `post_tool_use_hook()` | 工具执行后 | `ToolCompleteEvent` / `SubagentCompleteEvent` |
| `register_subagent_spawn()` | Task 工具调用时 | `DispatchEvent` + `SubagentSpawnEvent` |
| `publish_text_delta()` | 文本流输出 | `TextDeltaEvent` / `ThinkingEvent` |

### 4.3 ConnectionManager

**文件**: `backend/api/websocket.py`

**职责**：
- 管理 WebSocket 连接池
- 按 session_id 扇出事件到多个客户端
- 处理连接/断开生命周期

```python
async def send_event(self, session_id: str, event: SSEEvent):
    connections = list(self._connections.get(session_id, set()))
    for websocket in connections:
        await websocket.send_json(event.model_dump())
```

### 4.4 SessionManager

**文件**: `backend/core/session_manager.py`

**职责**：
- 创建和管理会话状态
- 追踪当前执行工具和代理
- 维护会话状态机（IDLE → PROCESSING → COMPLETED/ERROR）

---

## 5. 代理定义

### 5.1 Lead Agent（主控代理）

- **工具**: 仅 `Task`
- **模型**: 默认模型
- **职责**: 任务规划、子代理调度、结果汇总

### 5.2 子代理

| 子代理 | 工具 | 模型 | 职责 | 输出目录 |
|--------|------|------|------|----------|
| `researcher` | WebSearch, Write | haiku | 网络搜索、整理研究笔记 | `files/research_notes/` |
| `data-analyst` | Glob, Read, Bash, Write | haiku | 数据分析、生成图表 | `files/data/`, `files/charts/` |
| `report-writer` | Skill, Write, Glob, Read, Bash | haiku | 综合报告、PDF 生成 | `files/reports/` |

---

## 6. 事件模型

### 6.1 事件类型总览

| 事件类型 | 触发时机 | 关键字段 |
|----------|----------|----------|
| `text_delta` | 代理输出文本 | `text`, `agent_id` |
| `thinking` | 主代理规划中 | `content`, `phase` |
| `dispatch` | 准备启动子代理 | `action`, `target_agent`, `task_summary` |
| `tool_start` | 工具开始执行 | `tool_name`, `tool_use_id`, `agent_id` |
| `tool_complete` | 工具执行完成 | `tool_name`, `success`, `error` |
| `subagent_spawn` | 子代理启动 | `subagent_id`, `subagent_type`, `description` |
| `subagent_complete` | 子代理完成 | `subagent_id`, `success` |
| `message_complete` | 整体完成 | `full_text`, `report_path` |
| `artifacts_ready` | 产出文件就绪 | `artifacts[]`, `primary_report` |
| `error` | 错误发生 | `error_type`, `message`, `details` |

### 6.2 事件时序规则

1. **Task 工具特殊处理**：`Task` 工具不发送 `tool_start`，而是发送 `dispatch` + `subagent_spawn`
2. **Thinking vs TextDelta**：主代理输出超过 100 字符的长文本会同时作为 `thinking` 事件发送
3. **Artifacts 触发条件**：会话完成后扫描输出目录，30 分钟内的文件被收集

---

## 7. 典型执行流程时序图

```mermaid
sequenceDiagram
  participant User as 用户/前端
  participant WS as ConnectionManager
  participant SM as SessionManager
  participant AM as AgentManager
  participant SDK as Claude SDK
  participant RH as RealtimeHooks
  participant Sub as 子代理
  participant FS as 文件系统

  User->>WS: 发送研究请求
  WS->>SM: 创建/获取会话
  SM-->>WS: session_id
  WS->>AM: process_message(session, message)

  rect rgb(40, 60, 80)
    Note over AM,SDK: Lead Agent 规划阶段
    AM->>SDK: query(prompt)
    SDK-->>AM: stream AssistantMessage
    AM->>RH: 设置上下文
    RH->>WS: text_delta (规划内容)
    RH->>WS: thinking (分析过程)
  end

  rect rgb(60, 80, 60)
    Note over AM,Sub: Researcher 子代理
    AM->>RH: register_subagent_spawn("researcher")
    RH->>WS: dispatch + subagent_spawn
    SDK->>Sub: 执行 researcher
    Sub->>FS: WebSearch → Write notes
    RH->>WS: tool_start/tool_complete
    RH->>WS: subagent_complete
  end

  rect rgb(80, 60, 60)
    Note over AM,Sub: Data-Analyst 子代理
    AM->>RH: register_subagent_spawn("data-analyst")
    RH->>WS: dispatch + subagent_spawn
    SDK->>Sub: 执行 data-analyst
    Sub->>FS: Read notes → Bash (matplotlib) → Write charts
    RH->>WS: tool_start/tool_complete
    RH->>WS: subagent_complete
  end

  rect rgb(60, 60, 80)
    Note over AM,Sub: Report-Writer 子代理
    AM->>RH: register_subagent_spawn("report-writer")
    RH->>WS: dispatch + subagent_spawn
    SDK->>Sub: 执行 report-writer
    Sub->>FS: Read all → Skill(pdf) → Write report
    RH->>WS: tool_start/tool_complete
    RH->>WS: subagent_complete
  end

  AM->>AM: scan_artifacts()
  AM->>WS: artifacts_ready
  AM->>WS: message_complete
  AM->>SM: update_status(COMPLETED)
  WS->>User: 所有事件实时推送
```

---

## 8. 数据流与文件流

### 8.1 输入流

```
用户请求 → WebSocket → SessionManager → AgentManager → Claude SDK
```

### 8.2 流式响应处理

```
Claude SDK 流式输出
       │
       ▼
AgentManager.receive_response()
       │
       ├──► TextBlock ──► hooks.publish_text_delta() ──► TextDeltaEvent
       │
       └──► ToolUseBlock (Task) ──► hooks.register_subagent_spawn()
                                          │
                                          ├──► DispatchEvent
                                          └──► SubagentSpawnEvent
```

### 8.3 文件产出流

```
子代理执行
    │
    ├─ researcher     → files/research_notes/*.md
    ├─ data-analyst   → files/data/*.json + files/charts/*.png
    └─ report-writer  → files/reports/*.pdf

    ↓ (会话完成后)

scan_artifacts() → ArtifactsReadyEvent
```

---

## 9. Hook 内部逻辑

```mermaid
flowchart TD
    A[Claude SDK 工具调用] --> B{工具类型?}

    B -->|Task| C[register_subagent_spawn]
    C --> D[生成 subagent_id<br/>如 RESEARCHER-1]
    D --> E[发送 DispatchEvent]
    E --> F[发送 SubagentSpawnEvent]
    F --> G[记录 tool_use_id 映射]

    B -->|其他工具| H[pre_tool_use_hook]
    H --> I[发送 ToolStartEvent]
    I --> J[工具执行...]
    J --> K[post_tool_use_hook]

    K --> L{是否子代理完成?}
    L -->|是| M[发送 SubagentCompleteEvent]
    L -->|否| N[发送 ToolCompleteEvent]

    G --> O[子代理执行工具]
    O --> H
```

---

## 10. 子代理生命周期

```mermaid
stateDiagram-v2
    [*] --> Idle: 会话创建

    Idle --> Planning: 收到用户消息
    Planning --> Dispatching: Lead Agent 决策

    Dispatching --> Spawned: Task 工具调用
    Spawned --> Executing: 子代理开始执行

    Executing --> ToolRunning: 工具调用
    ToolRunning --> Executing: 工具完成

    Executing --> Completed: 子代理任务完成
    Completed --> Dispatching: 还有其他子代理
    Completed --> Finalizing: 所有子代理完成

    Finalizing --> ArtifactsReady: 扫描产物
    ArtifactsReady --> [*]: 会话结束
```

---

## 11. 前后端接口

### 11.1 WebSocket 端点

```
ws://localhost:8000/api/ws/{session_id}
```

### 11.2 事件数据结构

```typescript
// 基础事件结构
interface SSEEvent {
  event_type: string;
  timestamp: string;
  session_id?: string;
}

// 示例：SubagentSpawnEvent
interface SubagentSpawnEvent extends SSEEvent {
  event_type: "subagent_spawn";
  subagent_id: string;      // e.g., "RESEARCHER-1"
  subagent_type: string;    // e.g., "researcher"
  description: string;      // 任务描述
  prompt?: string;          // 子代理 prompt
}
```

---

## 12. 参考文件

| 文件 | 说明 |
|------|------|
| `backend/agent/research_agent.py` | AgentManager 实现、子代理定义 |
| `backend/agent/hooks/realtime_hooks.py` | RealtimeHooks 实现、事件发布 |
| `backend/api/websocket.py` | WebSocket 端点、ConnectionManager |
| `backend/core/session_manager.py` | 会话状态管理 |
| `backend/models/events.py` | 事件类型定义 (Pydantic) |
| `backend/agent/prompts/` | 各代理系统提示词 |

---

## 13. 风险与改进方向

### 13.1 当前风险

1. **事件一致性**：Task 工具与 subagent 生命周期事件的映射依赖 `tool_use_id`，需确保唯一性
2. **状态同步**：多 WebSocket 客户端连接时的事件顺序一致性
3. **产物时效性**：`artifacts_ready` 扫描基于 30 分钟时间窗口，长任务可能遗漏

### 13.2 改进建议

1. **任务状态机**：引入显式状态机抽象，统一子代理生命周期管理
2. **事件去重**：在 RealtimeHooks 层面增加事件去重逻辑
3. **消息队列**：考虑引入轻量消息层，支持多消费者场景

---

*文档生成时间: 2026-01-24*
*基于 Codex 架构分析*
