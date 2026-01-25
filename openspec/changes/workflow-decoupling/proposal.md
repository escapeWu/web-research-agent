# OpenSpec Proposal: Agent 工作流与系统框架解耦

**Proposal ID**: workflow-decoupling-001
**Created**: 2026-01-24
**Status**: Draft
**Authors**: CCG Multi-Model Collaboration (Codex + Gemini + Claude)
**Gemini Session**: bd7ccb89-0997-4106-86cc-90cb0b3e244f

---

## 1. 概述

### 1.1 目标

将 Agent 工作流（研究代理流程）与系统框架（AgentManager、RealtimeHooks、ConnectionManager）解耦，使系统能够支持多套不同的 Agent 工作流，实现工作流的可插拔、可配置、可扩展。

### 1.2 核心问题

当前系统存在以下紧耦合点：

| 耦合点 | 位置 | 问题描述 |
|--------|------|----------|
| 硬编码代理配置 | `research_agent.py:DEFAULT_AGENT_CONFIGS` | 子代理类型、工具、模型固化在代码中 |
| 固化工作流步骤 | `prompts/lead_agent.txt` | 流程步骤与执行策略揉在一处 |
| 类型映射固化 | `realtime_hooks.py:SUBAGENT_TYPE_DISPLAY` | 新增子代理类型必须改框架代码 |

---

## 2. 架构设计

### 2.1 三层解耦架构

```
┌─────────────────────────────────────────────────────────────┐
│                   Workflow Definition Layer                  │
│  (工作流定义层 - 描述"是什么流程")                           │
│  - 工作流元数据、阶段定义、子代理配置、依赖关系              │
│  - 来源: YAML/JSON 文件 或 数据库                            │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   Workflow Engine Layer                      │
│  (工作流执行层 - 负责"如何执行流程")                         │
│  - 解析阶段 DAG、调度子代理、维护阶段状态                    │
│  - 处理并发与依赖、发送标准事件                              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                System Infrastructure Layer                   │
│  (系统框架层 - 提供通用能力)                                 │
│  - ConnectionManager: WebSocket 连接管理                     │
│  - SessionManager: 会话状态管理                              │
│  - RealtimeHooks: 事件格式化与传输                           │
│  - AgentManager: SDK 客户端生命周期                          │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 工作流定义模型 (Workflow Definition Schema)

```yaml
# 示例: workflows/research_v1.yaml
workflow:
  id: "research_v1"
  name: "Research Workflow"
  description: "多阶段研究工作流：搜索 → 分析 → 报告"
  version: "1.0.0"

metadata:
  default_model: "sonnet"
  artifacts_base_path: "files/"

stages:
  - id: "research"
    name: "Research Stage"
    type: "parallel"
    parallelism: 2-4  # 并行度
    agent_type: "researcher"
    instructions: "将用户请求分解为2-4个子主题，并行研究"
    output_dir: "research_notes/"

  - id: "analysis"
    name: "Data Analysis Stage"
    type: "sequential"
    agent_type: "data-analyst"
    depends_on: ["research"]
    instructions: "读取研究笔记，提取数据，生成图表"
    output_dir: "charts/"

  - id: "report"
    name: "Report Generation Stage"
    type: "sequential"
    agent_type: "report-writer"
    depends_on: ["analysis"]
    instructions: "综合所有材料，生成PDF报告"
    output_dir: "reports/"

agents:
  researcher:
    description: "网络搜索研究代理"
    tools: ["WebSearch", "Write"]
    model: "haiku"
    prompt_ref: "prompts/researcher.txt"

  data-analyst:
    description: "数据分析与可视化代理"
    tools: ["Glob", "Read", "Bash", "Write"]
    model: "haiku"
    prompt_ref: "prompts/data_analyst.txt"

  report-writer:
    description: "报告生成代理"
    tools: ["Skill", "Write", "Glob", "Read", "Bash"]
    model: "haiku"
    prompt_ref: "prompts/report_writer.txt"

display_names:
  researcher: "RESEARCHER"
  data-analyst: "DATA-ANALYST"
  report-writer: "REPORT-WRITER"

output_mapping:
  research_notes: "files/research_notes/"
  data: "files/data/"
  charts: "files/charts/"
  reports: "files/reports/"
```

---

## 3. 后端实现方案

### 3.1 新增组件

#### 3.1.1 WorkflowRegistry

```python
# backend/agent/workflow/registry.py
class WorkflowRegistry:
    """工作流注册表 - 管理所有工作流定义"""

    def __init__(self):
        self._workflows: Dict[str, WorkflowDefinition] = {}
        self._agent_types: Dict[str, AgentTypeConfig] = {}
        self._cache_lock = asyncio.Lock()
        self._cache_ttl: int = 300  # 缓存 TTL 秒数

    async def load_from_file(self, path: str) -> WorkflowDefinition:
        """从YAML文件加载工作流定义"""
        pass

    async def load_from_db(self, workflow_id: str) -> WorkflowDefinition:
        """从数据库加载工作流定义"""
        pass

    def get_workflow(self, workflow_id: str) -> WorkflowDefinition:
        """获取工作流定义"""
        pass

    def get_display_name(self, agent_type: str, workflow_id: str = None) -> str:
        """获取代理类型的显示名称"""
        pass

    def list_workflows(self) -> List[WorkflowSummary]:
        """列出所有可用工作流"""
        pass
```

#### 3.1.2 WorkflowEngine（完整状态机设计）

```python
# backend/agent/workflow/engine.py
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Any
import asyncio


class StageStatus(Enum):
    """阶段执行状态"""
    PENDING = "pending"           # 等待依赖完成
    READY = "ready"               # 依赖已满足，可执行
    RUNNING = "running"           # 执行中
    COMPLETED = "completed"       # 成功完成
    FAILED = "failed"             # 执行失败
    CANCELLED = "cancelled"       # 被取消
    SKIPPED = "skipped"           # 因依赖失败而跳过


class ExecutionStatus(Enum):
    """整体执行状态"""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    CANCELLING = "cancelling"     # 取消中（等待活跃任务结束）
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class StageState:
    """阶段运行时状态"""
    stage_id: str
    status: StageStatus = StageStatus.PENDING
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    retry_count: int = 0
    active_subagents: Set[str] = field(default_factory=set)
    completed_subagents: Set[str] = field(default_factory=set)
    artifacts: List[str] = field(default_factory=list)


@dataclass
class StageDag:
    """阶段依赖图"""
    stages: Dict[str, StageDefinition]
    adjacency: Dict[str, List[str]]      # stage_id -> 依赖它的阶段列表
    reverse_adjacency: Dict[str, List[str]]  # stage_id -> 它依赖的阶段列表
    in_degree: Dict[str, int]            # 入度计数


