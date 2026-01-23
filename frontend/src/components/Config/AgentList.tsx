import React from 'react';
import { AgentConfig } from '../../stores/configStore';
import { useAgents, useAgentMutation, useConfigRefresh } from '../../hooks/useConfig';

interface AgentListProps {
  onSelect: (agent: AgentConfig) => void;
  onAdd: () => void;
  selectedId?: number;
}

export const AgentList: React.FC<AgentListProps> = ({ onSelect, onAdd, selectedId }) => {
  const { agents, isLoading, error, refetch } = useAgents();
  const { remove, isLoading: isDeleting } = useAgentMutation();
  const { refresh, isLoading: isRefreshing } = useConfigRefresh();

  const handleDelete = async (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    if (confirm('Are you sure you want to delete this agent?')) {
      await remove(id);
    }
  };

  const handleRefresh = async () => {
    await refresh();
    await refetch();
  };

  if (isLoading) {
    return <div className="p-4 text-gray-500">Loading agents...</div>;
  }

  if (error) {
    return <div className="p-4 text-red-500">Error: {error}</div>;
  }

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between p-4 border-b">
        <h2 className="text-lg font-semibold">Agents</h2>
        <div className="flex gap-2">
          <button
            onClick={handleRefresh}
            disabled={isRefreshing}
            className="px-3 py-1 text-sm bg-gray-100 hover:bg-gray-200 rounded disabled:opacity-50"
          >
            {isRefreshing ? 'Refreshing...' : 'Refresh'}
          </button>
          <button
            onClick={onAdd}
            className="px-3 py-1 text-sm bg-blue-500 text-white hover:bg-blue-600 rounded"
          >
            + Add
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-auto">
        {agents.length === 0 ? (
          <div className="p-4 text-gray-500 text-center">No agents configured</div>
        ) : (
          <ul className="divide-y">
            {agents.map((agent) => (
              <li
                key={agent.id}
                onClick={() => onSelect(agent)}
                className={`p-4 cursor-pointer hover:bg-gray-50 ${
                  selectedId === agent.id ? 'bg-blue-50 border-l-4 border-blue-500' : ''
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex-1 min-w-0">
                    <h3 className="font-medium text-gray-900 truncate">{agent.name}</h3>
                    <p className="text-sm text-gray-500 truncate">{agent.description}</p>
                    <div className="flex gap-2 mt-2">
                      <span className="px-2 py-0.5 text-xs bg-purple-100 text-purple-700 rounded">
                        {agent.model}
                      </span>
                      <span className="px-2 py-0.5 text-xs bg-gray-100 text-gray-600 rounded">
                        {agent.tools.length} tools
                      </span>
                    </div>
                  </div>
                  <button
                    onClick={(e) => handleDelete(e, agent.id)}
                    disabled={isDeleting}
                    className="ml-2 p-1 text-red-500 hover:text-red-700 hover:bg-red-50 rounded"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
                      <path fillRule="evenodd" d="M9 2a1 1 0 00-.894.553L7.382 4H4a1 1 0 000 2v10a2 2 0 002 2h8a2 2 0 002-2V6a1 1 0 100-2h-3.382l-.724-1.447A1 1 0 0011 2H9zM7 8a1 1 0 012 0v6a1 1 0 11-2 0V8zm5-1a1 1 0 00-1 1v6a1 1 0 102 0V8a1 1 0 00-1-1z" clipRule="evenodd" />
                    </svg>
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
};

export default AgentList;
