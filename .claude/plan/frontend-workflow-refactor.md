# 前端重构计划：Mission Control 布局

**任务**: 前端重构以支持通用 Agent 架构 + 可插拔工作流 + 可视化执行
**方案**: Mission Control 三栏布局
**日期**: 2026-01-24
**Gemini Session**: bd7ccb89-0997-4106-86cc-90cb0b3e244f

---

## 1. 架构概览

### 1.1 布局结构

```
┌─────────────┬────────────────────────────┬───────────────────┐
│ SessionBar  │       ChatWorkspace        │   AgentMonitor    │
│   (250px)   │          (1fr)             │     (350px)       │
├─────────────┼────────────────────────────┼───────────────────┤
│             │                            │                   │
│ [+ New]     │  WorkflowHeader            │  StageStepper     │
│             │  ┌────────────────────┐    │  ○ Research       │
│ ● Session 1 │  │ [User Message]     │    │  ● Analysis       │
│ ○ Session 2 │  │ [System: Stage...] │    │  ○ Report         │
│ ○ Session 3 │  │ [Assistant Reply]  │    │                   │
│             │  └────────────────────┘    │  ─────────────    │
│             │                            │  SubagentStream   │
│             │  [Input Area]              │  🔍 RESEARCHER-1  │
│             │                            │  📊 ANALYST-1     │
└─────────────┴────────────────────────────┴───────────────────┘
```

### 1.2 组件层级

```
App
├── ConfigProvider (Theme/Global Context)
└── MissionControlLayout
    ├── SessionSidebar (Left)
    │   ├── NewSessionButton
    │   └── SessionList
    │       └── SessionItem
    │
    ├── ChatWorkspace (Center)
    │   ├── WorkflowHeader
    │   ├── MessageList
    │   │   ├── SystemMessage
    │   │   └── ChatMessage
    │   └── InputArea
    │
    ├── AgentMonitor (Right)
    │   ├── StageStepper
    │   │   └── StageNode
    │   ├── SubagentStream
    │   │   └── SubagentCard
    │   └── ArtifactsPanel
    │
    └── WorkflowConfigModal (Overlay)
        ├── TemplateSelector
        └── YamlEditor
```

---

## 2. 状态管理重构

### 2.1 agentStore.ts（重构）

```typescript
// 类型定义
interface SessionState {
  id: string;
  workflowId: string;
  status: 'idle' | 'running' | 'paused' | 'completed' | 'error';
  currentStageId: string | null;
  activeSubagents: string[];  // IDs
  artifacts: string[];        // IDs
  thinkingSteps: ThinkingStep[];
  dispatchActions: DispatchAction[];
}

interface AgentStore {
  // 规范化实体
  sessions: Record<string, SessionState>;
  subagents: Record<string, Subagent>;
  artifacts: Record<string, Artifact>;

  // UI 状态
  activeSessionId: string | null;

  // Actions
  createSession: (workflowId: string) => string;
  setActiveSession: (id: string) => void;
  deleteSession: (id: string) => void;

  // 会话级操作（需要 sessionId）
  addSubagent: (sessionId: string, agent: Subagent) => void;
  completeSubagent: (sessionId: string, subagentId: string) => void;
  updateStage: (sessionId: string, stageId: string) => void;
  setSessionStatus: (sessionId: string, status: SessionState['status']) => void;
}
```

### 2.2 workflowStore.ts（新增）

```typescript
interface WorkflowDefinition {
  id: string;
  name: string;
  description: string;
  version: string;
  stages: StageDefinition[];
  agents: Record<string, AgentDefinition>;
  displayNames: Record<string, string>;
}

interface StageDefinition {
  id: string;
  name: string;
  type: 'parallel' | 'sequential';
  agentType: string;
  dependsOn: string[];
  parallelism?: string;
}

interface WorkflowStore {
  definitions: Record<string, WorkflowDefinition>;
  isLoading: boolean;
  error: string | null;

  // Actions
  fetchWorkflows: () => Promise<void>;
  getWorkflow: (id: string) => WorkflowDefinition | undefined;
  saveWorkflow: (def: WorkflowDefinition) => Promise<void>;
  deleteWorkflow: (id: string) => Promise<void>;
  validateYaml: (yaml: string) => ValidationResult;
}
```

### 2.3 chatStore.ts（修改）