class WorkflowEngine:
    """
    工作流执行引擎 - 解析和执行工作流

    状态机设计：
    - 支持 DAG 拓扑排序执行
    - 循环依赖检测
    - 阶段级失败策略（retry/skip/abort）
    - 取消传播机制
    - 超时控制
    """

    # 配置常量
    DEFAULT_STAGE_TIMEOUT = 600  # 阶段默认超时 10 分钟
    DEFAULT_RETRY_COUNT = 2      # 默认重试次数
    CANCEL_TIMEOUT = 30          # 取消操作超时

    def __init__(
        self,
        workflow: WorkflowDefinition,
        agent_manager: "AgentManager",
        hooks: RealtimeHooks,
        session_id: str
    ):
        self.workflow = workflow
        self.agent_manager = agent_manager
        self.hooks = hooks
        self.session_id = session_id

        # 执行状态
        self._status: ExecutionStatus = ExecutionStatus.IDLE
        self._stage_states: Dict[str, StageState] = {}
        self._cancel_event: asyncio.Event = asyncio.Event()
        self._active_tasks: Dict[str, asyncio.Task] = {}
        self._lock = asyncio.Lock()

    # ==================== DAG 构建与校验 ====================

    def _build_stage_dag(self) -> StageDag:
        """
        构建阶段依赖图

        Returns:
            StageDag: 包含邻接表和入度信息的 DAG

        Raises:
            WorkflowValidationError: 如果检测到循环依赖或无效引用
        """
        stages = {s.id: s for s in self.workflow.stages}
        adjacency: Dict[str, List[str]] = {s_id: [] for s_id in stages}
        reverse_adjacency: Dict[str, List[str]] = {s_id: [] for s_id in stages}
        in_degree: Dict[str, int] = {s_id: 0 for s_id in stages}

        # 构建邻接表
        for stage in self.workflow.stages:
            for dep_id in stage.depends_on or []:
                if dep_id not in stages:
                    raise WorkflowValidationError(
                        f"Stage '{stage.id}' depends on unknown stage '{dep_id}'"
                    )
                adjacency[dep_id].append(stage.id)
                reverse_adjacency[stage.id].append(dep_id)
                in_degree[stage.id] += 1

        # 循环依赖检测 (Kahn's Algorithm)
        self._detect_cycles(stages, in_degree.copy())

        return StageDag(
            stages=stages,
            adjacency=adjacency,
            reverse_adjacency=reverse_adjacency,
            in_degree=in_degree
        )

    def _detect_cycles(self, stages: Dict, in_degree: Dict[str, int]):
        """
        使用 Kahn 算法检测循环依赖

        Raises:
            WorkflowValidationError: 如果存在循环依赖
        """
        queue = [s_id for s_id, deg in in_degree.items() if deg == 0]
        visited_count = 0

        while queue:
            current = queue.pop(0)
            visited_count += 1

            for neighbor in self._get_dependents(current, stages):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if visited_count != len(stages):
            # 找出循环中的节点
            cycle_nodes = [s_id for s_id, deg in in_degree.items() if deg > 0]
            raise WorkflowValidationError(
                f"Circular dependency detected involving stages: {cycle_nodes}"
            )

    def _get_dependents(self, stage_id: str, stages: Dict) -> List[str]:
        """获取依赖于指定阶段的所有阶段"""
        dependents = []
        for s_id, stage in stages.items():
            if stage_id in (stage.depends_on or []):
                dependents.append(s_id)
        return dependents

    # ==================== 执行状态机 ====================

    async def execute(self, user_message: str) -> ExecutionResult:
        """
        执行工作流

        状态转换: IDLE -> RUNNING -> COMPLETED/FAILED/CANCELLED
        """
        async with self._lock:
            if self._status != ExecutionStatus.IDLE:
                raise WorkflowExecutionError(
                    f"Cannot start execution in state: {self._status}"
                )
            self._status = ExecutionStatus.RUNNING

        try:
            # 1. 构建并校验 DAG
            dag = self._build_stage_dag()

            # 2. 处理空 DAG
            if not dag.stages:
                return ExecutionResult(
                    success=True,
                    message="Empty workflow - nothing to execute",
                    stages_completed=0
                )

            # 3. 初始化阶段状态
            for stage_id in dag.stages:
                self._stage_states[stage_id] = StageState(stage_id=stage_id)

            # 4. 发布工作流开始事件
            await self.hooks.publish_workflow_start(
                workflow_id=self.workflow.id,
                workflow_name=self.workflow.name,
                stages=[s.id for s in self.workflow.stages]
            )

            # 5. 生成 Lead Agent prompt
            lead_prompt = self._generate_lead_prompt()

            # 6. 执行 DAG
            result = await self._run_dag(dag, user_message, lead_prompt)

            # 7. 更新最终状态
            async with self._lock:
                self._status = (
                    ExecutionStatus.COMPLETED if result.success
                    else ExecutionStatus.FAILED
                )

            return result

        except asyncio.CancelledError:
            async with self._lock:
                self._status = ExecutionStatus.CANCELLED
            raise
        except Exception as e:
            async with self._lock:
                self._status = ExecutionStatus.FAILED
            raise

    async def _run_dag(
        self,
        dag: StageDag,
        message: str,
        prompt: str
    ) -> ExecutionResult:
        """
        按 DAG 拓扑顺序执行各阶段

        执行策略:
        - 入度为 0 的阶段可以立即执行
        - 阶段完成后更新依赖它的阶段的入度
        - 支持并行执行无依赖的阶段
        - 失败策略: 根据配置 retry/skip/abort
        """
        in_degree = dag.in_degree.copy()
        completed_stages: List[str] = []
        failed_stages: List[str] = []

        # 初始化就绪队列
        ready_queue = asyncio.Queue()
        for stage_id, degree in in_degree.items():
            if degree == 0:
                self._stage_states[stage_id].status = StageStatus.READY
                await ready_queue.put(stage_id)

        # 执行循环
        while True:
            # 检查取消
            if self._cancel_event.is_set():
                await self._cancel_remaining_stages(dag)
                break

            # 检查是否完成
            if len(completed_stages) + len(failed_stages) == len(dag.stages):
                break

            # 获取就绪阶段
            try:
                stage_id = await asyncio.wait_for(
                    ready_queue.get(),
                    timeout=1.0  # 定期检查取消状态
                )
            except asyncio.TimeoutError:
                continue

            # 执行阶段
            stage = dag.stages[stage_id]
            success = await self._execute_stage(stage, message, prompt)

            if success:
                completed_stages.append(stage_id)
                self._stage_states[stage_id].status = StageStatus.COMPLETED

                # 更新依赖此阶段的其他阶段
                for dependent_id in dag.adjacency[stage_id]:
                    in_degree[dependent_id] -= 1
                    if in_degree[dependent_id] == 0:
                        self._stage_states[dependent_id].status = StageStatus.READY
                        await ready_queue.put(dependent_id)
            else:
                failed_stages.append(stage_id)

                # 根据失败策略处理
                failure_policy = stage.failure_policy or "abort"
                if failure_policy == "abort":
                    # 标记所有依赖阶段为 SKIPPED
                    await self._skip_dependent_stages(stage_id, dag)
                    break
                elif failure_policy == "skip":
                    # 继续执行，但跳过依赖此阶段的阶段
                    await self._skip_dependent_stages(stage_id, dag)
                # retry 在 _execute_stage 内部处理

        return ExecutionResult(
            success=len(failed_stages) == 0 and not self._cancel_event.is_set(),
            stages_completed=len(completed_stages),
            stages_failed=len(failed_stages),
            completed_stages=completed_stages,
            failed_stages=failed_stages
        )

    async def _execute_stage(
        self,
        stage: StageDefinition,
        message: str,
        prompt: str
    ) -> bool:
        """
        执行单个阶段

        包含:
        - 超时控制
        - 重试逻辑
        - 子代理生命周期管理
        """
        state = self._stage_states[stage.id]
        state.status = StageStatus.RUNNING
        state.started_at = datetime.now().isoformat()

        # 发布阶段开始事件
        await self.hooks.publish_stage_start(
            stage_id=stage.id,
            stage_name=stage.name,
            expected_agents=self._calculate_expected_agents(stage)
        )

        max_retries = stage.retry_count or self.DEFAULT_RETRY_COUNT
        timeout = stage.timeout or self.DEFAULT_STAGE_TIMEOUT

        while state.retry_count <= max_retries:
            try:
                # 带超时的阶段执行
                await asyncio.wait_for(
                    self._run_stage_agents(stage, message, prompt),
                    timeout=timeout
                )

                state.completed_at = datetime.now().isoformat()

                # 发布阶段完成事件
                await self.hooks.publish_stage_complete(
                    stage_id=stage.id,
                    success=True,
                    duration_ms=self._calculate_duration(state)
                )

                return True

            except asyncio.TimeoutError:
                state.error = f"Stage timeout after {timeout}s"
                state.retry_count += 1

                if state.retry_count <= max_retries:
                    await self.hooks.publish_stage_retry(
                        stage_id=stage.id,
                        attempt=state.retry_count,
                        reason="timeout"
                    )
                    # 取消当前阶段的活跃子代理
                    await self._abort_stage_subagents(stage.id)

            except Exception as e:
                state.error = str(e)
                state.retry_count += 1

                if state.retry_count <= max_retries:
                    await self.hooks.publish_stage_retry(
                        stage_id=stage.id,
                        attempt=state.retry_count,
                        reason=str(e)
                    )

        # 所有重试失败
        state.status = StageStatus.FAILED
        state.completed_at = datetime.now().isoformat()

        await self.hooks.publish_stage_complete(
            stage_id=stage.id,
            success=False,
            duration_ms=self._calculate_duration(state),
            error=state.error
        )

        return False

    async def _run_stage_agents(
        self,
        stage: StageDefinition,
        message: str,
        prompt: str
    ):
        """执行阶段内的子代理"""
        if stage.type == "parallel":
            # 并行执行多个子代理
            parallelism = self._parse_parallelism(stage.parallelism)
            tasks = []
            for i in range(parallelism):
                task = asyncio.create_task(
                    self._spawn_subagent(stage, message, prompt, index=i)
                )
                self._active_tasks[f"{stage.id}_{i}"] = task
                tasks.append(task)

            # 等待所有完成
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # 检查是否有失败
            for result in results:
                if isinstance(result, Exception):
                    raise result
        else:
            # 顺序执行
            await self._spawn_subagent(stage, message, prompt, index=0)

    # ==================== 取消机制 ====================

    async def cancel(self, reason: str = "user_request") -> bool:
        """
        取消工作流执行

        状态转换: RUNNING -> CANCELLING -> CANCELLED
        """
        async with self._lock:
            if self._status not in (ExecutionStatus.RUNNING, ExecutionStatus.PAUSED):
                return False
            self._status = ExecutionStatus.CANCELLING

        # 设置取消事件
        self._cancel_event.set()

        # 取消所有活跃任务
        for task_id, task in self._active_tasks.items():
            if not task.done():
                task.cancel()

        # 等待任务结束（带超时）
        if self._active_tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*self._active_tasks.values(), return_exceptions=True),
                    timeout=self.CANCEL_TIMEOUT
                )
            except asyncio.TimeoutError:
                pass  # 超时后强制继续

        # 发布取消事件
        await self.hooks.publish_workflow_abort(
            workflow_id=self.workflow.id,
            reason=reason,
            aborted_subagents=list(self._get_active_subagent_ids())
        )

        async with self._lock:
            self._status = ExecutionStatus.CANCELLED

        return True

    async def _cancel_remaining_stages(self, dag: StageDag):
        """取消所有未完成的阶段"""
        for stage_id, state in self._stage_states.items():
            if state.status in (StageStatus.PENDING, StageStatus.READY, StageStatus.RUNNING):
                state.status = StageStatus.CANCELLED
                state.completed_at = datetime.now().isoformat()

    async def _abort_stage_subagents(self, stage_id: str):
        """中止指定阶段的所有子代理"""
        state = self._stage_states.get(stage_id)
        if state:
            for subagent_id in state.active_subagents:
                await self.hooks.publish_subagent_abort(
                    subagent_id=subagent_id,
                    reason="stage_retry"
                )
            state.active_subagents.clear()

    async def _skip_dependent_stages(self, failed_stage_id: str, dag: StageDag):
        """将依赖失败阶段的所有阶段标记为 SKIPPED"""
        to_skip = set()
        queue = [failed_stage_id]

        while queue:
            current = queue.pop(0)
            for dependent in dag.adjacency.get(current, []):
                if dependent not in to_skip:
                    to_skip.add(dependent)
                    queue.append(dependent)

        for stage_id in to_skip:
            state = self._stage_states[stage_id]
            state.status = StageStatus.SKIPPED
            state.error = f"Skipped due to failure of stage '{failed_stage_id}'"

    # ==================== 辅助方法 ====================

    def _generate_lead_prompt(self) -> str:
        """基于工作流定义生成 Lead Agent 的 system prompt"""
        stages_desc = "\n".join([
            f"- Stage '{s.id}': {s.instructions}"
            for s in self.workflow.stages
        ])

        return f"""You are coordinating the '{self.workflow.name}' workflow.

## Workflow Stages
{stages_desc}

## Execution Rules
1. Execute stages in order, respecting dependencies
2. For parallel stages, spawn multiple subagents
3. Pass outputs between stages via the designated directories
4. Report progress at each stage transition
"""

    def _parse_parallelism(self, spec: Optional[str]) -> int:
        """解析并行度规格 (e.g., '2-4' -> 3)"""
        if not spec:
            return 1
        if "-" in spec:
            min_p, max_p = map(int, spec.split("-"))
            return (min_p + max_p) // 2
        return int(spec)

    def _calculate_expected_agents(self, stage: StageDefinition) -> int:
        """计算阶段预期的子代理数量"""
        if stage.type == "parallel":
            return self._parse_parallelism(stage.parallelism)
        return 1

    def _calculate_duration(self, state: StageState) -> int:
        """计算阶段执行时长（毫秒）"""
        if state.started_at and state.completed_at:
            start = datetime.fromisoformat(state.started_at)
            end = datetime.fromisoformat(state.completed_at)
            return int((end - start).total_seconds() * 1000)
        return 0

    def _get_active_subagent_ids(self) -> Set[str]:
        """获取所有活跃子代理 ID"""
        ids = set()
        for state in self._stage_states.values():
            ids.update(state.active_subagents)
        return ids


