"""Workflow execution engine with DAG scheduling and state machine."""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Set, Any, TYPE_CHECKING

from claude_agent_sdk import AgentDefinition

from backend.agent.workflow.models import (
    WorkflowDefinition,
    StageDefinition,
    StageStatus,
    ExecutionStatus,
    StageState,
    StageDag,
    ExecutionResult,
)
from backend.agent.workflow.exceptions import (
    WorkflowValidationError,
    WorkflowExecutionError,
)

if TYPE_CHECKING:
    from backend.agent.hooks.realtime_hooks import RealtimeHooks
    from backend.core.session_manager import SessionManager

logger = logging.getLogger(__name__)


class WorkflowEngine:
    """
    Workflow execution engine - parses and executes workflows.

    State machine design:
    - Supports DAG topological sort execution
    - Circular dependency detection
    - Stage-level failure policies (retry/skip/abort)
    - Cancellation propagation mechanism
    - Timeout control
    """

    # Configuration constants
    DEFAULT_STAGE_TIMEOUT = 600  # Stage default timeout 10 minutes
    DEFAULT_RETRY_COUNT = 2      # Default retry count
    CANCEL_TIMEOUT = 30          # Cancel operation timeout

    def __init__(
        self,
        workflow: WorkflowDefinition,
        hooks: "RealtimeHooks",
        session_id: str,
        session_manager: "SessionManager",
    ):
        self.workflow = workflow
        self.hooks = hooks
        self.session_id = session_id
        self.session_manager = session_manager

        # Execution state
        self._status: ExecutionStatus = ExecutionStatus.IDLE
        self._stage_states: Dict[str, StageState] = {}
        self._cancel_event: asyncio.Event = asyncio.Event()
        self._active_tasks: Dict[str, asyncio.Task] = {}
        self._lock = asyncio.Lock()

    @property
    def status(self) -> ExecutionStatus:
        """Get current execution status."""
        return self._status

    @property
    def stage_states(self) -> Dict[str, StageState]:
        """Get current stage states."""
        return self._stage_states.copy()

    # ==================== DAG Construction & Validation ====================

    def _build_stage_dag(self) -> StageDag:
        """
        Build stage dependency graph.

        Returns:
            StageDag: DAG containing adjacency list and in-degree info

        Raises:
            WorkflowValidationError: If circular dependency or invalid reference detected
        """
        stages = {s.id: s for s in self.workflow.stages}
        adjacency: Dict[str, List[str]] = {s_id: [] for s_id in stages}
        reverse_adjacency: Dict[str, List[str]] = {s_id: [] for s_id in stages}
        in_degree: Dict[str, int] = {s_id: 0 for s_id in stages}

        # Build adjacency list
        for stage in self.workflow.stages:
            for dep_id in stage.depends_on or []:
                if dep_id not in stages:
                    raise WorkflowValidationError(
                        f"Stage '{stage.id}' depends on unknown stage '{dep_id}'"
                    )
                adjacency[dep_id].append(stage.id)
                reverse_adjacency[stage.id].append(dep_id)
                in_degree[stage.id] += 1

        # Circular dependency detection (Kahn's Algorithm)
        self._detect_cycles(stages, in_degree.copy())

        return StageDag(
            stages=stages,
            adjacency=adjacency,
            reverse_adjacency=reverse_adjacency,
            in_degree=in_degree
        )

    def _detect_cycles(self, stages: Dict, in_degree: Dict[str, int]):
        """
        Use Kahn's algorithm to detect circular dependencies.

        Raises:
            WorkflowValidationError: If circular dependency exists
        """
        queue = [s_id for s_id, deg in in_degree.items() if deg == 0]
        visited_count = 0

        while queue:
            current = queue.pop(0)
            visited_count += 1

            for stage in self.workflow.stages:
                if current in (stage.depends_on or []):
                    in_degree[stage.id] -= 1
                    if in_degree[stage.id] == 0:
                        queue.append(stage.id)

        if visited_count != len(stages):
            # Find nodes in cycle
            cycle_nodes = [s_id for s_id, deg in in_degree.items() if deg > 0]
            raise WorkflowValidationError(
                f"Circular dependency detected involving stages: {cycle_nodes}"
            )

    # ==================== Execution State Machine ====================

    async def execute(self, user_message: str) -> ExecutionResult:
        """
        Execute workflow.

        State transition: IDLE -> RUNNING -> COMPLETED/FAILED/CANCELLED
        """
        async with self._lock:
            if self._status != ExecutionStatus.IDLE:
                raise WorkflowExecutionError(
                    f"Cannot start execution in state: {self._status}"
                )
            self._status = ExecutionStatus.RUNNING

        try:
            # 1. Build and validate DAG
            dag = self._build_stage_dag()

            # 2. Handle empty DAG
            if not dag.stages:
                return ExecutionResult(
                    success=True,
                    message="Empty workflow - nothing to execute",
                    stages_completed=0
                )

            # 3. Initialize stage states
            for stage_id in dag.stages:
                self._stage_states[stage_id] = StageState(stage_id=stage_id)

            # 4. Publish workflow start event
            await self._publish_workflow_start()

            # 5. Generate Lead Agent prompt
            lead_prompt = self._generate_lead_prompt()

            # 6. Execute DAG
            result = await self._run_dag(dag, user_message, lead_prompt)

            # 7. Update final status
            async with self._lock:
                self._status = (
                    ExecutionStatus.COMPLETED if result.success
                    else ExecutionStatus.FAILED
                )

            # 8. Publish workflow complete event
            await self._publish_workflow_complete(result)

            return result

        except asyncio.CancelledError:
            async with self._lock:
                self._status = ExecutionStatus.CANCELLED
            raise
        except Exception as e:
            async with self._lock:
                self._status = ExecutionStatus.FAILED
            logger.exception(f"Workflow execution failed: {e}")
            raise

    async def _run_dag(
        self,
        dag: StageDag,
        message: str,
        prompt: str
    ) -> ExecutionResult:
        """
        Execute stages in DAG topological order.

        Execution strategy:
        - Stages with in-degree 0 can execute immediately
        - Update in-degree of dependent stages after completion
        - Support parallel execution of independent stages
        - Failure policy: retry/skip/abort based on config
        """
        in_degree = dag.in_degree.copy()
        completed_stages: List[str] = []
        failed_stages: List[str] = []

        # Initialize ready queue
        ready_queue = asyncio.Queue()
        for stage_id, degree in in_degree.items():
            if degree == 0:
                self._stage_states[stage_id].status = StageStatus.READY
                await ready_queue.put(stage_id)

        # Execution loop
        while True:
            # Check for cancellation
            if self._cancel_event.is_set():
                await self._cancel_remaining_stages(dag)
                break

            # Check if completed
            if len(completed_stages) + len(failed_stages) == len(dag.stages):
                break

            # Get ready stage
            try:
                stage_id = await asyncio.wait_for(
                    ready_queue.get(),
                    timeout=1.0  # Periodically check cancel status
                )
            except asyncio.TimeoutError:
                continue

            # Execute stage
            stage = dag.stages[stage_id]
            success = await self._execute_stage(stage, message, prompt)

            if success:
                completed_stages.append(stage_id)
                self._stage_states[stage_id].status = StageStatus.COMPLETED

                # Update stages that depend on this one
                for dependent_id in dag.adjacency[stage_id]:
                    in_degree[dependent_id] -= 1
                    if in_degree[dependent_id] == 0:
                        self._stage_states[dependent_id].status = StageStatus.READY
                        await ready_queue.put(dependent_id)
            else:
                failed_stages.append(stage_id)

                # Handle based on failure policy
                failure_policy = stage.failure_policy or "abort"
                if failure_policy == "abort":
                    # Mark all dependent stages as SKIPPED
                    await self._skip_dependent_stages(stage_id, dag)
                    break
                elif failure_policy == "skip":
                    # Continue execution, but skip dependent stages
                    await self._skip_dependent_stages(stage_id, dag)
                # retry is handled internally in _execute_stage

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
        Execute a single stage.

        Includes:
        - Timeout control
        - Retry logic
        - Subagent lifecycle management
        """
        state = self._stage_states[stage.id]
        state.status = StageStatus.RUNNING
        state.started_at = datetime.now().isoformat()

        # Publish stage start event
        await self._publish_stage_start(stage)

        max_retries = stage.retry_count or self.DEFAULT_RETRY_COUNT
        timeout = stage.timeout or self.DEFAULT_STAGE_TIMEOUT

        while state.retry_count <= max_retries:
            try:
                # Execute stage with timeout
                await asyncio.wait_for(
                    self._run_stage_agents(stage, message, prompt),
                    timeout=timeout
                )

                state.completed_at = datetime.now().isoformat()

                # Publish stage complete event
                await self._publish_stage_complete(stage, True)

                return True

            except asyncio.TimeoutError:
                state.error = f"Stage timeout after {timeout}s"
                state.retry_count += 1

                if state.retry_count <= max_retries:
                    await self._publish_stage_retry(stage, state.retry_count, "timeout")
                    # Cancel active subagents for this stage
                    await self._abort_stage_subagents(stage.id)

            except Exception as e:
                state.error = str(e)
                state.retry_count += 1
                logger.error(f"Stage {stage.id} failed: {e}")

                if state.retry_count <= max_retries:
                    await self._publish_stage_retry(stage, state.retry_count, str(e))

        # All retries failed
        state.status = StageStatus.FAILED
        state.completed_at = datetime.now().isoformat()

        await self._publish_stage_complete(stage, False, state.error)

        return False

    async def _run_stage_agents(
        self,
        stage: StageDefinition,
        message: str,
        prompt: str
    ):
        """Execute subagents within a stage."""
        if stage.type == "parallel":
            # Parallel execution of multiple subagents
            parallelism = self._parse_parallelism(stage.parallelism)
            tasks = []
            for i in range(parallelism):
                task = asyncio.create_task(
                    self._spawn_subagent(stage, message, prompt, index=i)
                )
                self._active_tasks[f"{stage.id}_{i}"] = task
                tasks.append(task)

            # Wait for all to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Check for failures
            for result in results:
                if isinstance(result, Exception):
                    raise result
        else:
            # Sequential execution
            await self._spawn_subagent(stage, message, prompt, index=0)

    async def _spawn_subagent(
        self,
        stage: StageDefinition,
        message: str,
        prompt: str,
        index: int = 0
    ):
        """Spawn a subagent for the stage."""
        agent_config = self.workflow.get_agent_config(stage.agent_type)
        if not agent_config:
            raise WorkflowExecutionError(
                f"Agent type '{stage.agent_type}' not found in workflow",
                stage_id=stage.id
            )

        # Register subagent with hooks
        subagent_id = await self.hooks.register_subagent_spawn(
            tool_use_id=f"{stage.id}_{index}_{datetime.now().timestamp()}",
            subagent_type=stage.agent_type,
            description=stage.instructions or stage.name,
            prompt=prompt
        )

        # Track in stage state
        state = self._stage_states[stage.id]
        state.active_subagents.add(subagent_id)

        logger.info(f"Spawned subagent {subagent_id} for stage {stage.id}")

        # Note: Actual subagent execution is handled by AgentManager
        # This engine coordinates the workflow, not individual agent execution

    # ==================== Cancellation Mechanism ====================

    async def cancel(self, reason: str = "user_request") -> bool:
        """
        Cancel workflow execution.

        State transition: RUNNING -> CANCELLING -> CANCELLED
        """
        async with self._lock:
            if self._status not in (ExecutionStatus.RUNNING, ExecutionStatus.PAUSED):
                return False
            self._status = ExecutionStatus.CANCELLING

        # Set cancel event
        self._cancel_event.set()

        # Cancel all active tasks
        for task_id, task in self._active_tasks.items():
            if not task.done():
                task.cancel()

        # Wait for tasks to end (with timeout)
        if self._active_tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*self._active_tasks.values(), return_exceptions=True),
                    timeout=self.CANCEL_TIMEOUT
                )
            except asyncio.TimeoutError:
                pass  # Continue after timeout

        # Publish cancel event
        await self._publish_workflow_abort(reason)

        async with self._lock:
            self._status = ExecutionStatus.CANCELLED

        return True

    async def _cancel_remaining_stages(self, dag: StageDag):
        """Cancel all incomplete stages."""
        for stage_id, state in self._stage_states.items():
            if state.status in (StageStatus.PENDING, StageStatus.READY, StageStatus.RUNNING):
                state.status = StageStatus.CANCELLED
                state.completed_at = datetime.now().isoformat()

    async def _abort_stage_subagents(self, stage_id: str):
        """Abort all subagents for a specific stage."""
        state = self._stage_states.get(stage_id)
        if state:
            for subagent_id in state.active_subagents:
                logger.info(f"Aborting subagent {subagent_id} for stage retry")
            state.active_subagents.clear()

    async def _skip_dependent_stages(self, failed_stage_id: str, dag: StageDag):
        """Mark all stages dependent on failed stage as SKIPPED."""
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

    # ==================== Event Publishing ====================

    async def _publish_workflow_start(self):
        """Publish workflow start event."""
        try:
            from backend.models.events import WorkflowStartEvent
            event = WorkflowStartEvent(
                workflow_id=self.workflow.id,
                workflow_name=self.workflow.name,
                stages=[s.id for s in self.workflow.stages]
            )
            await self.hooks.connection_manager.send_event(self.session_id, event)
        except ImportError:
            logger.warning("WorkflowStartEvent not defined, skipping event")

    async def _publish_workflow_complete(self, result: ExecutionResult):
        """Publish workflow complete event."""
        try:
            from backend.models.events import WorkflowCompleteEvent
            event = WorkflowCompleteEvent(
                workflow_id=self.workflow.id,
                success=result.success,
                stages_completed=result.stages_completed,
                stages_failed=result.stages_failed
            )
            await self.hooks.connection_manager.send_event(self.session_id, event)
        except ImportError:
            logger.warning("WorkflowCompleteEvent not defined, skipping event")

    async def _publish_workflow_abort(self, reason: str):
        """Publish workflow abort event."""
        try:
            from backend.models.events import WorkflowAbortEvent
            event = WorkflowAbortEvent(
                workflow_id=self.workflow.id,
                reason=reason,
                aborted_subagents=list(self._get_active_subagent_ids())
            )
            await self.hooks.connection_manager.send_event(self.session_id, event)
        except ImportError:
            logger.warning("WorkflowAbortEvent not defined, skipping event")

    async def _publish_stage_start(self, stage: StageDefinition):
        """Publish stage start event."""
        try:
            from backend.models.events import StageStartEvent
            event = StageStartEvent(
                stage_id=stage.id,
                stage_name=stage.name,
                expected_agents=self._calculate_expected_agents(stage)
            )
            await self.hooks.connection_manager.send_event(self.session_id, event)
        except ImportError:
            logger.warning("StageStartEvent not defined, skipping event")

    async def _publish_stage_complete(self, stage: StageDefinition, success: bool, error: str = None):
        """Publish stage complete event."""
        try:
            from backend.models.events import StageCompleteEvent
            state = self._stage_states[stage.id]
            event = StageCompleteEvent(
                stage_id=stage.id,
                success=success,
                duration_ms=self._calculate_duration(state),
                error=error
            )
            await self.hooks.connection_manager.send_event(self.session_id, event)
        except ImportError:
            logger.warning("StageCompleteEvent not defined, skipping event")

    async def _publish_stage_retry(self, stage: StageDefinition, attempt: int, reason: str):
        """Publish stage retry event."""
        try:
            from backend.models.events import StageRetryEvent
            event = StageRetryEvent(
                stage_id=stage.id,
                attempt=attempt,
                reason=reason
            )
            await self.hooks.connection_manager.send_event(self.session_id, event)
        except ImportError:
            logger.warning("StageRetryEvent not defined, skipping event")

    # ==================== Helper Methods ====================

    def _generate_lead_prompt(self) -> str:
        """Generate Lead Agent system prompt based on workflow definition."""
        stages_desc = "\n".join([
            f"- Stage '{s.id}': {s.instructions}"
            for s in self.workflow.stages
        ])

        agents_desc = "\n".join([
            f"- {name}: {config.description}"
            for name, config in self.workflow.agents.items()
        ])

        return f"""You are coordinating the '{self.workflow.name}' workflow.

