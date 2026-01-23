import { create } from 'zustand';

export interface PromptTemplate {
  id: number;
  name: string;
  content: string;
  agent_type: string;
  version: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AgentConfig {
  id: number;
  name: string;
  description: string;
  tools: string[];
  model: 'haiku' | 'sonnet' | 'opus';
  prompt_template_id: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  prompt_template?: PromptTemplate | null;
}

export interface AgentConfigCreate {
  name: string;
  description: string;
  tools: string[];
  model: 'haiku' | 'sonnet' | 'opus';
  prompt_template_id?: number | null;
}

export interface AgentConfigUpdate {
  name?: string;
  description?: string;
  tools?: string[];
  model?: 'haiku' | 'sonnet' | 'opus';
  prompt_template_id?: number | null;
}

interface ConfigState {
  agents: AgentConfig[];
  prompts: PromptTemplate[];
  selectedAgent: AgentConfig | null;
  isLoading: boolean;
  error: string | null;

  // Actions
  setAgents: (agents: AgentConfig[]) => void;
  setPrompts: (prompts: PromptTemplate[]) => void;
  setSelectedAgent: (agent: AgentConfig | null) => void;
  addAgent: (agent: AgentConfig) => void;
  updateAgent: (id: number, updates: Partial<AgentConfig>) => void;
  removeAgent: (id: number) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  reset: () => void;
}

export const useConfigStore = create<ConfigState>((set) => ({
  agents: [],
  prompts: [],
  selectedAgent: null,
  isLoading: false,
  error: null,

  setAgents: (agents) => set({ agents }),

  setPrompts: (prompts) => set({ prompts }),

  setSelectedAgent: (agent) => set({ selectedAgent: agent }),

  addAgent: (agent) =>
    set((state) => ({
      agents: [...state.agents, agent],
    })),

  updateAgent: (id, updates) =>
    set((state) => ({
      agents: state.agents.map((a) =>
        a.id === id ? { ...a, ...updates } : a
      ),
      selectedAgent:
        state.selectedAgent?.id === id
          ? { ...state.selectedAgent, ...updates }
          : state.selectedAgent,
    })),

  removeAgent: (id) =>
    set((state) => ({
      agents: state.agents.filter((a) => a.id !== id),
      selectedAgent: state.selectedAgent?.id === id ? null : state.selectedAgent,
    })),

  setLoading: (loading) => set({ isLoading: loading }),

  setError: (error) => set({ error }),

  reset: () =>
    set({
      agents: [],
      prompts: [],
      selectedAgent: null,
      isLoading: false,
      error: null,
    }),
}));