# ==================== 异常定义 ====================

class WorkflowValidationError(Exception):
    """工作流定义验证错误"""
    pass


class WorkflowExecutionError(Exception):
    """工作流执行错误"""
    pass


@dataclass
class ExecutionResult:
    """执行结果"""
    success: bool
    message: str = ""
    stages_completed: int = 0
    stages_failed: int = 0
    completed_stages: List[str] = field(default_factory=list)
    failed_stages: List[str] = field(default_factory=list)
    artifacts: List[str] = field(default_factory=list)
```

### 3.2 重构现有组件

#### 3.2.1 AgentManager 改造

```python
# backend/agent/research_agent.py
class AgentManager:
    def __init__(
        self,
        connection_manager: Optional["ConnectionManager"] = None,
        session_manager: Optional[SessionManager] = None,
        workflow_registry: Optional[WorkflowRegistry] = None  # 新增
    ):
        self._connection_manager = connection_manager
        self.session_manager = session_manager or get_session_manager()
        self.workflow_registry = workflow_registry or get_workflow_registry()

        # 移除: self._prompts, self._agents, DEFAULT_AGENT_CONFIGS
        # 改为从 workflow_registry 动态获取

    async def process_message(
        self,
        session_id: str,
        message: str,
        workflow_id: str = "research_v1"  # 新增：指定工作流
    ):
        # 获取工作流定义
        workflow = self.workflow_registry.get_workflow(workflow_id)

        # 创建工作流引擎
        hooks = RealtimeHooks(session_id, self.connection_manager, self.session_manager)
        engine = WorkflowEngine(workflow, self, hooks)

        # 执行工作流
        return await engine.execute(message)
```

#### 3.2.2 RealtimeHooks 改造

```python
# backend/agent/hooks/realtime_hooks.py
class RealtimeHooks:
    def __init__(
        self,
        session_id: str,
        connection_manager: "ConnectionManager",
        session_manager: SessionManager,
        workflow: Optional[WorkflowDefinition] = None  # 新增
    ):
        self.workflow = workflow
        # ...

    def _normalize_subagent_type(self, subagent_type: str) -> str:
        """从工作流定义获取规范化类型"""
        if self.workflow:
            return self.workflow.normalize_agent_type(subagent_type)
        # 降级到默认映射
        return SUBAGENT_TYPE_DISPLAY.get(subagent_type, subagent_type.upper())
