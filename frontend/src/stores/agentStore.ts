import { create } from 'zustand';

export interface Subagent {
  subagent_id: string;
  subagent_type: string;
  description: string;
  is_active: boolean;
}

export interface ToolCall {
  tool_name: string;
  tool_use_id: string;
  agent_id: string;
  timestamp: string;
}

export interface ThinkingStep {
  content: string;
  phase: string;
  agent_id: string;
  timestamp: string;
}

export interface DispatchAction {
  action: string;
  target_agent: string;
  task_summary: string;
  reason?: string;
  timestamp: string;
}

export interface Artifact {
  filename: string;
  file_type: string;
  file_path: string;
  download_url: string;
  size_bytes: number;
  created_at: string;
  mime_type: string;
}

export interface ArtifactsData {
  artifacts: Artifact[];
  total_count: number;
  primary_report: Artifact | null;
}

interface AgentState {
  activeSubagents: Subagent[];
  currentTool: ToolCall | null;
  status: 'idle' | 'connected' | 'processing' | 'completed' | 'error' | 'disconnected';
  thinkingSteps: ThinkingStep[];
  dispatchActions: DispatchAction[];
  artifactsData: ArtifactsData | null;

  // Actions
  addSubagent: (subagent: Subagent) => void;
  completeSubagent: (subagentId: string) => void;
  completeAllSubagents: () => void;
  setCurrentTool: (tool: ToolCall | null) => void;
  setStatus: (status: AgentState['status']) => void;
  addThinkingStep: (step: ThinkingStep) => void;
  addDispatchAction: (action: DispatchAction) => void;
  setArtifacts: (data: ArtifactsData) => void;
  reset: () => void;
}

export const useAgentStore = create<AgentState>((set) => ({
  activeSubagents: [],
  currentTool: null,
  status: 'idle',
  thinkingSteps: [],
  dispatchActions: [],
  artifactsData: null,

  addSubagent: (subagent) => {
    set((state) => ({
      activeSubagents: [...state.activeSubagents, subagent],
    }));
  },

  completeSubagent: (subagentId) => {
    set((state) => ({
      activeSubagents: state.activeSubagents.map((s) =>
        s.subagent_id === subagentId ? { ...s, is_active: false } : s
      ),
    }));
  },

  completeAllSubagents: () => {
    set((state) => ({
      activeSubagents: state.activeSubagents.map((s) => ({ ...s, is_active: false })),
    }));
  },

  setCurrentTool: (tool) => set({ currentTool: tool }),

  setStatus: (status) => set({ status }),

  addThinkingStep: (step) => {
    set((state) => ({
      thinkingSteps: [...state.thinkingSteps, step],
    }));
  },

  addDispatchAction: (action) => {
    set((state) => ({
      dispatchActions: [...state.dispatchActions, action],
    }));
  },

  setArtifacts: (data) => set({ artifactsData: data }),

  reset: () =>
    set({
      activeSubagents: [],
      currentTool: null,
      status: 'idle',
      thinkingSteps: [],
      dispatchActions: [],
      artifactsData: null,
    }),
}));