```typescript
interface ChatStore {
  // 改为按会话键控
  messagesBySession: Record<string, Message[]>;

  // Actions（需要 sessionId）
  addMessage: (sessionId: string, message: Omit<Message, 'id' | 'timestamp'>) => string;
  appendToMessage: (sessionId: string, messageId: string, text: string) => void;
  clearSession: (sessionId: string) => void;
}
```

---

## 3. 新增组件清单

### 3.1 布局组件

| 组件 | 文件路径 | 职责 |
|------|----------|------|
| `MissionControlLayout` | `src/layouts/MissionControlLayout.tsx` | CSS Grid 三栏布局，响应式折叠 |
| `SessionSidebar` | `src/components/Session/SessionSidebar.tsx` | 会话列表容器 |
| `AgentMonitor` | `src/components/Monitor/AgentMonitor.tsx` | 右侧代理状态面板 |

### 3.2 会话组件

| 组件 | 文件路径 | 职责 |
|------|----------|------|
| `SessionList` | `src/components/Session/SessionList.tsx` | 会话列表 |
| `SessionItem` | `src/components/Session/SessionItem.tsx` | 单个会话项 |
| `NewSessionButton` | `src/components/Session/NewSessionButton.tsx` | 新建会话按钮 |

### 3.3 工作流组件

| 组件 | 文件路径 | 职责 |
|------|----------|------|
| `StageStepper` | `src/components/Workflow/StageStepper.tsx` | 阶段进度可视化 |
| `StageNode` | `src/components/Workflow/StageNode.tsx` | 单个阶段节点 |
| `WorkflowHeader` | `src/components/Workflow/WorkflowHeader.tsx` | 当前工作流信息 |
| `WorkflowSelector` | `src/components/Workflow/WorkflowSelector.tsx` | 工作流选择下拉框 |
| `WorkflowConfigModal` | `src/components/Workflow/WorkflowConfigModal.tsx` | 工作流配置弹窗 |
| `YamlEditor` | `src/components/Workflow/YamlEditor.tsx` | YAML 编辑器（Monaco） |

### 3.4 监控组件

| 组件 | 文件路径 | 职责 |
|------|----------|------|
| `SubagentStream` | `src/components/Monitor/SubagentStream.tsx` | 子代理实时流 |

---

## 4. 文件结构

```
frontend/src/
├── layouts/
│   └── MissionControlLayout.tsx      # 新增
├── components/
│   ├── Session/                      # 新增目录
│   │   ├── SessionSidebar.tsx
│   │   ├── SessionList.tsx
│   │   ├── SessionItem.tsx
│   │   └── NewSessionButton.tsx
│   ├── Workflow/                     # 新增目录
│   │   ├── StageStepper.tsx
│   │   ├── StageNode.tsx
│   │   ├── WorkflowHeader.tsx
│   │   ├── WorkflowSelector.tsx
│   │   ├── WorkflowConfigModal.tsx
│   │   └── YamlEditor.tsx
│   ├── Monitor/                      # 新增目录
│   │   ├── AgentMonitor.tsx
│   │   └── SubagentStream.tsx
│   ├── Chat/                         # 现有（修改）
│   │   ├── ChatContainer.tsx         # 重构为 ChatWorkspace
│   │   └── ...
│   └── Status/                       # 现有（修改）
│       ├── SubagentCard.tsx          # 修改：动态图标/颜色
│       └── ...
├── stores/
│   ├── agentStore.ts                 # 重构
│   ├── chatStore.ts                  # 修改
│   ├── workflowStore.ts              # 新增
│   └── configStore.ts                # 现有
├── hooks/
│   ├── useWebSocket.ts               # 重构：事件路由
│   ├── useSession.ts                 # 新增
│   └── useWorkflow.ts                # 新增
└── App.tsx                           # 重构
```

---

## 5. 实施阶段

### Phase 1: 状态管理重构（优先级最高）

**目标**: 将单例 Store 改为多会话 Store

**任务**:
1. [ ] 重构 `agentStore.ts` - 添加 `sessions` 字典结构
2. [ ] 修改 `chatStore.ts` - 添加 `messagesBySession` 结构
3. [ ] 新增 `workflowStore.ts` - 工作流定义管理
4. [ ] 重构 `useWebSocket.ts` - 基于 session_id 事件路由

