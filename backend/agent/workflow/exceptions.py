"""Workflow exception definitions."""


class WorkflowError(Exception):
    """Base exception for workflow errors."""
    pass


class WorkflowNotFoundError(WorkflowError):
    """Raised when a workflow is not found."""

    def __init__(self, workflow_id: str):
        self.workflow_id = workflow_id
        super().__init__(f"Workflow not found: {workflow_id}")


class WorkflowValidationError(WorkflowError):
    """Raised when workflow definition validation fails."""

    def __init__(self, message: str, field: str = None):
        self.field = field
        super().__init__(message)


class WorkflowExecutionError(WorkflowError):
    """Raised when workflow execution fails."""

    def __init__(self, message: str, stage_id: str = None):
        self.stage_id = stage_id
        super().__init__(message)
