import { useState, useCallback, useEffect } from 'react';
import { useConfigStore, AgentConfig, AgentConfigCreate, AgentConfigUpdate, PromptTemplate } from '../stores/configStore';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export function useAgents() {
  const { agents, isLoading, error, setAgents, setLoading, setError } = useConfigStore();

  const fetchAgents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE}/api/config/agents`);
      if (!response.ok) {
        throw new Error(`Failed to fetch agents: ${response.statusText}`);
      }
      const data = await response.json();
      setAgents(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch agents');
    } finally {
      setLoading(false);
    }
  }, [setAgents, setLoading, setError]);

  useEffect(() => {
    fetchAgents();
  }, [fetchAgents]);

  return { agents, isLoading, error, refetch: fetchAgents };
}

export function usePrompts() {
  const { prompts, isLoading, error, setPrompts, setLoading, setError } = useConfigStore();

  const fetchPrompts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE}/api/config/prompts`);
      if (!response.ok) {
        throw new Error(`Failed to fetch prompts: ${response.statusText}`);
      }
      const data = await response.json();
      setPrompts(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch prompts');
    } finally {
      setLoading(false);
    }
  }, [setPrompts, setLoading, setError]);

  useEffect(() => {
    fetchPrompts();
  }, [fetchPrompts]);

  return { prompts, isLoading, error, refetch: fetchPrompts };
}

export function useAgentMutation() {
  const { agents, addAgent, updateAgent, removeAgent, setAgents, setError } = useConfigStore();
  const [isLoading, setIsLoading] = useState(false);

  const create = useCallback(async (data: AgentConfigCreate): Promise<AgentConfig | null> => {
    setIsLoading(true);
    setError(null);

    // Optimistic update: add temporary agent
    const tempId = Date.now();
    const tempAgent: AgentConfig = {
      id: tempId,
      ...data,
      prompt_template_id: data.prompt_template_id || null,
      is_active: true,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    addAgent(tempAgent);

    try {
      const response = await fetch(`${API_BASE}/api/config/agents`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });
      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to create agent');
      }
      const agent = await response.json();
      // Replace temp agent with real one
      removeAgent(tempId);
      addAgent(agent);
      return agent;
    } catch (err) {
      // Rollback: remove temp agent
      removeAgent(tempId);
      setError(err instanceof Error ? err.message : 'Failed to create agent');
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [addAgent, removeAgent, setError]);

  const update = useCallback(async (id: number, data: AgentConfigUpdate): Promise<AgentConfig | null> => {
    setIsLoading(true);
    setError(null);

    // Store previous state for rollback
    const previousAgent = agents.find(a => a.id === id);

    // Optimistic update
    if (previousAgent) {
      updateAgent(id, { ...data, updated_at: new Date().toISOString() });
    }

    try {
      const response = await fetch(`${API_BASE}/api/config/agents/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });
      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to update agent');
      }
      const agent = await response.json();
      updateAgent(id, agent);
      return agent;
    } catch (err) {
      // Rollback to previous state
      if (previousAgent) {
        updateAgent(id, previousAgent);
      }
      setError(err instanceof Error ? err.message : 'Failed to update agent');
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [agents, updateAgent, setError]);

  const remove = useCallback(async (id: number): Promise<boolean> => {
    setIsLoading(true);
    setError(null);

    // Store for rollback
    const previousAgents = [...agents];
    const agentToRemove = agents.find(a => a.id === id);

    // Optimistic update
    removeAgent(id);

    try {
      const response = await fetch(`${API_BASE}/api/config/agents/${id}`, {
        method: 'DELETE',
      });
      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to delete agent');
      }
      return true;
    } catch (err) {
      // Rollback: restore agent
      if (agentToRemove) {
        setAgents(previousAgents);
      }
      setError(err instanceof Error ? err.message : 'Failed to delete agent');
      return false;
    } finally {
      setIsLoading(false);
    }
  }, [agents, removeAgent, setAgents, setError]);

  return { create, update, remove, isLoading };
}

export function useConfigRefresh() {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (): Promise<boolean> => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_BASE}/api/config/refresh`, {
        method: 'POST',
      });
      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to refresh configs');
      }
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refresh configs');
      return false;
    } finally {
      setIsLoading(false);
    }
  }, []);

  return { refresh, isLoading, error };
}