### Phase 2: 布局重构

**目标**: 实现三栏 Mission Control 布局

**任务**:
1. [ ] 新增 `MissionControlLayout.tsx`
2. [ ] 新增 `SessionSidebar.tsx` + `SessionList.tsx`
3. [ ] 新增 `AgentMonitor.tsx`
4. [ ] 重构 `App.tsx` 使用新布局
5. [ ] 迁移现有 `ChatContainer` 到中间区域

### Phase 3: 工作流可视化

**目标**: 实现阶段进度和子代理可视化

**任务**:
1. [ ] 新增 `StageStepper.tsx` + `StageNode.tsx`
2. [ ] 新增 `WorkflowHeader.tsx`
3. [ ] 新增 `SubagentStream.tsx`
4. [ ] 修改 `SubagentCard.tsx` - 动态图标/颜色映射

### Phase 4: 工作流配置

**目标**: 实现工作流选择和 YAML 编辑

**任务**:
1. [ ] 新增 `WorkflowSelector.tsx`
2. [ ] 新增 `WorkflowConfigModal.tsx`
3. [ ] 新增 `YamlEditor.tsx`（集成 Monaco Editor）
4. [ ] 实现工作流 CRUD API 调用

---

## 6. 响应式设计

### 断点策略

| 断点 | 宽度 | 布局 |
|------|------|------|
| Desktop | > 1280px | 三栏完整显示 |
| Laptop | 1024-1280px | 三栏，侧边栏仅图标 |
| Tablet | 768-1024px | 两栏，AgentMonitor 变为抽屉 |
| Mobile | < 768px | 单栏，汉堡菜单 |

### Tailwind 配置

```javascript
// tailwind.config.js 扩展
theme: {
  extend: {
    colors: {
      // 层级表面颜色
      surface: {
        1: '#0f172a',  // Slate 950 - 背景
        2: '#1e293b',  // Slate 800 - 面板
        3: '#334155',  // Slate 700 - 卡片
      },
      // 状态颜色
      stage: {
        pending: '#64748b',   // Slate 500
        active: '#60a5fa',    // Blue 400
        success: '#34d399',   // Emerald 400
        error: '#fb7185',     // Rose 400
      }
    }
  }
}
```

---

## 7. 关键组件规格

### 7.1 StageStepper

```tsx
interface StageStepperProps {
  stages: StageDefinition[];
  currentStageId: string | null;
  completedStages: string[];
}

// 视觉规格：
// - 垂直布局，连接线连接各节点
// - Pending: 灰色圆点
// - Active: 蓝色脉冲动画 + ring
// - Completed: 绿色 + 勾选图标
// - Error: 红色 + X 图标
```

### 7.2 SessionItem

```tsx
interface SessionItemProps {
  session: SessionSummary;
  isActive: boolean;
  onClick: () => void;
}

// 显示信息：
// - 状态指示器（圆点颜色）
// - 工作流名称
// - 创建时间
// - 最后消息摘要（截断）
```

### 7.3 WorkflowConfigModal

```tsx
interface WorkflowConfigModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelect: (workflowId: string) => void;
}

// 功能：
// - 工作流模板列表
// - YAML 预览/编辑
// - 实时 Schema 验证
// - 克隆/创建按钮
```

---

## 8. WebSocket 事件扩展

### 新增事件处理

```typescript
// useWebSocket.ts
case 'workflow_start':
  store.updateSessionState(session_id, {
    status: 'running',
    workflowId: event.workflow_id
  });
  break;

case 'stage_start':
  store.updateSessionState(session_id, {
    currentStageId: event.stage_id
  });
  break;

case 'stage_complete':
  store.addCompletedStage(session_id, event.stage_id);
  break;
```

---

## 9. 依赖项

### 新增依赖

```json
{
  "@monaco-editor/react": "^4.6.0",
  "yaml": "^2.3.4"
}
```

---

## 10. 验收标准

- [ ] 可以创建多个独立会话
- [ ] 会话间状态完全隔离
- [ ] 阶段进度实时可视化
- [ ] 可以选择不同工作流
- [ ] YAML 编辑器正常工作
- [ ] 响应式布局（桌面/平板/移动端）
- [ ] 向后兼容现有功能

---

*计划生成时间: 2026-01-24*
*基于 Gemini 架构分析*