## Workflow Description
{self.workflow.description}

## Available Agents
{agents_desc}

## Workflow Stages
{stages_desc}

## Execution Rules
1. Execute stages in order, respecting dependencies
2. For parallel stages, spawn multiple subagents
3. Pass outputs between stages via the designated directories
4. Report progress at each stage transition
"""

    def _parse_parallelism(self, spec: Optional[str]) -> int:
        """Parse parallelism spec (e.g., '2-4' -> 3)."""
        if not spec:
            return 1
        if "-" in spec:
            min_p, max_p = map(int, spec.split("-"))
            return (min_p + max_p) // 2
        return int(spec)

    def _calculate_expected_agents(self, stage: StageDefinition) -> int:
        """Calculate expected number of subagents for a stage."""
        if stage.type == "parallel":
            return self._parse_parallelism(stage.parallelism)
        return 1

    def _calculate_duration(self, state: StageState) -> int:
        """Calculate stage execution duration in milliseconds."""
        if state.started_at and state.completed_at:
            start = datetime.fromisoformat(state.started_at)
            end = datetime.fromisoformat(state.completed_at)
            return int((end - start).total_seconds() * 1000)
        return 0

    def _get_active_subagent_ids(self) -> Set[str]:
        """Get all active subagent IDs."""
        ids = set()
        for state in self._stage_states.values():
            ids.update(state.active_subagents)
        return ids

    def get_agent_definitions(self) -> Dict[str, AgentDefinition]:
        """Get agent definitions from workflow for SDK use."""
        from backend.config import PROMPTS_DIR

        agents = {}
        for name, config in self.workflow.agents.items():
            # Load prompt from file if prompt_ref is specified
            prompt = config.prompt
            if config.prompt_ref:
                prompt_path = PROMPTS_DIR / config.prompt_ref.replace("prompts/", "")
                if prompt_path.exists():
                    with open(prompt_path, "r", encoding="utf-8") as f:
                        prompt = f.read().strip()

            agents[name] = AgentDefinition(
                description=config.description,
                tools=config.tools,
                prompt=prompt,
                model=config.model,
            )
        return agents