```

---

## 4. 前端实现方案

### 4.1 布局架构：Mission Control

采用三栏 Mission Control 布局，实现高信息密度的专业用户界面。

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

### 4.2 组件层级结构

```
App
├── ConfigProvider (Theme/Global Context)
└── MissionControlLayout (Grid: 250px | 1fr | 350px)
    ├── SessionSidebar (Left - Fixed Width)
    │   ├── NewSessionButton
    │   └── SessionList
    │       └── SessionItem (Status Indicator, Timestamp, Summary)
    │
    ├── ChatWorkspace (Center - Flexible)
    │   ├── WorkflowHeader (Current Workflow Name, Status Badge)
    │   ├── MessageList
    │   │   ├── SystemMessage (Workflow Events)
    │   │   └── ChatMessage (User/Assistant)
    │   └── InputArea (CommandSelector integration)
    │
    ├── AgentMonitor (Right - Collapsible/Fixed)
    │   ├── StageStepper (Visual Pipeline)
    │   │   └── StageNode (Icon, Name, Pulse animation)
    │   ├── SubagentStream (Filtered by Active Stage)
    │   │   └── SubagentCard
    │   └── ArtifactsPanel (Mini-view)
    │
    └── WorkflowConfigModal (Overlay)
        ├── TemplateSelector
        └── YamlEditor (Monaco/CodeMirror)
```

### 4.3 状态管理重构

#### 4.3.1 agentStore.ts（重构为多会话）

```typescript
// frontend/src/stores/agentStore.ts
interface SessionState {
  id: string;
  workflowId: string;
  status: 'idle' | 'running' | 'paused' | 'completed' | 'error';
  currentStageId: string | null;
  activeSubagents: string[];  // IDs only (normalized)
  artifacts: string[];        // IDs only (normalized)
  thinkingSteps: ThinkingStep[];
  dispatchActions: DispatchAction[];
}

interface AgentStore {
  // 规范化实体 (Normalized Entities)
  sessions: Record<string, SessionState>;
  subagents: Record<string, Subagent>;   // Global lookup
  artifacts: Record<string, Artifact>;   // Global lookup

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

#### 4.3.2 workflowStore.ts（新增）

```typescript
// frontend/src/stores/workflowStore.ts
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

#### 4.3.3 chatStore.ts（修改为按会话键控）

```typescript
// frontend/src/stores/chatStore.ts
interface ChatStore {
  // 改为按会话键控
  messagesBySession: Record<string, Message[]>;

  // Actions（需要 sessionId）
  addMessage: (sessionId: string, message: Omit<Message, 'id' | 'timestamp'>) => string;
  appendToMessage: (sessionId: string, messageId: string, text: string) => void;
  clearSession: (sessionId: string) => void;
}
```

### 4.4 WebSocket 事件路由

```typescript
// frontend/src/hooks/useWebSocket.ts
const handleEvent = (event: SSEEvent) => {
  const { session_id, event_type } = event;

  // 路由到对应会话
  switch (event_type) {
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

    case 'subagent_spawn':
      store.addSubagent(session_id, {
        id: event.subagent_id,
        type: event.subagent_type,
        status: 'running',
        parentId: event.parent_tool_use_id
      });
      break;

    case 'subagent_complete':
      store.completeSubagent(session_id, event.subagent_id);
      break;

    // ... 其他事件类型
  }
};
```

### 4.5 新增组件清单

#### 4.5.1 布局组件

| 组件 | 文件路径 | 职责 |
|------|----------|------|
| `MissionControlLayout` | `src/layouts/MissionControlLayout.tsx` | CSS Grid 三栏布局，响应式折叠 |
| `SessionSidebar` | `src/components/Session/SessionSidebar.tsx` | 会话列表容器 |
| `AgentMonitor` | `src/components/Monitor/AgentMonitor.tsx` | 右侧代理状态面板 |

#### 4.5.2 会话组件

| 组件 | 文件路径 | 职责 |
|------|----------|------|
| `SessionList` | `src/components/Session/SessionList.tsx` | 会话列表 |
| `SessionItem` | `src/components/Session/SessionItem.tsx` | 单个会话项 |
| `NewSessionButton` | `src/components/Session/NewSessionButton.tsx` | 新建会话按钮 |

#### 4.5.3 工作流组件

| 组件 | 文件路径 | 职责 |
|------|----------|------|
| `StageStepper` | `src/components/Workflow/StageStepper.tsx` | 阶段进度可视化 |
| `StageNode` | `src/components/Workflow/StageNode.tsx` | 单个阶段节点 |
| `WorkflowHeader` | `src/components/Workflow/WorkflowHeader.tsx` | 当前工作流信息 |
| `WorkflowSelector` | `src/components/Workflow/WorkflowSelector.tsx` | 工作流选择下拉框 |
| `WorkflowConfigModal` | `src/components/Workflow/WorkflowConfigModal.tsx` | 工作流配置弹窗 |
| `YamlEditor` | `src/components/Workflow/YamlEditor.tsx` | YAML 编辑器（Monaco） |

#### 4.5.4 监控组件

| 组件 | 文件路径 | 职责 |
|------|----------|------|
| `SubagentStream` | `src/components/Monitor/SubagentStream.tsx` | 子代理实时流 |

### 4.6 文件结构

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

### 4.7 关键组件规格

#### 4.7.1 StageStepper

```tsx
interface StageStepperProps {
  stages: StageDefinition[];
  currentStageId: string | null;
  completedStages: string[];
}

// 视觉规格：
// - 垂直布局，连接线连接各节点
// - Pending: 灰色圆点 (text-slate-500)
// - Active: 蓝色脉冲动画 (text-blue-400 animate-pulse)
// - Completed: 绿色 + 勾选图标 (text-emerald-400)
// - Error: 红色 + X 图标 (text-rose-400)
```

#### 4.7.2 WorkflowConfigModal

```tsx
interface WorkflowConfigModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelect: (workflowId: string) => void;
}

