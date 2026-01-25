import { create } from 'zustand';

export type StageStatus = 'pending' | 'active' | 'completed' | 'error' | 'skipped';

export interface WorkflowStage {
  id: string;
  name: string;
  status: StageStatus;
  startTime?: string;
  endTime?: string;
  error?: string;
}

export interface WorkflowDefinition {
  id: string;
  name: string;
  description: string;
  version: string;
  stage_count: number;
  agent_types: string[];
}

interface WorkflowState {
  // Current workflow execution state
  workflowId: string | null;
  workflowName: string | null;
  stages: WorkflowStage[];
  currentStageId: string | null;
  isExecuting: boolean;

  // Available workflow definitions
  definitions: Record<string, WorkflowDefinition>;
  isLoading: boolean;
  error: string | null;

  // Actions
  startWorkflow: (id: string, name: string, stageIds: string[]) => void;
  setStageStatus: (stageId: string, status: StageStatus, error?: string) => void;
  switchWorkflow: (id: string, name: string, stages: string[], preservedArtifacts?: string[]) => void;
  reset: () => void;

  // Workflow definitions management
  setDefinitions: (definitions: WorkflowDefinition[]) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
}

export const useWorkflowStore = create<WorkflowState>((set) => ({
  workflowId: null,
  workflowName: null,
  stages: [],
  currentStageId: null,
  isExecuting: false,
  definitions: {},
  isLoading: false,
  error: null,

  startWorkflow: (id, name, stageIds) => set({
    workflowId: id,
    workflowName: name,
    stages: stageIds.map(stageId => ({
      id: stageId,
      name: stageId.replace(/_/g, ' ').replace(/-/g, ' ').toUpperCase(),
      status: 'pending' as StageStatus
    })),
    currentStageId: stageIds[0] || null,
    isExecuting: true
  }),

  setStageStatus: (stageId, status, error) => set((state) => {
    const newStages = state.stages.map(stage => {
      if (stage.id === stageId) {
        return {
          ...stage,
          status,
          error,
          startTime: status === 'active' ? new Date().toISOString() : stage.startTime,
          endTime: ['completed', 'error', 'skipped'].includes(status) ? new Date().toISOString() : undefined
        };
      }
      return stage;
    });

    // Auto-advance current stage pointer if completed
    let newCurrentStageId = state.currentStageId;
    if (status === 'completed' && state.currentStageId === stageId) {
      const currentIndex = newStages.findIndex(s => s.id === stageId);
      if (currentIndex !== -1 && currentIndex < newStages.length - 1) {
        newCurrentStageId = newStages[currentIndex + 1].id;
      }
    }

    // Check if all stages are completed
    const allCompleted = newStages.every(s =>
      s.status === 'completed' || s.status === 'skipped'
    );

    return {
      stages: newStages,
      currentStageId: newCurrentStageId,
      isExecuting: !allCompleted
    };
  }),

  switchWorkflow: (id, name, stages) => set((state) => ({
    workflowId: id,
    workflowName: name,
    stages: stages.map(stageId => {
      const existing = state.stages.find(s => s.id === stageId);
      return existing ? existing : {
        id: stageId,
        name: stageId.replace(/_/g, ' ').replace(/-/g, ' ').toUpperCase(),
        status: 'pending' as StageStatus
      };
    }),
    currentStageId: stages[0] || null,
    isExecuting: false
  })),

  reset: () => set({
    workflowId: null,
    workflowName: null,
    stages: [],
    currentStageId: null,
    isExecuting: false
  }),

  setDefinitions: (definitions) => set({
    definitions: definitions.reduce((acc, def) => {
      acc[def.id] = def;
      return acc;
    }, {} as Record<string, WorkflowDefinition>)
  }),

  setLoading: (loading) => set({ isLoading: loading }),
  setError: (error) => set({ error })
}));