// 功能：
// - 工作流模板列表
// - YAML 预览/编辑（Monaco Editor）
// - 实时 Schema 验证
// - 克隆/创建按钮
```

### 4.8 响应式设计

| 断点 | 宽度 | 布局 |
|------|------|------|
| Desktop | > 1280px | 三栏完整显示 |
| Laptop | 1024-1280px | 三栏，侧边栏仅图标 |
| Tablet | 768-1024px | 两栏，AgentMonitor 变为抽屉 |
| Mobile | < 768px | 单栏，汉堡菜单 |

### 4.9 主题扩展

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
      // 阶段状态颜色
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

### 4.10 新增依赖

```json
{
  "@monaco-editor/react": "^4.6.0",
  "yaml": "^2.3.4"
}
```

---

## 5. 数据库模型扩展

### 5.1 新增表

```sql
-- 工作流定义表
CREATE TABLE workflow_definitions (
    id UUID PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    version VARCHAR(20) NOT NULL,
    config JSONB NOT NULL,  -- 完整的工作流配置
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- 工作流阶段表（可选，用于更细粒度管理）
CREATE TABLE workflow_stages (
    id UUID PRIMARY KEY,
    workflow_id UUID REFERENCES workflow_definitions(id),
    stage_id VARCHAR(50) NOT NULL,
    name VARCHAR(100) NOT NULL,
    stage_type VARCHAR(20) NOT NULL,  -- parallel/sequential
    agent_type VARCHAR(50) NOT NULL,
    depends_on JSONB,  -- 依赖的阶段ID列表
    config JSONB,
    sort_order INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 执行历史表（用于分析和调试）
CREATE TABLE workflow_executions (
    id UUID PRIMARY KEY,
    session_id UUID NOT NULL,
    workflow_id UUID REFERENCES workflow_definitions(id),
    status VARCHAR(20) NOT NULL,
    started_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP,
    execution_log JSONB
);
```

---

## 6. API 接口设计

### 6.1 工作流管理 API

```
GET    /api/workflows              # 列出所有工作流
GET    /api/workflows/{id}         # 获取工作流详情
POST   /api/workflows              # 创建工作流
PUT    /api/workflows/{id}         # 更新工作流
DELETE /api/workflows/{id}         # 删除工作流
POST   /api/workflows/{id}/clone   # 克隆工作流
```

### 6.2 工作流执行 API

```
POST   /api/sessions               # 创建会话（指定 workflow_id）
       Body: { workflow_id: string, message?: string }

GET    /api/sessions/{id}/status   # 获取执行状态
POST   /api/sessions/{id}/pause    # 暂停执行
POST   /api/sessions/{id}/resume   # 恢复执行
POST   /api/sessions/{id}/cancel   # 取消执行
```

### 6.3 WebSocket 事件扩展

```typescript
// 新增事件类型
interface WorkflowStartEvent extends SSEEvent {
  event_type: "workflow_start";
  workflow_id: string;
  workflow_name: string;
  stages: string[];  // 阶段列表
}

interface StageStartEvent extends SSEEvent {
  event_type: "stage_start";
  stage_id: string;
  stage_name: string;
  expected_agents: number;  // 预期子代理数量
}

interface StageCompleteEvent extends SSEEvent {
  event_type: "stage_complete";
  stage_id: string;
  success: boolean;
  duration_ms: number;
}
```

---

## 7. 工作流动态切换

### 7.1 功能概述

支持用户在会话进行中动态切换工作流，例如从 "Research Workflow" 切换到 "Fact Check Workflow"。

### 7.2 切换模式

| 模式 | 行为 | 适用场景 |
|------|------|----------|
| `abort` | 立即终止当前执行，丢弃进行中的任务 | 用户明确放弃当前任务 |
| `complete_stage` | 等待当前阶段完成后切换 | 保留阶段性成果 |
| `force` | 强制切换，保留已完成的 artifacts | 需要保留已生成文件 |

### 7.3 后端实现

#### 7.3.1 WorkflowEngine 扩展

```python
# backend/agent/workflow/engine.py
class WorkflowEngine:
    async def switch_workflow(
        self,
        session_id: str,
        new_workflow_id: str,
        mode: Literal["abort", "complete_stage", "force"] = "abort"
    ) -> SwitchResult:
        """
        动态切换工作流

        Args:
            session_id: 会话ID
            new_workflow_id: 新工作流ID
            mode: 切换模式
                - "abort": 立即中止当前执行
                - "complete_stage": 等待当前阶段完成后切换
                - "force": 强制切换，保留已完成的 artifacts
        """
        # 1. 获取当前执行状态
        current_state = await self.session_manager.get_session(session_id)
        old_workflow_id = current_state.workflow_id

        # 2. 根据模式处理切换
        preserved_artifacts = []
        if mode == "abort":
            await self._abort_active_subagents(session_id)
        elif mode == "complete_stage":
            await self._wait_for_stage_completion(session_id)
            preserved_artifacts = current_state.artifacts
        elif mode == "force":
            await self._abort_active_subagents(session_id)
            preserved_artifacts = current_state.artifacts

        # 3. 加载新工作流
        new_workflow = self.workflow_registry.get_workflow(new_workflow_id)
        if not new_workflow:
            raise WorkflowNotFoundError(new_workflow_id)

        # 4. 重置会话状态
        await self.session_manager.reset_workflow(
            session_id,
            new_workflow_id,
            preserve_artifacts=(mode in ["complete_stage", "force"])
        )

        # 5. 发送切换事件
        await self.hooks.publish_workflow_switch(
            old_workflow_id=old_workflow_id,
            new_workflow_id=new_workflow_id,
            new_stages=[s.id for s in new_workflow.stages],
            preserved_artifacts=preserved_artifacts
        )

        return SwitchResult(
            success=True,
            previous_workflow=old_workflow_id,
            new_workflow=new_workflow,
            preserved_artifacts=preserved_artifacts
        )

    async def _abort_active_subagents(self, session_id: str):
        """中止所有活跃的子代理"""
        session = await self.session_manager.get_session(session_id)
        for subagent_id in session.active_subagents:
            await self.hooks.publish_subagent_abort(subagent_id)
        await self.session_manager.clear_active_subagents(session_id)

    async def _wait_for_stage_completion(self, session_id: str):
        """等待当前阶段完成"""
        session = await self.session_manager.get_session(session_id)
        if session.current_stage_id:
            await self.session_manager.mark_switch_pending(session_id)
            # 等待 stage_complete 事件触发后继续
```

#### 7.3.2 SessionManager 扩展（完整设计）

```python
# backend/core/session_manager.py
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Any
from datetime import datetime
import asyncio


class SessionStatus(Enum):
    """会话状态枚举"""
    IDLE = "idle"                 # 空闲，等待用户输入
    RUNNING = "running"           # 工作流执行中
    PAUSED = "paused"             # 执行暂停
    SWITCHING = "switching"       # 工作流切换中
    CANCELLING = "cancelling"     # 取消中
    COMPLETED = "completed"       # 执行完成
    ERROR = "error"               # 执行错误


@dataclass
class Session:
    """
    会话数据模型 - 扩展以支持工作流状态

    新增字段:
    - workflow_id: 当前绑定的工作流ID
    - current_stage_id: 当前执行的阶段ID
    - completed_stages: 已完成的阶段列表
    - switch_pending: 是否有待处理的切换请求
    - switch_target: 切换目标工作流ID
    - switch_mode: 切换模式
    """
    id: str
    status: SessionStatus = SessionStatus.IDLE
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    # 工作流相关
    workflow_id: Optional[str] = None
    current_stage_id: Optional[str] = None
    completed_stages: List[str] = field(default_factory=list)

    # 子代理跟踪
    active_subagents: Dict[str, str] = field(default_factory=dict)  # id -> stage_id
    completed_subagents: Set[str] = field(default_factory=set)

    # Artifacts
    artifacts: List[str] = field(default_factory=list)

    # 切换状态
    switch_pending: bool = False
    switch_target: Optional[str] = None
    switch_mode: Optional[str] = None

    # 执行上下文
    execution_context: Dict[str, Any] = field(default_factory=dict)


class SessionManager:
    """
    会话管理器 - 支持工作流生命周期管理

    状态转换规则:
    - IDLE -> RUNNING: 开始执行工作流
    - RUNNING -> PAUSED: 暂停执行
    - RUNNING -> SWITCHING: 开始切换工作流
    - RUNNING -> CANCELLING: 开始取消执行
    - RUNNING -> COMPLETED: 工作流执行完成
    - RUNNING -> ERROR: 执行出错
    - PAUSED -> RUNNING: 恢复执行
    - PAUSED -> CANCELLING: 取消暂停的执行
    - SWITCHING -> IDLE: 切换完成
    - CANCELLING -> IDLE: 取消完成
    """

    def __init__(self):
        self._sessions: Dict[str, Session] = {}
        self._lock = asyncio.Lock()
        self._switch_events: Dict[str, asyncio.Event] = {}  # session_id -> Event

    # ==================== 基础操作 ====================

    async def create_session(
        self,
        session_id: str,
        workflow_id: Optional[str] = None
    ) -> Session:
        """创建新会话"""
        async with self._lock:
            if session_id in self._sessions:
                raise ValueError(f"Session {session_id} already exists")

            session = Session(
                id=session_id,
                workflow_id=workflow_id
            )
            self._sessions[session_id] = session
            return session

    async def get_session(self, session_id: str) -> Session:
        """获取会话"""
        async with self._lock:
            if session_id not in self._sessions:
                raise ValueError(f"Session {session_id} not found")
            return self._sessions[session_id]

    async def update_status(
        self,
        session_id: str,
        status: SessionStatus
    ) -> Session:
        """更新会话状态"""
        async with self._lock:
            session = self._sessions[session_id]
            old_status = session.status

            # 验证状态转换
            if not self._is_valid_transition(old_status, status):
                raise ValueError(
                    f"Invalid status transition: {old_status} -> {status}"
                )

            session.status = status
            session.updated_at = datetime.now().isoformat()
            return session

    def _is_valid_transition(
        self,
        from_status: SessionStatus,
        to_status: SessionStatus
    ) -> bool:
        """验证状态转换是否有效"""
        valid_transitions = {
            SessionStatus.IDLE: {
                SessionStatus.RUNNING
            },
            SessionStatus.RUNNING: {
                SessionStatus.PAUSED,
                SessionStatus.SWITCHING,
                SessionStatus.CANCELLING,
                SessionStatus.COMPLETED,
                SessionStatus.ERROR
            },
            SessionStatus.PAUSED: {
                SessionStatus.RUNNING,
                SessionStatus.CANCELLING
            },
            SessionStatus.SWITCHING: {
                SessionStatus.IDLE,
                SessionStatus.ERROR
            },
            SessionStatus.CANCELLING: {
                SessionStatus.IDLE,
                SessionStatus.ERROR
            },
            SessionStatus.COMPLETED: {
                SessionStatus.IDLE  # 允许重新开始
            },
            SessionStatus.ERROR: {
                SessionStatus.IDLE  # 允许重试
            }
        }

        return to_status in valid_transitions.get(from_status, set())

    # ==================== 工作流操作 ====================

    async def bind_workflow(
        self,
        session_id: str,
        workflow_id: str
    ) -> Session:
        """绑定工作流到会话"""
        async with self._lock:
            session = self._sessions[session_id]
            session.workflow_id = workflow_id
            session.updated_at = datetime.now().isoformat()
            return session

    async def update_stage(
        self,
        session_id: str,
        stage_id: str
    ) -> Session:
        """更新当前阶段"""
        async with self._lock:
            session = self._sessions[session_id]
            session.current_stage_id = stage_id
            session.updated_at = datetime.now().isoformat()
            return session

    async def complete_stage(
        self,
        session_id: str,
        stage_id: str
    ) -> Session:
        """标记阶段完成"""
        async with self._lock:
            session = self._sessions[session_id]

            if stage_id not in session.completed_stages:
                session.completed_stages.append(stage_id)

            # 检查是否有待处理的切换
            if session.switch_pending and stage_id == session.current_stage_id:
                # 触发切换事件
                if session_id in self._switch_events:
                    self._switch_events[session_id].set()

            session.current_stage_id = None
            session.updated_at = datetime.now().isoformat()
            return session

    # ==================== 切换操作 ====================

    async def reset_workflow(
        self,
        session_id: str,
        new_workflow_id: str,
        preserve_artifacts: bool = False
    ) -> Session:
        """
        重置会话的工作流绑定

        Args:
            session_id: 会话ID
            new_workflow_id: 新工作流ID
            preserve_artifacts: 是否保留已生成的artifacts
        """
        async with self._lock:
            session = self._sessions[session_id]

            # 重置工作流相关状态
            session.workflow_id = new_workflow_id
            session.current_stage_id = None
            session.completed_stages = []
            session.active_subagents = {}
            session.completed_subagents = set()

            # 重置切换状态
            session.switch_pending = False
            session.switch_target = None
            session.switch_mode = None

            # 根据配置处理 artifacts
            if not preserve_artifacts:
                session.artifacts = []

            # 重置状态为 IDLE
            session.status = SessionStatus.IDLE
            session.updated_at = datetime.now().isoformat()

            return session

    async def mark_switch_pending(
        self,
        session_id: str,
        target_workflow_id: str,
        mode: str
    ) -> Session:
        """
        标记会话正在等待切换

        创建一个 Event 用于等待当前阶段完成
        """
        async with self._lock:
            session = self._sessions[session_id]
            session.switch_pending = True
            session.switch_target = target_workflow_id
            session.switch_mode = mode
            session.status = SessionStatus.SWITCHING
            session.updated_at = datetime.now().isoformat()

            # 创建等待事件
            self._switch_events[session_id] = asyncio.Event()

            return session

    async def wait_for_stage_completion(
        self,
        session_id: str,
        timeout: float = 30.0
    ) -> bool:
        """
        等待当前阶段完成

        Args:
            session_id: 会话ID
            timeout: 超时时间（秒）

        Returns:
            True 如果阶段完成，False 如果超时
        """
        event = self._switch_events.get(session_id)
        if not event:
            return True  # 没有待处理的切换

        try:
            await asyncio.wait_for(event.wait(), timeout=timeout)
            return True
        except asyncio.TimeoutError:
            return False
        finally:
            # 清理事件
            if session_id in self._switch_events:
                del self._switch_events[session_id]

    # ==================== 子代理操作 ====================

    async def add_subagent(
        self,
        session_id: str,
        subagent_id: str,
        stage_id: str
    ) -> Session:
        """添加活跃子代理"""
        async with self._lock:
            session = self._sessions[session_id]
            session.active_subagents[subagent_id] = stage_id
            session.updated_at = datetime.now().isoformat()
            return session

    async def complete_subagent(
        self,
        session_id: str,
        subagent_id: str
    ) -> Session:
        """标记子代理完成"""
        async with self._lock:
            session = self._sessions[session_id]

            if subagent_id in session.active_subagents:
                del session.active_subagents[subagent_id]
                session.completed_subagents.add(subagent_id)

            session.updated_at = datetime.now().isoformat()
            return session

    async def clear_active_subagents(
        self,
        session_id: str
    ) -> Session:
        """清除所有活跃子代理"""
        async with self._lock:
            session = self._sessions[session_id]
            session.active_subagents = {}
            session.updated_at = datetime.now().isoformat()
            return session

    # ==================== Artifacts 操作 ====================

    async def add_artifact(
        self,
        session_id: str,
        artifact_path: str
    ) -> Session:
        """添加 artifact"""
        async with self._lock:
            session = self._sessions[session_id]

            if artifact_path not in session.artifacts:
                session.artifacts.append(artifact_path)

            session.updated_at = datetime.now().isoformat()
            return session

    async def get_artifacts(
        self,
        session_id: str
    ) -> List[str]:
        """获取会话的所有 artifacts"""
        async with self._lock:
            return self._sessions[session_id].artifacts.copy()
```

#### 7.3.3 API 端点

```python
# backend/api/routes/sessions.py
@router.post("/sessions/{session_id}/switch-workflow")
async def switch_workflow(
    session_id: str,
    request: WorkflowSwitchRequest,
    agent_manager: AgentManager = Depends(get_agent_manager)
) -> WorkflowSwitchResponse:
    """
    切换会话的工作流

    Request Body:
        workflow_id: 目标工作流ID
        mode: 切换模式 (abort | complete_stage | force)
    """
    result = await agent_manager.switch_workflow(
        session_id=session_id,
        new_workflow_id=request.workflow_id,
        mode=request.mode
    )

    return WorkflowSwitchResponse(
        success=result.success,
        previous_workflow=result.previous_workflow,
        new_workflow=result.new_workflow.id,
        preserved_artifacts=result.preserved_artifacts
    )

# Request/Response 模型
class WorkflowSwitchRequest(BaseModel):
    workflow_id: str
    mode: Literal["abort", "complete_stage", "force"] = "abort"

class WorkflowSwitchResponse(BaseModel):
    success: bool
    previous_workflow: str
    new_workflow: str
    preserved_artifacts: List[str] = []
```

#### 7.3.4 新增事件模型

```python
# backend/models/events.py
class WorkflowSwitchEvent(SSEEvent):
    """工作流切换事件"""
    event_type: Literal["workflow_switch"] = "workflow_switch"
    previous_workflow_id: str
    new_workflow_id: str
    new_stages: List[str]
    preserved_artifacts: List[str] = []

class WorkflowAbortEvent(SSEEvent):
    """工作流中止事件"""
    event_type: Literal["workflow_abort"] = "workflow_abort"
    workflow_id: str
    reason: str
    aborted_subagents: List[str] = []

class SubagentAbortEvent(SSEEvent):
    """子代理中止事件"""
    event_type: Literal["subagent_abort"] = "subagent_abort"
    subagent_id: str
    reason: str = "workflow_switch"
```

### 7.4 前端实现

#### 7.4.1 WorkflowSwitchModal 组件

```tsx
// frontend/src/components/Workflow/WorkflowSwitchModal.tsx
interface WorkflowSwitchModalProps {
  isOpen: boolean;
  onClose: () => void;
  currentWorkflowId: string;
  sessionId: string;
}

type SwitchMode = 'abort' | 'complete_stage' | 'force';

export const WorkflowSwitchModal: React.FC<WorkflowSwitchModalProps> = ({
  isOpen,
  onClose,
  currentWorkflowId,
  sessionId,
}) => {
  const [selectedWorkflow, setSelectedWorkflow] = useState<string | null>(null);
  const [switchMode, setSwitchMode] = useState<SwitchMode>('abort');
  const [isLoading, setIsLoading] = useState(false);

  const { definitions } = useWorkflowStore();
  const { switchWorkflow } = useAgentStore();

  const availableWorkflows = Object.values(definitions).filter(
    (w) => w.id !== currentWorkflowId
  );

  const handleSwitch = async () => {
    if (!selectedWorkflow) return;

    setIsLoading(true);
    try {
      await switchWorkflow(sessionId, selectedWorkflow, switchMode);
      onClose();
    } catch (error) {
      console.error('Workflow switch failed:', error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose}>
      <div className="p-6 space-y-6">
        <h2 className="text-lg font-semibold text-white flex items-center gap-2">
          <AlertTriangle className="w-5 h-5 text-amber-400" />
          切换工作流
        </h2>

        {/* 工作流选择 */}
        <div className="space-y-2">
          <label className="text-sm text-slate-400">选择新工作流</label>
          <div className="space-y-2">
            {availableWorkflows.map((workflow) => (
              <label
                key={workflow.id}
                className={cn(
                  "flex items-center gap-3 p-3 rounded-lg border cursor-pointer",
                  selectedWorkflow === workflow.id
                    ? "border-blue-500 bg-blue-500/10"
                    : "border-slate-700 hover:border-slate-600"
                )}
              >
                <input
                  type="radio"
                  name="workflow"
                  value={workflow.id}
                  checked={selectedWorkflow === workflow.id}
                  onChange={() => setSelectedWorkflow(workflow.id)}
                  className="sr-only"
                />
                <div className={cn(
                  "w-4 h-4 rounded-full border-2",
                  selectedWorkflow === workflow.id
                    ? "border-blue-500 bg-blue-500"
                    : "border-slate-500"
                )} />
                <div>
                  <div className="font-medium text-white">{workflow.name}</div>
                  <div className="text-sm text-slate-400">{workflow.description}</div>
                </div>
              </label>
            ))}
          </div>
        </div>

        {/* 切换模式选择 */}
        <div className="space-y-2">
          <label className="text-sm text-slate-400">切换模式</label>
          <div className="space-y-2">
            <SwitchModeOption
              mode="abort"
              selected={switchMode}
              onSelect={setSwitchMode}
              label="立即中止"
              description="丢弃进行中的任务，立即切换"
              icon={<XCircle className="w-4 h-4 text-rose-400" />}
            />
            <SwitchModeOption
              mode="complete_stage"
              selected={switchMode}
              onSelect={setSwitchMode}
              label="完成当前阶段后切换"
              description="等待当前阶段完成，保留阶段性成果"
              icon={<Clock className="w-4 h-4 text-amber-400" />}
            />
            <SwitchModeOption
              mode="force"
              selected={switchMode}
              onSelect={setSwitchMode}
              label="强制切换（保留文件）"
              description="立即切换，但保留已生成的文件"
              icon={<FileCheck className="w-4 h-4 text-emerald-400" />}
            />
          </div>
        </div>

        {/* 操作按钮 */}
        <div className="flex justify-end gap-3 pt-4 border-t border-slate-700">
          <button
            onClick={onClose}
            className="px-4 py-2 text-slate-400 hover:text-white"
          >
            取消
          </button>
          <button
            onClick={handleSwitch}
            disabled={!selectedWorkflow || isLoading}
            className={cn(
              "px-4 py-2 rounded-lg font-medium",
              selectedWorkflow && !isLoading
                ? "bg-blue-600 text-white hover:bg-blue-500"
                : "bg-slate-700 text-slate-500 cursor-not-allowed"
            )}
          >
            {isLoading ? "切换中..." : "确认切换"}
          </button>
        </div>
      </div>
    </Modal>
  );
};
```

#### 7.4.2 WorkflowHeader 扩展

```tsx
// frontend/src/components/Workflow/WorkflowHeader.tsx
export const WorkflowHeader: React.FC<WorkflowHeaderProps> = ({
  workflowId,
  sessionId,
  status,
}) => {
  const [showSwitchModal, setShowSwitchModal] = useState(false);
  const workflow = useWorkflowStore((s) => s.definitions[workflowId]);

  return (
    <div className="flex items-center justify-between px-4 py-2 border-b border-slate-700">
      <div className="flex items-center gap-3">
        <Workflow className="w-5 h-5 text-slate-400" />
        <span className="font-medium text-white">{workflow?.name}</span>
        <StatusBadge status={status} />
      </div>

      {/* 切换按钮 - 仅在 idle 或 running 状态显示 */}
      {(status === 'idle' || status === 'running') && (
        <button
          onClick={() => setShowSwitchModal(true)}
          className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-slate-400
                     hover:text-white hover:bg-slate-700 rounded-lg transition-colors"
        >
          <RefreshCw className="w-4 h-4" />
          切换工作流
        </button>
      )}

      <WorkflowSwitchModal
        isOpen={showSwitchModal}
        onClose={() => setShowSwitchModal(false)}
        currentWorkflowId={workflowId}
        sessionId={sessionId}
      />
    </div>
  );
};
```

#### 7.4.3 agentStore 扩展

```typescript
// frontend/src/stores/agentStore.ts
interface AgentStore {
  // ... 现有状态和 actions

  // 工作流切换
  switchWorkflow: (
    sessionId: string,
    newWorkflowId: string,
    mode: 'abort' | 'complete_stage' | 'force'
  ) => Promise<void>;

  // 处理切换事件
  handleWorkflowSwitch: (event: WorkflowSwitchEvent) => void;
  handleWorkflowAbort: (event: WorkflowAbortEvent) => void;
}

// 实现
export const useAgentStore = create<AgentStore>((set, get) => ({
  // ... 现有实现

  switchWorkflow: async (sessionId, newWorkflowId, mode) => {
    // 1. 设置切换中状态
    set((state) => ({
      sessions: {
        ...state.sessions,
        [sessionId]: {
          ...state.sessions[sessionId],
          status: 'switching',
        },
      },
    }));

    // 2. 调用 API
    const response = await fetch(`/api/sessions/${sessionId}/switch-workflow`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ workflow_id: newWorkflowId, mode }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Workflow switch failed');
    }

    // 3. 后续状态更新由 WebSocket 事件处理
  },

  handleWorkflowSwitch: (event) => {
    set((state) => ({
      sessions: {
        ...state.sessions,
        [event.session_id]: {
          ...state.sessions[event.session_id],
          workflowId: event.new_workflow_id,
          status: 'idle',
          currentStageId: null,
          completedStages: [],
          activeSubagents: [],
          // 保留或清除 artifacts
          artifacts: event.preserved_artifacts.length > 0
            ? event.preserved_artifacts
            : [],
        },
      },
    }));
  },

  handleWorkflowAbort: (event) => {
    set((state) => {
      const session = state.sessions[event.session_id];
      if (!session) return state;

      // 移除被中止的子代理
      const remainingSubagents = session.activeSubagents.filter(
        (id) => !event.aborted_subagents.includes(id)
      );

      return {
        sessions: {
          ...state.sessions,
          [event.session_id]: {
            ...session,
            activeSubagents: remainingSubagents,
          },
        },
      };
    });
  },
}));
```

#### 7.4.4 WebSocket 事件处理

```typescript
// frontend/src/hooks/useWebSocket.ts
const handleEvent = (event: SSEEvent) => {
  const { session_id, event_type } = event;
  const store = useAgentStore.getState();

  switch (event_type) {
    // ... 现有事件处理

    case 'workflow_switch':
      store.handleWorkflowSwitch(event as WorkflowSwitchEvent);
      // 添加系统消息
      useChatStore.getState().addMessage(session_id, {
        role: 'system',
        content: `工作流已切换: ${event.previous_workflow_id} → ${event.new_workflow_id}`,
        type: 'workflow_switch',
      });
      break;

    case 'workflow_abort':
      store.handleWorkflowAbort(event as WorkflowAbortEvent);
      useChatStore.getState().addMessage(session_id, {
        role: 'system',
        content: `工作流已中止: ${event.reason}`,
        type: 'workflow_abort',
      });
      break;

    case 'subagent_abort':
      // 更新子代理状态为 aborted
      set((state) => ({
        subagents: {
          ...state.subagents,
          [event.subagent_id]: {
            ...state.subagents[event.subagent_id],
            status: 'aborted',
          },
        },
      }));
      break;
  }
};
```

### 7.5 用户交互流程

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           工作流切换交互流程                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  1. 用户点击 WorkflowHeader 的"切换工作流"按钮                               │
│                     │                                                       │
│                     ▼                                                       │
│  2. 显示 WorkflowSwitchModal                                               │
│     ┌───────────────────────────────────────┐                              │
│     │ ⚠️ 切换工作流                          │                              │
│     │                                       │                              │
│     │ 选择新工作流:                          │                              │
│     │ ○ Fact Check Workflow                 │                              │
│     │ ● Competitive Analysis                │                              │
│     │ ○ Literature Review                   │                              │
│     │                                       │                              │
│     │ 切换模式:                              │                              │
│     │ ● 立即中止                            │                              │
│     │ ○ 完成当前阶段后切换                   │                              │
│     │ ○ 强制切换（保留文件）                 │                              │
│     │                                       │                              │
│     │ [取消]                    [确认切换]   │                              │
│     └───────────────────────────────────────┘                              │
│                     │                                                       │
│                     ▼                                                       │
│  3. 调用 POST /api/sessions/{id}/switch-workflow                           │
│                     │                                                       │
│                     ▼                                                       │
│  4. 后端处理:                                                               │
│     - abort 模式: 立即中止活跃子代理                                         │
│     - complete_stage: 等待当前阶段完成                                       │
│     - force: 中止子代理但保留 artifacts                                     │
│                     │                                                       │
│                     ▼                                                       │
│  5. 发送 WebSocket 事件:                                                    │
│     - workflow_abort (如果有中止)                                           │
│     - subagent_abort (每个被中止的子代理)                                    │
│     - workflow_switch (切换完成)                                            │
│                     │                                                       │
│                     ▼                                                       │
│  6. 前端更新:                                                               │
│     - 更新 session.workflowId                                              │
│     - 重置 currentStageId, completedStages                                 │
│     - 更新 StageStepper 显示新工作流阶段                                     │
│     - 添加系统消息到聊天区域                                                 │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 7.6 错误处理

| 场景 | 处理策略 |
|------|----------|
| 目标工作流不存在 | 返回 404，前端提示 "工作流不存在" |
| 切换请求超时 | 前端显示超时提示，允许重试 |
| complete_stage 模式下阶段无法完成 | 设置超时（30s），超时后自动降级为 abort |
| 网络中断 | 前端恢复后重新获取会话状态 |

---

## 8. 迁移计划

### Phase 1: 基础设施准备（Week 1）

**后端**:
1. 创建 `workflow/` 模块目录结构
2. 实现 `WorkflowRegistry` 基础框架
3. 定义 `WorkflowDefinition` 数据模型
4. 创建数据库迁移脚本

### Phase 2: 后端重构（Week 2）

1. 实现从 YAML 加载工作流定义
2. 重构 `AgentManager` 移除硬编码配置
3. 实现 `WorkflowEngine` 基础执行逻辑
4. 修改 `RealtimeHooks` 支持动态类型映射

### Phase 3: 前端状态管理重构（Week 3）

**目标**: 将单例 Store 改为多会话 Store

**任务**:
1. 重构 `agentStore.ts` - 添加 `sessions` 字典结构
2. 修改 `chatStore.ts` - 添加 `messagesBySession` 结构
3. 新增 `workflowStore.ts` - 工作流定义管理
4. 重构 `useWebSocket.ts` - 基于 session_id 事件路由

### Phase 4: 前端布局重构（Week 4）

**目标**: 实现三栏 Mission Control 布局

**任务**:
1. 新增 `MissionControlLayout.tsx`
2. 新增 `SessionSidebar.tsx` + `SessionList.tsx`
3. 新增 `AgentMonitor.tsx`
4. 重构 `App.tsx` 使用新布局
5. 迁移现有 `ChatContainer` 到中间区域

### Phase 5: 工作流可视化（Week 5）

**目标**: 实现阶段进度和子代理可视化

**任务**:
1. 新增 `StageStepper.tsx` + `StageNode.tsx`
2. 新增 `WorkflowHeader.tsx`
3. 新增 `SubagentStream.tsx`
4. 修改 `SubagentCard.tsx` - 动态图标/颜色映射

### Phase 6: 工作流配置（Week 6）

**目标**: 实现工作流选择和 YAML 编辑

**任务**:
1. 新增 `WorkflowSelector.tsx`
2. 新增 `WorkflowConfigModal.tsx`
3. 新增 `YamlEditor.tsx`（集成 Monaco Editor）
4. 实现工作流 CRUD API 调用

---

## 8. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 向后兼容性 | 现有 API 调用失败 | 保留默认工作流，无需指定 workflow_id 时使用默认值 |
| 性能影响 | 动态加载增加延迟 | 使用缓存，预加载常用工作流 |
| 配置复杂度 | 用户难以创建工作流 | 提供模板和可视化编辑器 |
| 状态一致性 | 多会话状态混乱 | 严格的 session_id 路由，清晰的状态隔离 |

---

## 9. 验收标准

### 9.1 功能验收

- [ ] 可以通过配置文件定义新工作流
- [ ] 系统可以同时运行多个不同工作流
- [ ] 前端可以展示不同工作流的执行进度
- [ ] 新增子代理类型无需修改框架代码
- [ ] 可以创建多个独立会话
- [ ] 会话间状态完全隔离
- [ ] 阶段进度实时可视化
- [ ] YAML 编辑器正常工作

### 9.2 非功能验收

- [ ] 工作流切换延迟 < 100ms
- [ ] 向后兼容现有 API
- [ ] 单元测试覆盖率 > 80%
- [ ] 响应式布局（桌面/平板/移动端）
- [ ] 文档完整性

---

## 10. 参考资源

- 现有架构文档: `docs/multi-agent-architecture.md`
- Hook 分析文档: `docs/multi-agent-hook-analysis.md`
- 现有代理配置: `backend/agent/research_agent.py`
- 现有事件模型: `backend/models/events.py`
- 前端重构计划: `.claude/plan/frontend-workflow-refactor.md`

---

*Generated by CCG Multi-Model Collaboration*
*Codex Session: 019bef2e-8470-7111-9cff-2efd632e620e*
*Gemini Session: bd7ccb89-0997-4106-86cc-90cb0b3e244f*
*Updated: 2026-01-24*
